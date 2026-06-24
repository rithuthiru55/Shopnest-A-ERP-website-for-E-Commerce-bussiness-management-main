"""
GST / Tax Management Routes.
Feature 2: CGST/SGST/IGST calculation, HSN codes, Tax invoices.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger

logger = get_logger(__name__)
gst_bp = Blueprint("gst", __name__, url_prefix="/gst")

COMPANY_STATE_CODE = "33"  # Tamil Nadu

# Common GST rates
GST_RATES = [0, 5, 12, 18, 28]

# HSN code reference (common categories)
HSN_REFERENCE = {
    "Electronics":   "8471",
    "Clothing":      "6204",
    "Food":          "2106",
    "Furniture":     "9403",
    "Books":         "4901",
    "Footwear":      "6403",
    "Cosmetics":     "3304",
    "Medicines":     "3004",
    "Stationery":    "4820",
    "Toys":          "9503",
}


def calculate_gst(amount, gst_rate, buyer_state_code):
    """Calculate CGST/SGST (intra-state) or IGST (inter-state)."""
    tax_amount = amount * gst_rate / 100
    is_interstate = str(buyer_state_code) != str(COMPANY_STATE_CODE)
    if is_interstate:
        return {"igst": round(tax_amount, 2), "cgst": 0.0, "sgst": 0.0,
                "total_tax": round(tax_amount, 2), "is_interstate": True}
    else:
        half = round(tax_amount / 2, 2)
        return {"igst": 0.0, "cgst": half, "sgst": half,
                "total_tax": round(tax_amount, 2), "is_interstate": False}


@gst_bp.route("/settings", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def gst_settings():
    """Manage company GST settings."""
    user = get_current_user()
    conn = get_db()
    try:
        if request.method == "POST":
            conn.execute("""
                UPDATE company_settings SET
                  company_name=?, gstin=?, state_code=?, state_name=?,
                  address=?, phone=?, email=?, updated_at=CURRENT_TIMESTAMP
                WHERE id=1
            """, (
                request.form.get("company_name"),
                request.form.get("gstin", "").upper(),
                request.form.get("state_code"),
                request.form.get("state_name"),
                request.form.get("address"),
                request.form.get("phone"),
                request.form.get("email"),
            ))
            conn.commit()
            log_action(user["id"], "UPDATE_GST_SETTINGS", "company_settings", 1)
            flash("GST settings updated!", "success")
            return redirect(url_for("gst.gst_settings"))

        settings = conn.execute("SELECT * FROM company_settings WHERE id=1").fetchone()
        return render_template("gst/settings.html", settings=settings, user=user,
                               gst_rates=GST_RATES)
    finally:
        close_db(conn)


@gst_bp.route("/products", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def manage_hsn():
    """Manage HSN codes and GST rates for products."""
    user = get_current_user()
    conn = get_db()
    try:
        if request.method == "POST":
            product_id = request.form.get("product_id")
            hsn_code = request.form.get("hsn_code", "")
            gst_rate = float(request.form.get("gst_rate", 18))
            conn.execute(
                "UPDATE inventory SET hsn_code=?, gst_rate=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (hsn_code, gst_rate, product_id)
            )
            conn.commit()
            log_action(user["id"], "UPDATE_HSN_GST", "inventory", int(product_id))
            flash("Product GST details updated.", "success")

        products = conn.execute(
            "SELECT id, product_name, category, price, hsn_code, gst_rate FROM inventory WHERE is_active=1 ORDER BY product_name"
        ).fetchall()
        return render_template("gst/products.html", products=products, user=user,
                               gst_rates=GST_RATES, hsn_ref=HSN_REFERENCE)
    finally:
        close_db(conn)


@gst_bp.route("/invoice/<int:order_id>")
@login_required
def tax_invoice(order_id):
    """Generate GST-compliant tax invoice for an order."""
    user = get_current_user()
    conn = get_db()
    try:
        order = conn.execute("""
            SELECT o.*, i.product_name, i.price as unit_price, i.hsn_code, i.gst_rate,
                   u.full_name, u.email,
                   inv.invoice_number, inv.id as invoice_id
            FROM orders o
            JOIN inventory i ON o.product_id=i.id
            JOIN users u ON o.user_id=u.id
            LEFT JOIN invoices inv ON inv.order_id=o.id
            WHERE o.id=?
        """, (order_id,)).fetchone()

        if not order:
            flash("Order not found.", "danger")
            return redirect(url_for("orders.list_orders"))

        # Only own orders or admin
        if order["user_id"] != user["id"] and user["role"] not in ("Admin", "Employee", "Manager"):
            flash("Access denied.", "danger")
            return redirect(url_for("orders.list_orders"))

        # Calculate GST
        buyer_state = order["buyer_state"] or COMPANY_STATE_CODE
        taxable = order["total_amount"]
        gst_rate = order["gst_rate"] or 18
        gst_data = calculate_gst(taxable, gst_rate, buyer_state)

        company = conn.execute("SELECT * FROM company_settings WHERE id=1").fetchone()

        return render_template("gst/tax_invoice.html",
                               order=order, gst=gst_data, gst_rate=gst_rate,
                               company=company, user=user)
    finally:
        close_db(conn)


@gst_bp.route("/summary")
@login_required
@role_required("Admin", "Manager")
def gst_summary():
    """GST tax summary report — CGST, SGST, IGST totals."""
    user = get_current_user()
    conn = get_db()
    try:
        # Get all paid orders with product GST rates
        orders = conn.execute("""
            SELECT o.*, i.product_name, i.gst_rate, i.hsn_code,
                   o.buyer_state, o.is_interstate
            FROM orders o
            JOIN inventory i ON o.product_id=i.id
            WHERE o.payment_status='Paid'
            ORDER BY o.order_date DESC
        """).fetchall()

        # Calculate per-order GST
        rows = []
        totals = {"taxable": 0, "cgst": 0, "sgst": 0, "igst": 0, "total_tax": 0}
        for o in orders:
            gst_rate = o["gst_rate"] or 18
            buyer_state = o["buyer_state"] or COMPANY_STATE_CODE
            taxable = o["total_amount"]
            gst = calculate_gst(taxable, gst_rate, buyer_state)
            rows.append({**dict(o), "gst_calc": gst, "taxable": taxable, "gst_rate": gst_rate})
            totals["taxable"] += taxable
            totals["cgst"] += gst["cgst"]
            totals["sgst"] += gst["sgst"]
            totals["igst"] += gst["igst"]
            totals["total_tax"] += gst["total_tax"]

        company = conn.execute("SELECT * FROM company_settings WHERE id=1").fetchone()
        return render_template("gst/summary.html", rows=rows, totals=totals,
                               company=company, user=user)
    finally:
        close_db(conn)


@gst_bp.route("/api/calculate", methods=["POST"])
@login_required
def api_calculate():
    """API: Calculate GST for given amount, rate, buyer state."""
    data = request.get_json() or {}
    amount = float(data.get("amount", 0))
    gst_rate = float(data.get("gst_rate", 18))
    buyer_state = str(data.get("buyer_state", COMPANY_STATE_CODE))
    result = calculate_gst(amount, gst_rate, buyer_state)
    result["grand_total"] = round(amount + result["total_tax"], 2)
    return jsonify(result)
