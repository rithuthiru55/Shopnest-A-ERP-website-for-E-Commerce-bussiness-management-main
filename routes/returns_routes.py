"""
Returns and refund management routes.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger

logger = get_logger(__name__)
returns_bp = Blueprint("returns", __name__, url_prefix="/returns")

RETURN_REASONS = ["Defective Product", "Wrong Item Sent", "Not as Described", "Changed Mind", "Damaged in Delivery", "Other"]


@returns_bp.route("/")
@login_required
def list_returns():
    user = get_current_user()
    conn = get_db()
    try:
        if user["role"] == "User":
            rows = conn.execute(
                """SELECT r.*, o.total_amount, i.product_name, u.full_name
                   FROM returns r JOIN orders o ON r.order_id=o.id
                   JOIN inventory i ON o.product_id=i.id
                   JOIN users u ON r.user_id=u.id
                   WHERE r.user_id=? ORDER BY r.requested_at DESC""",
                (user["id"],)
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT r.*, o.total_amount, i.product_name, u.full_name
                   FROM returns r JOIN orders o ON r.order_id=o.id
                   JOIN inventory i ON o.product_id=i.id
                   JOIN users u ON r.user_id=u.id
                   ORDER BY r.requested_at DESC"""
            ).fetchall()
        return render_template("returns/list.html", returns=rows, user=user)
    finally:
        close_db(conn)


@returns_bp.route("/request/<int:order_id>", methods=["GET", "POST"])
@login_required
def request_return(order_id):
    user = get_current_user()
    conn = get_db()
    try:
        order = conn.execute(
            """SELECT o.*, i.product_name FROM orders o
               JOIN inventory i ON o.product_id=i.id
               WHERE o.id=? AND o.user_id=?""",
            (order_id, user["id"])
        ).fetchone()
        if not order:
            flash("Order not found or not yours.", "danger")
            return redirect(url_for("orders.list_orders"))
        if order["status"] not in ("Completed", "Shipped"):
            flash("Only completed or shipped orders can be returned.", "warning")
            return redirect(url_for("orders.list_orders"))

        existing = conn.execute("SELECT id FROM returns WHERE order_id=?", (order_id,)).fetchone()
        if existing:
            flash("A return request already exists for this order.", "warning")
            return redirect(url_for("returns.list_returns"))

        if request.method == "POST":
            reason = request.form.get("reason", "")
            description = request.form.get("description", "").strip()
            conn.execute(
                """INSERT INTO returns (order_id,user_id,reason,description,refund_amount)
                   VALUES (?,?,?,?,?)""",
                (order_id, user["id"], reason, description, order["total_amount"])
            )
            conn.commit()
            flash("Return request submitted!", "success")
            return redirect(url_for("returns.list_returns"))

        return render_template("returns/request.html", order=order, reasons=RETURN_REASONS, user=user)
    finally:
        close_db(conn)


@returns_bp.route("/<int:id>/process", methods=["POST"])
@login_required
@role_required("Admin", "Employee")
def process_return(id):
    user = get_current_user()
    conn = get_db()
    try:
        status = request.form.get("status")
        admin_notes = request.form.get("admin_notes", "").strip()
        refund_method = request.form.get("refund_method", "Original Payment")
        refund_amount = request.form.get("refund_amount", 0)

        valid = ["Approved", "Rejected", "Refunded", "Processing"]
        if status not in valid:
            flash("Invalid status.", "danger")
            return redirect(url_for("returns.list_returns"))

        ret = conn.execute("SELECT * FROM returns WHERE id=?", (id,)).fetchone()

        conn.execute(
            """UPDATE returns SET status=?,admin_notes=?,refund_method=?,refund_amount=?,
               resolved_at=CASE WHEN ? IN ('Approved','Rejected','Refunded') THEN CURRENT_TIMESTAMP ELSE resolved_at END
               WHERE id=?""",
            (status, admin_notes, refund_method, refund_amount, status, id)
        )

        if status == "Refunded":
            # Restock the product
            order = conn.execute("SELECT * FROM orders WHERE id=?", (ret["order_id"],)).fetchone()
            if order:
                conn.execute(
                    "UPDATE inventory SET quantity=quantity+? WHERE id=?",
                    (order["quantity"], order["product_id"])
                )

        conn.commit()
        log_action(user["id"], "PROCESS_RETURN", "returns", id)
        flash(f"Return {status}.", "success")
    except Exception as e:
        logger.error(f"Error processing return: {e}")
        flash("Error processing return.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("returns.list_returns"))
