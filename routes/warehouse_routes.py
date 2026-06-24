"""
Multi-warehouse inventory management routes.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger

logger = get_logger(__name__)
warehouse_bp = Blueprint("warehouse", __name__, url_prefix="/warehouse")


@warehouse_bp.route("/")
@login_required
@role_required("Admin", "Manager", "Employee")
def list_warehouses():
    user = get_current_user()
    conn = get_db()
    try:
        warehouses = conn.execute("""
            SELECT w.*,
                   COUNT(DISTINCT ws.product_id) as product_count,
                   COALESCE(SUM(ws.quantity), 0) as total_units,
                   COALESCE(SUM(ws.quantity * i.price), 0) as stock_value
            FROM warehouses w
            LEFT JOIN warehouse_stock ws ON ws.warehouse_id = w.id
            LEFT JOIN inventory i ON i.id = ws.product_id
            WHERE w.is_active = 1
            GROUP BY w.id
            ORDER BY w.name
        """).fetchall()
        recent_transfers = conn.execute("""
            SELECT st.*, i.product_name,
                   wf.name as from_warehouse, wt.name as to_warehouse
            FROM stock_transfers st
            JOIN inventory i ON i.id = st.product_id
            JOIN warehouses wf ON wf.id = st.from_warehouse_id
            JOIN warehouses wt ON wt.id = st.to_warehouse_id
            ORDER BY st.created_at DESC LIMIT 20
        """).fetchall()
        return render_template("warehouse/list.html", warehouses=warehouses,
                               recent_transfers=recent_transfers, user=user)
    finally:
        close_db(conn)


@warehouse_bp.route("/<int:wid>")
@login_required
@role_required("Admin", "Manager", "Employee")
def warehouse_detail(wid):
    user = get_current_user()
    conn = get_db()
    try:
        warehouse = conn.execute("SELECT * FROM warehouses WHERE id=?", (wid,)).fetchone()
        if not warehouse:
            flash("Warehouse not found.", "danger")
            return redirect(url_for("warehouse.list_warehouses"))
        stock = conn.execute("""
            SELECT ws.*, i.product_name, i.category, i.price, i.reorder_level, i.sku
            FROM warehouse_stock ws
            JOIN inventory i ON i.id = ws.product_id
            WHERE ws.warehouse_id = ?
            ORDER BY i.product_name
        """, (wid,)).fetchall()
        all_products = conn.execute(
            "SELECT id, product_name, sku FROM inventory WHERE is_active=1 ORDER BY product_name"
        ).fetchall()
        return render_template("warehouse/detail.html", warehouse=warehouse,
                               stock=stock, all_products=all_products, user=user)
    finally:
        close_db(conn)


@warehouse_bp.route("/add", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Manager")
def add_warehouse():
    user = get_current_user()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        location = request.form.get("location", "").strip()
        city = request.form.get("city", "").strip()
        state = request.form.get("state", "").strip()
        manager_name = request.form.get("manager_name", "").strip()
        phone = request.form.get("phone", "").strip()
        if not name:
            flash("Warehouse name is required.", "danger")
            return render_template("warehouse/add.html", user=user)
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO warehouses (name, location, city, state, manager_name, phone) VALUES (?,?,?,?,?,?)",
                (name, location, city, state, manager_name, phone)
            )
            conn.commit()
            log_action(user["id"], "CREATE_WAREHOUSE", "warehouses", None)
            flash(f"Warehouse '{name}' created successfully!", "success")
            return redirect(url_for("warehouse.list_warehouses"))
        except Exception as e:
            flash("Warehouse name already exists or error occurred.", "danger")
        finally:
            close_db(conn)
    return render_template("warehouse/add.html", user=user)


@warehouse_bp.route("/<int:wid>/adjust-stock", methods=["POST"])
@login_required
@role_required("Admin", "Manager", "Employee")
def adjust_stock(wid):
    user = get_current_user()
    product_id = request.form.get("product_id", type=int)
    quantity = request.form.get("quantity", type=int)
    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT * FROM warehouse_stock WHERE warehouse_id=? AND product_id=?", (wid, product_id)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE warehouse_stock SET quantity=?, last_updated=CURRENT_TIMESTAMP WHERE warehouse_id=? AND product_id=?",
                (quantity, wid, product_id)
            )
        else:
            conn.execute(
                "INSERT INTO warehouse_stock (warehouse_id, product_id, quantity) VALUES (?,?,?)",
                (wid, product_id, quantity)
            )
        conn.commit()
        flash("Stock adjusted successfully!", "success")
    except Exception as e:
        logger.error(f"Stock adjust error: {e}")
        flash("Failed to adjust stock.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("warehouse.warehouse_detail", wid=wid))


@warehouse_bp.route("/transfer", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Manager")
def transfer_stock():
    user = get_current_user()
    conn = get_db()
    try:
        warehouses = conn.execute("SELECT * FROM warehouses WHERE is_active=1").fetchall()
        products = conn.execute("SELECT id, product_name, sku FROM inventory WHERE is_active=1 ORDER BY product_name").fetchall()
        if request.method == "POST":
            from_wid = request.form.get("from_warehouse_id", type=int)
            to_wid = request.form.get("to_warehouse_id", type=int)
            product_id = request.form.get("product_id", type=int)
            qty = request.form.get("quantity", type=int)
            notes = request.form.get("notes", "")

            if from_wid == to_wid:
                flash("Source and destination cannot be the same.", "danger")
                return render_template("warehouse/transfer.html", warehouses=warehouses, products=products, user=user)

            from_stock = conn.execute(
                "SELECT quantity FROM warehouse_stock WHERE warehouse_id=? AND product_id=?",
                (from_wid, product_id)
            ).fetchone()

            if not from_stock or from_stock["quantity"] < qty:
                flash("Insufficient stock in source warehouse.", "danger")
                return render_template("warehouse/transfer.html", warehouses=warehouses, products=products, user=user)

            # Deduct from source
            conn.execute(
                "UPDATE warehouse_stock SET quantity = quantity - ?, last_updated=CURRENT_TIMESTAMP WHERE warehouse_id=? AND product_id=?",
                (qty, from_wid, product_id)
            )
            # Add to destination
            existing = conn.execute(
                "SELECT id FROM warehouse_stock WHERE warehouse_id=? AND product_id=?", (to_wid, product_id)
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE warehouse_stock SET quantity = quantity + ?, last_updated=CURRENT_TIMESTAMP WHERE warehouse_id=? AND product_id=?",
                    (qty, to_wid, product_id)
                )
            else:
                conn.execute(
                    "INSERT INTO warehouse_stock (warehouse_id, product_id, quantity) VALUES (?,?,?)",
                    (to_wid, product_id, qty)
                )
            # Log transfer
            conn.execute("""
                INSERT INTO stock_transfers (from_warehouse_id, to_warehouse_id, product_id, quantity, status, notes, created_by)
                VALUES (?,?,?,?,'Completed',?,?)
            """, (from_wid, to_wid, product_id, qty, notes, user["id"]))
            conn.commit()
            log_action(user["id"], "STOCK_TRANSFER", "warehouses", None)
            flash(f"Successfully transferred {qty} units!", "success")
            return redirect(url_for("warehouse.list_warehouses"))

        transfers = conn.execute("""
            SELECT st.*, wf.name as from_name, wt.name as to_name, i.product_name
            FROM stock_transfers st
            JOIN warehouses wf ON wf.id = st.from_warehouse_id
            JOIN warehouses wt ON wt.id = st.to_warehouse_id
            JOIN inventory i ON i.id = st.product_id
            ORDER BY st.created_at DESC LIMIT 20
        """).fetchall()
        return render_template("warehouse/transfer.html", warehouses=warehouses, products=products,
                               transfers=transfers, user=user)
    finally:
        close_db(conn)
