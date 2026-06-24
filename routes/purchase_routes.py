"""
Purchase Management Routes: Suppliers, Purchase Orders, GRN, Supplier Payments.
Feature 1 of 6 — Purchase Cycle (mirrors Sales Cycle for complete ERP).
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required, log_action, get_current_user, permission_required
from database import get_db, close_db
from logging_config import get_logger
from datetime import datetime, date
import secrets

logger = get_logger(__name__)
purchase_bp = Blueprint("purchase", __name__, url_prefix="/purchase")


def gen_po_number():
    return f"PO-{datetime.now().strftime('%Y%m%d')}-{secrets.randbelow(9000) + 1000}"


def gen_grn_number():
    return f"GRN-{datetime.now().strftime('%Y%m%d')}-{secrets.randbelow(9000) + 1000}"


# ══════════════════════════════════════════════════════
# SUPPLIERS
# ══════════════════════════════════════════════════════

@purchase_bp.route("/suppliers")
@login_required
@role_required("Admin", "Manager", "Employee")
def list_suppliers():
    user = get_current_user()
    conn = get_db()
    try:
        suppliers = conn.execute(
            """SELECT s.*,
               (SELECT COUNT(*) FROM purchase_orders WHERE supplier_id=s.id) as po_count,
               (SELECT COALESCE(SUM(grand_total),0) FROM purchase_orders WHERE supplier_id=s.id AND status='Completed') as total_purchased,
               (SELECT COALESCE(SUM(amount),0) FROM supplier_payments WHERE supplier_id=s.id) as total_paid
               FROM suppliers s ORDER BY s.name"""
        ).fetchall()
        return render_template("purchase/suppliers.html", suppliers=suppliers, user=user)
    finally:
        close_db(conn)


@purchase_bp.route("/suppliers/add", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Manager")
def add_supplier():
    user = get_current_user()
    if request.method == "POST":
        conn = get_db()
        try:
            conn.execute(
                """INSERT INTO suppliers (name, contact_person, email, phone, address, gstin, payment_terms)
                   VALUES (?,?,?,?,?,?,?)""",
                (request.form["name"], request.form.get("contact_person"),
                 request.form.get("email"), request.form.get("phone"),
                 request.form.get("address"), request.form.get("gstin","").upper(),
                 request.form.get("payment_terms","Net 30"))
            )
            conn.commit()
            log_action(user["id"], "ADD_SUPPLIER", "suppliers")
            flash("Supplier added successfully!", "success")
            return redirect(url_for("purchase.list_suppliers"))
        except Exception as e:
            logger.error(f"Add supplier error: {e}")
            flash("Error adding supplier.", "danger")
        finally:
            close_db(conn)
    return render_template("purchase/add_supplier.html", user=user)


@purchase_bp.route("/suppliers/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Manager")
def edit_supplier(id):
    user = get_current_user()
    conn = get_db()
    try:
        supplier = conn.execute("SELECT * FROM suppliers WHERE id=?", (id,)).fetchone()
        if not supplier:
            flash("Supplier not found.", "danger")
            return redirect(url_for("purchase.list_suppliers"))
        if request.method == "POST":
            old = dict(supplier)
            conn.execute(
                """UPDATE suppliers SET name=?,contact_person=?,email=?,phone=?,
                   address=?,gstin=?,payment_terms=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (request.form["name"], request.form.get("contact_person"),
                 request.form.get("email"), request.form.get("phone"),
                 request.form.get("address"), request.form.get("gstin","").upper(),
                 request.form.get("payment_terms","Net 30"), id)
            )
            conn.commit()
            log_action(user["id"], "EDIT_SUPPLIER", "suppliers", id, old_values=old)
            flash("Supplier updated.", "success")
            return redirect(url_for("purchase.list_suppliers"))
        return render_template("purchase/edit_supplier.html", supplier=supplier, user=user)
    finally:
        close_db(conn)


@purchase_bp.route("/suppliers/<int:id>/toggle", methods=["POST"])
@login_required
@role_required("Admin", "Manager")
def toggle_supplier(id):
    user = get_current_user()
    conn = get_db()
    try:
        s = conn.execute("SELECT is_active FROM suppliers WHERE id=?", (id,)).fetchone()
        if s:
            new_status = 0 if s["is_active"] else 1
            conn.execute("UPDATE suppliers SET is_active=? WHERE id=?", (new_status, id))
            conn.commit()
            log_action(user["id"], "TOGGLE_SUPPLIER", "suppliers", id)
            flash("Supplier status updated.", "success")
    finally:
        close_db(conn)
    return redirect(url_for("purchase.list_suppliers"))


# ══════════════════════════════════════════════════════
# PURCHASE ORDERS
# ══════════════════════════════════════════════════════

@purchase_bp.route("/orders")
@login_required
@role_required("Admin", "Manager", "Employee")
def list_pos():
    user = get_current_user()
    conn = get_db()
    try:
        pos = conn.execute(
            """SELECT po.*, s.name as supplier_name,
               u1.full_name as created_by_name,
               u2.full_name as approved_by_name,
               (SELECT COUNT(*) FROM purchase_order_items WHERE po_id=po.id) as item_count
               FROM purchase_orders po
               JOIN suppliers s ON po.supplier_id=s.id
               JOIN users u1 ON po.created_by=u1.id
               LEFT JOIN users u2 ON po.approved_by=u2.id
               ORDER BY po.created_at DESC"""
        ).fetchall()
        return render_template("purchase/po_list.html", pos=pos, user=user)
    finally:
        close_db(conn)


@purchase_bp.route("/orders/create", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Manager", "Employee")
def create_po():
    user = get_current_user()
    conn = get_db()
    try:
        if request.method == "POST":
            supplier_id = request.form.get("supplier_id")
            expected_date = request.form.get("expected_date")
            notes = request.form.get("notes", "")
            product_ids = request.form.getlist("product_id[]")
            quantities = request.form.getlist("quantity[]")
            unit_prices = request.form.getlist("unit_price[]")
            tax_rates = request.form.getlist("tax_rate[]")

            if not supplier_id or not product_ids:
                flash("Supplier and at least one product required.", "danger")
                return redirect(url_for("purchase.create_po"))

            po_number = gen_po_number()
            total_amount = 0
            tax_total = 0

            # Insert PO header
            cur = conn.execute(
                """INSERT INTO purchase_orders (po_number, supplier_id, created_by, status, expected_date, notes)
                   VALUES (?,?,?,'Draft',?,?)""",
                (po_number, supplier_id, user["id"], expected_date, notes)
            )
            po_id = cur.lastrowid

            # Insert line items
            for pid, qty, price, tax in zip(product_ids, quantities, unit_prices, tax_rates):
                qty = int(qty); price = float(price); tax = float(tax)
                line_tax = (qty * price * tax / 100)
                line_total = qty * price + line_tax
                total_amount += qty * price
                tax_total += line_tax
                conn.execute(
                    """INSERT INTO purchase_order_items (po_id, product_id, quantity, unit_price, tax_rate, tax_amount, line_total)
                       VALUES (?,?,?,?,?,?,?)""",
                    (po_id, pid, qty, price, tax, line_tax, line_total)
                )

            grand_total = total_amount + tax_total
            conn.execute(
                """UPDATE purchase_orders SET total_amount=?, tax_amount=?, grand_total=? WHERE id=?""",
                (total_amount, tax_total, grand_total, po_id)
            )
            conn.commit()
            log_action(user["id"], "CREATE_PO", "purchase_orders", po_id,
                       new_values={"po_number": po_number, "supplier_id": supplier_id})
            flash(f"Purchase Order {po_number} created!", "success")
            return redirect(url_for("purchase.view_po", id=po_id))

        suppliers = conn.execute("SELECT * FROM suppliers WHERE is_active=1 ORDER BY name").fetchall()
        products = conn.execute("SELECT id, product_name, price, gst_rate FROM inventory WHERE is_active=1 ORDER BY product_name").fetchall()
        return render_template("purchase/create_po.html", suppliers=suppliers, products=products, user=user)
    except Exception as e:
        logger.error(f"Create PO error: {e}")
        flash("Error creating PO.", "danger")
        return redirect(url_for("purchase.list_pos"))
    finally:
        close_db(conn)


@purchase_bp.route("/orders/<int:id>")
@login_required
@role_required("Admin", "Manager", "Employee")
def view_po(id):
    user = get_current_user()
    conn = get_db()
    try:
        po = conn.execute(
            """SELECT po.*, s.name as supplier_name, s.gstin as supplier_gstin,
               s.email as supplier_email, s.phone as supplier_phone, s.address as supplier_address,
               u1.full_name as created_by_name, u2.full_name as approved_by_name
               FROM purchase_orders po
               JOIN suppliers s ON po.supplier_id=s.id
               JOIN users u1 ON po.created_by=u1.id
               LEFT JOIN users u2 ON po.approved_by=u2.id
               WHERE po.id=?""", (id,)
        ).fetchone()
        if not po:
            flash("PO not found.", "danger")
            return redirect(url_for("purchase.list_pos"))

        items = conn.execute(
            """SELECT poi.*, i.product_name, i.hsn_code
               FROM purchase_order_items poi
               JOIN inventory i ON poi.product_id=i.id
               WHERE poi.po_id=?""", (id,)
        ).fetchall()

        grns = conn.execute(
            "SELECT grn.*, u.full_name FROM goods_received_notes grn JOIN users u ON grn.received_by=u.id WHERE grn.po_id=?",
            (id,)
        ).fetchall()

        payments = conn.execute(
            "SELECT * FROM supplier_payments WHERE po_id=? ORDER BY payment_date DESC", (id,)
        ).fetchall()

        company = conn.execute("SELECT * FROM company_settings WHERE id=1").fetchone()
        return render_template("purchase/view_po.html", po=po, items=items, grns=grns,
                               payments=payments, company=company, user=user)
    finally:
        close_db(conn)


@purchase_bp.route("/orders/<int:id>/approve", methods=["POST"])
@login_required
@role_required("Admin", "Manager")
def approve_po(id):
    user = get_current_user()
    conn = get_db()
    try:
        po = conn.execute("SELECT * FROM purchase_orders WHERE id=?", (id,)).fetchone()
        if not po or po["status"] != "Draft":
            flash("PO must be in Draft to approve.", "warning")
            return redirect(url_for("purchase.view_po", id=id))
        conn.execute(
            "UPDATE purchase_orders SET status='Approved', approved_by=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (user["id"], id)
        )
        conn.commit()
        log_action(user["id"], "APPROVE_PO", "purchase_orders", id)
        flash(f"Purchase Order {po['po_number']} approved!", "success")
    except Exception as e:
        logger.error(f"Approve PO error: {e}")
        flash("Error approving PO.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("purchase.view_po", id=id))


@purchase_bp.route("/orders/<int:id>/cancel", methods=["POST"])
@login_required
@role_required("Admin", "Manager")
def cancel_po(id):
    user = get_current_user()
    conn = get_db()
    try:
        conn.execute(
            "UPDATE purchase_orders SET status='Cancelled', updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('Draft','Approved')",
            (id,)
        )
        conn.commit()
        log_action(user["id"], "CANCEL_PO", "purchase_orders", id)
        flash("Purchase Order cancelled.", "success")
    finally:
        close_db(conn)
    return redirect(url_for("purchase.list_pos"))


# ══════════════════════════════════════════════════════
# GOODS RECEIVED NOTE (GRN)
# ══════════════════════════════════════════════════════

@purchase_bp.route("/grn/create/<int:po_id>", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Manager", "Employee")
def create_grn(po_id):
    user = get_current_user()
    conn = get_db()
    try:
        po = conn.execute(
            """SELECT po.*, s.name as supplier_name FROM purchase_orders po
               JOIN suppliers s ON po.supplier_id=s.id WHERE po.id=?""", (po_id,)
        ).fetchone()
        if not po or po["status"] not in ("Approved", "Partial"):
            flash("PO must be Approved to receive goods.", "warning")
            return redirect(url_for("purchase.view_po", id=po_id))

        items = conn.execute(
            """SELECT poi.*, i.product_name, i.quantity as current_stock,
               poi.quantity - COALESCE(poi.received_qty, 0) as pending_qty
               FROM purchase_order_items poi
               JOIN inventory i ON poi.product_id=i.id
               WHERE poi.po_id=? AND poi.quantity > COALESCE(poi.received_qty,0)""",
            (po_id,)
        ).fetchall()

        if request.method == "POST":
            grn_number = gen_grn_number()
            received_date = request.form.get("received_date", date.today().isoformat())
            notes = request.form.get("notes", "")
            item_ids = request.form.getlist("item_id[]")
            recv_qtys = request.form.getlist("received_qty[]")

            cur = conn.execute(
                """INSERT INTO goods_received_notes (grn_number, po_id, received_by, received_date, notes)
                   VALUES (?,?,?,?,?)""",
                (grn_number, po_id, user["id"], received_date, notes)
            )
            grn_id = cur.lastrowid
            all_received = True
            total_received = 0

            for item_id, rqty in zip(item_ids, recv_qtys):
                rqty = int(rqty or 0)
                if rqty <= 0:
                    continue
                total_received += rqty

                # Get item details
                poi = conn.execute(
                    "SELECT * FROM purchase_order_items WHERE id=?", (item_id,)
                ).fetchone()

                conn.execute(
                    """INSERT INTO grn_items (grn_id, product_id, ordered_qty, received_qty, unit_price)
                       VALUES (?,?,?,?,?)""",
                    (grn_id, poi["product_id"], poi["quantity"], rqty, poi["unit_price"])
                )

                # Update received qty in PO items
                conn.execute(
                    "UPDATE purchase_order_items SET received_qty=COALESCE(received_qty,0)+? WHERE id=?",
                    (rqty, item_id)
                )

                # ★ AUTO-UPDATE INVENTORY STOCK
                conn.execute(
                    "UPDATE inventory SET quantity=quantity+?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (rqty, poi["product_id"])
                )

                # Check if all ordered qty received
                updated_poi = conn.execute(
                    "SELECT * FROM purchase_order_items WHERE id=?", (item_id,)
                ).fetchone()
                if updated_poi["received_qty"] < updated_poi["quantity"]:
                    all_received = False

            # Update PO status
            new_status = "Completed" if all_received else "Partial"
            conn.execute(
                "UPDATE purchase_orders SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (new_status, po_id)
            )

            conn.commit()
            log_action(user["id"], "CREATE_GRN", "goods_received_notes", grn_id,
                       new_values={"grn_number": grn_number, "po_id": po_id})
            flash(f"GRN {grn_number} created! Stock updated automatically.", "success")
            return redirect(url_for("purchase.view_po", id=po_id))

        return render_template("purchase/create_grn.html", po=po, items=items, user=user,
                               today=date.today().isoformat())
    except Exception as e:
        logger.error(f"Create GRN error: {e}")
        flash("Error creating GRN.", "danger")
        return redirect(url_for("purchase.view_po", id=po_id))
    finally:
        close_db(conn)


# ══════════════════════════════════════════════════════
# SUPPLIER PAYMENTS
# ══════════════════════════════════════════════════════

@purchase_bp.route("/supplier-payments")
@login_required
@role_required("Admin", "Manager")
def supplier_payments():
    user = get_current_user()
    conn = get_db()
    try:
        payments = conn.execute(
            """SELECT sp.*, s.name as supplier_name, po.po_number,
               u.full_name as created_by_name
               FROM supplier_payments sp
               JOIN suppliers s ON sp.supplier_id=s.id
               LEFT JOIN purchase_orders po ON sp.po_id=po.id
               LEFT JOIN users u ON sp.created_by=u.id
               ORDER BY sp.payment_date DESC"""
        ).fetchall()

        # Outstanding balances per supplier
        outstanding = conn.execute(
            """SELECT s.id, s.name,
               COALESCE(SUM(po.grand_total),0) as total_po,
               COALESCE((SELECT SUM(amount) FROM supplier_payments WHERE supplier_id=s.id),0) as total_paid
               FROM suppliers s
               LEFT JOIN purchase_orders po ON po.supplier_id=s.id AND po.status IN ('Completed','Partial')
               GROUP BY s.id ORDER BY s.name"""
        ).fetchall()

        return render_template("purchase/supplier_payments.html",
                               payments=payments, outstanding=outstanding, user=user)
    finally:
        close_db(conn)


@purchase_bp.route("/supplier-payments/add", methods=["POST"])
@login_required
@role_required("Admin", "Manager")
def add_supplier_payment():
    user = get_current_user()
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO supplier_payments (supplier_id, po_id, amount, payment_method,
               reference, payment_date, notes, created_by)
               VALUES (?,?,?,?,?,?,?,?)""",
            (request.form["supplier_id"], request.form.get("po_id") or None,
             float(request.form["amount"]), request.form.get("payment_method","Bank Transfer"),
             request.form.get("reference",""), request.form.get("payment_date", date.today().isoformat()),
             request.form.get("notes",""), user["id"])
        )
        conn.commit()
        log_action(user["id"], "SUPPLIER_PAYMENT", "supplier_payments")
        flash("Supplier payment recorded.", "success")
    except Exception as e:
        logger.error(f"Supplier payment error: {e}")
        flash("Error recording payment.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("purchase.supplier_payments"))


# ══════════════════════════════════════════════════════
# PURCHASE DASHBOARD
# ══════════════════════════════════════════════════════

@purchase_bp.route("/dashboard")
@login_required
@role_required("Admin", "Manager", "Employee")
def purchase_dashboard():
    user = get_current_user()
    conn = get_db()
    try:
        stats = conn.execute("""
            SELECT
              (SELECT COUNT(*) FROM suppliers WHERE is_active=1) as total_suppliers,
              (SELECT COUNT(*) FROM purchase_orders WHERE status='Draft') as pending_approval,
              (SELECT COUNT(*) FROM purchase_orders WHERE status='Approved') as approved_pos,
              (SELECT COUNT(*) FROM purchase_orders WHERE status='Completed') as completed_pos,
              (SELECT COALESCE(SUM(grand_total),0) FROM purchase_orders WHERE status='Completed') as total_purchased,
              (SELECT COALESCE(SUM(amount),0) FROM supplier_payments) as total_paid
        """).fetchone()

        recent_pos = conn.execute(
            """SELECT po.*, s.name as supplier_name FROM purchase_orders po
               JOIN suppliers s ON po.supplier_id=s.id
               ORDER BY po.created_at DESC LIMIT 8"""
        ).fetchall()

        top_suppliers = conn.execute(
            """SELECT s.name, COUNT(po.id) as po_count, COALESCE(SUM(po.grand_total),0) as total
               FROM suppliers s LEFT JOIN purchase_orders po ON po.supplier_id=s.id
               GROUP BY s.id ORDER BY total DESC LIMIT 5"""
        ).fetchall()

        return render_template("purchase/dashboard.html", stats=stats,
                               recent_pos=recent_pos, top_suppliers=top_suppliers, user=user)
    finally:
        close_db(conn)
