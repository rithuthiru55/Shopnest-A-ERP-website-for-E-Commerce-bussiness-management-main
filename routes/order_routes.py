"""
Order management routes for placing and managing orders.
"""

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
)
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger
from datetime import datetime
import sqlite3

logger = get_logger(__name__)

order_bp = Blueprint("orders", __name__, url_prefix="/orders")


@order_bp.route("/")
@login_required
def list_orders():
    """List all orders."""
    user = get_current_user()
    conn = get_db()

    try:
        if user["role"] == "User":
            # Users only see their own orders
            orders = conn.execute(
                """
                SELECT o.*, i.product_name, u.full_name,
                       COALESCE(o.payment_status, 'Pending') as payment_status
                FROM orders o
                JOIN inventory i ON o.product_id = i.id
                JOIN users u ON o.user_id = u.id
                WHERE o.user_id = ?
                ORDER BY o.order_date DESC
            """,
                (user["id"],),
            ).fetchall()
        else:
            # Admin/Employee see all orders
            orders = conn.execute(
                """
                SELECT o.*, i.product_name, u.full_name,
                       COALESCE(o.payment_status, 'Pending') as payment_status
                FROM orders o
                JOIN inventory i ON o.product_id = i.id
                JOIN users u ON o.user_id = u.id
                ORDER BY o.order_date DESC
            """
            ).fetchall()

        return render_template("orders.html", orders=orders, user=user)
    except Exception as e:
        logger.error(f"Error listing orders: {e}")
        flash("Failed to load orders.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@order_bp.route("/add", methods=["GET", "POST"])
@login_required
def add_order():
    """Create new order."""
    user = get_current_user()
    conn = get_db()

    try:
        if request.method == "POST":
            product_id = request.form.get("product_id")
            quantity = request.form.get("quantity", 0)

            if not product_id or not quantity:
                flash("Product and quantity are required.", "danger")
                return redirect(url_for("orders.add_order"))

            quantity = int(quantity)
            if quantity <= 0:
                flash("Quantity must be greater than 0.", "danger")
                return redirect(url_for("orders.add_order"))

            # Check stock and get price
            product = conn.execute(
                "SELECT * FROM inventory WHERE id = ? AND is_active = 1",
                (product_id,),
            ).fetchone()

            if not product:
                flash("Product not found.", "danger")
                return redirect(url_for("orders.add_order"))

            if product["quantity"] < quantity:
                flash(
                    f"Insufficient stock. Available: {product['quantity']}",
                    "danger",
                )
                return redirect(url_for("orders.add_order"))

            # Create order
            total_amount = product["price"] * quantity
            delivery_address = request.form.get("delivery_address", "").strip()
            coupon_code = request.form.get("coupon_code", "").strip().upper()
            discount_amount = 0.0

            # Apply coupon if provided
            if coupon_code:
                from datetime import date
                today = date.today().isoformat()
                coupon = conn.execute(
                    """SELECT * FROM coupons WHERE code=? AND is_active=1
                       AND (valid_from IS NULL OR valid_from<=?)
                       AND (valid_until IS NULL OR valid_until>=?)
                       AND used_count < max_uses""",
                    (coupon_code, today, today)
                ).fetchone()
                if coupon and total_amount >= coupon["min_order_amount"]:
                    if coupon["discount_type"] == "Percentage":
                        discount_amount = total_amount * coupon["discount_value"] / 100
                    else:
                        discount_amount = min(coupon["discount_value"], total_amount)
                    conn.execute("UPDATE coupons SET used_count=used_count+1 WHERE code=?", (coupon_code,))

            final_amount = max(0, total_amount - discount_amount)

            cursor = conn.execute(
                """
                INSERT INTO orders (product_id, user_id, quantity, total_amount, status,
                                    delivery_address, coupon_code, discount_amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (product_id, user["id"], quantity, final_amount, "Pending",
                 delivery_address or None, coupon_code or None, discount_amount),
            )
            new_order_id = cursor.lastrowid

            # Update inventory
            new_quantity = product["quantity"] - quantity
            conn.execute(
                "UPDATE inventory SET quantity = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (new_quantity, product_id),
            )

            conn.commit()

            log_action(user["id"], "CREATE_ORDER", "orders", new_order_id)
            flash("Order placed! Please complete your payment.", "info")
            logger.info(
                f"Order placed by user {user['id']} for product {product_id}"
            )

            return redirect(url_for("payments.checkout", order_id=new_order_id))

        # Get available products
        products = conn.execute(
            """
            SELECT * FROM inventory 
            WHERE quantity > 0 AND is_active = 1
            ORDER BY product_name ASC
        """
        ).fetchall()

        return render_template("add_order.html", products=products, user=user)

    except ValueError as e:
        flash("Invalid input data.", "danger")
    except Exception as e:
        logger.error(f"Error creating order: {e}")
        flash("An error occurred while creating order.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("orders.list_orders"))


@order_bp.route("/<int:id>/update-status", methods=["POST"])
@login_required
@role_required("Admin", "Employee")
def update_order_status(id):
    """Update order status."""
    user = get_current_user()
    status = request.form.get("status")

    conn = get_db()
    try:
        # Validate status
        valid_statuses = ["Pending", "Processing", "Shipped", "Completed", "Cancelled"]
        if status not in valid_statuses:
            flash("Invalid status.", "danger")
            return redirect(url_for("orders.list_orders"))

        conn.execute(
            """
            UPDATE orders 
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (status, id),
        )
        conn.commit()

        log_action(user["id"], "UPDATE_ORDER_STATUS", "orders", id)
        flash("Order status updated successfully!", "success")
        logger.info(f"Order {id} status updated to {status} by user {user['id']}")

    except Exception as e:
        logger.error(f"Error updating order status: {e}")
        flash("An error occurred while updating order status.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("orders.list_orders"))


@order_bp.route("/<int:id>/cancel", methods=["POST"])
@login_required
def cancel_order(id):
    """Cancel order (for user's own orders)."""
    user = get_current_user()
    conn = get_db()

    try:
        order = conn.execute(
            "SELECT * FROM orders WHERE id = ?", (id,)
        ).fetchone()

        if not order:
            flash("Order not found.", "danger")
            return redirect(url_for("orders.list_orders"))

        # Only user who placed order or admin can cancel
        if order["user_id"] != user["id"] and user["role"] != "Admin":
            flash("You do not have permission to cancel this order.", "danger")
            return redirect(url_for("orders.list_orders"))

        # Only cancel pending orders
        if order["status"] != "Pending":
            flash("Only pending orders can be cancelled.", "danger")
            return redirect(url_for("orders.list_orders"))

        # Restore inventory
        conn.execute(
            """
            UPDATE inventory 
            SET quantity = quantity + ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (order["quantity"], order["product_id"]),
        )

        # Cancel order
        conn.execute(
            """
            UPDATE orders 
            SET status = 'Cancelled', updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (id,),
        )

        conn.commit()

        log_action(user["id"], "CANCEL_ORDER", "orders", id)
        flash("Order cancelled successfully!", "success")
        logger.info(f"Order {id} cancelled by user {user['id']}")

    except Exception as e:
        logger.error(f"Error cancelling order: {e}")
        flash("An error occurred while cancelling order.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("orders.list_orders"))
