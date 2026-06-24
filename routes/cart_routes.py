"""
Shopping Cart routes for ShopNest ERP.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, get_current_user
from database import get_db, close_db
from logging_config import get_logger

logger = get_logger(__name__)
cart_bp = Blueprint("cart", __name__, url_prefix="/cart")


@cart_bp.route("/")
@login_required
def view_cart():
    """View shopping cart."""
    user = get_current_user()
    conn = get_db()
    try:
        items = conn.execute(
            """
            SELECT c.*, i.product_name, i.price, i.image_url, i.quantity as stock,
                   i.description, i.category, (c.quantity * i.price) as line_total
            FROM cart c
            JOIN inventory i ON c.product_id = i.id
            WHERE c.user_id = ?
            ORDER BY c.added_at DESC
            """,
            (user["id"],),
        ).fetchall()

        cart_total = sum(item["line_total"] for item in items)
        item_count = sum(item["quantity"] for item in items)

        return render_template("cart/cart.html", items=items, cart_total=cart_total,
                               item_count=item_count, user=user)
    except Exception as e:
        logger.error(f"Cart view error: {e}")
        flash("Could not load cart.", "danger")
        return redirect(url_for("inventory.store"))
    finally:
        close_db(conn)


@cart_bp.route("/add/<int:product_id>", methods=["POST"])
@login_required
def add_to_cart(product_id):
    """Add a product to cart."""
    user = get_current_user()
    quantity = int(request.form.get("quantity", 1))
    conn = get_db()
    try:
        product = conn.execute(
            "SELECT * FROM inventory WHERE id=? AND is_active=1", (product_id,)
        ).fetchone()

        if not product:
            if request.is_json:
                return jsonify({"success": False, "message": "Product not found."})
            flash("Product not found.", "danger")
            return redirect(url_for("inventory.store"))

        if product["quantity"] < quantity:
            if request.is_json:
                return jsonify({"success": False, "message": f"Only {product['quantity']} in stock."})
            flash(f"Only {product['quantity']} in stock.", "warning")
            return redirect(url_for("inventory.store"))

        existing = conn.execute(
            "SELECT * FROM cart WHERE user_id=? AND product_id=?",
            (user["id"], product_id),
        ).fetchone()

        if existing:
            new_qty = existing["quantity"] + quantity
            if new_qty > product["quantity"]:
                new_qty = product["quantity"]
            conn.execute(
                "UPDATE cart SET quantity=?, added_at=CURRENT_TIMESTAMP WHERE user_id=? AND product_id=?",
                (new_qty, user["id"], product_id),
            )
        else:
            conn.execute(
                "INSERT INTO cart (user_id, product_id, quantity) VALUES (?,?,?)",
                (user["id"], product_id, quantity),
            )

        conn.commit()

        # Get updated cart count
        count = conn.execute(
            "SELECT SUM(quantity) as total FROM cart WHERE user_id=?", (user["id"],)
        ).fetchone()["total"] or 0

        if request.is_json:
            return jsonify({"success": True, "message": "Added to cart!", "cart_count": count})

        flash(f"'{product['product_name']}' added to cart!", "success")
        return redirect(request.referrer or url_for("inventory.store"))
    except Exception as e:
        logger.error(f"Add to cart error: {e}")
        if request.is_json:
            return jsonify({"success": False, "message": "Error adding to cart."})
        flash("Error adding to cart.", "danger")
        return redirect(url_for("inventory.store"))
    finally:
        close_db(conn)


@cart_bp.route("/update/<int:product_id>", methods=["POST"])
@login_required
def update_cart(product_id):
    """Update cart item quantity."""
    user = get_current_user()
    quantity = int(request.form.get("quantity", 1))
    conn = get_db()
    try:
        if quantity <= 0:
            conn.execute(
                "DELETE FROM cart WHERE user_id=? AND product_id=?",
                (user["id"], product_id),
            )
        else:
            product = conn.execute(
                "SELECT quantity FROM inventory WHERE id=?", (product_id,)
            ).fetchone()
            if product and quantity > product["quantity"]:
                quantity = product["quantity"]
            conn.execute(
                "UPDATE cart SET quantity=? WHERE user_id=? AND product_id=?",
                (quantity, user["id"], product_id),
            )
        conn.commit()
        flash("Cart updated.", "success")
    except Exception as e:
        logger.error(f"Update cart error: {e}")
        flash("Error updating cart.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("cart.view_cart"))


@cart_bp.route("/remove/<int:product_id>", methods=["POST"])
@login_required
def remove_from_cart(product_id):
    """Remove item from cart."""
    user = get_current_user()
    conn = get_db()
    try:
        conn.execute(
            "DELETE FROM cart WHERE user_id=? AND product_id=?",
            (user["id"], product_id),
        )
        conn.commit()
        flash("Item removed from cart.", "success")
    except Exception as e:
        logger.error(f"Remove cart error: {e}")
        flash("Error removing item.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("cart.view_cart"))


@cart_bp.route("/clear", methods=["POST"])
@login_required
def clear_cart():
    """Clear entire cart."""
    user = get_current_user()
    conn = get_db()
    try:
        conn.execute("DELETE FROM cart WHERE user_id=?", (user["id"],))
        conn.commit()
        flash("Cart cleared.", "success")
    except Exception as e:
        logger.error(f"Clear cart error: {e}")
    finally:
        close_db(conn)
    return redirect(url_for("cart.view_cart"))


@cart_bp.route("/checkout", methods=["POST"])
@login_required
def cart_checkout():
    """Convert entire cart to orders and redirect to first payment."""
    user = get_current_user()
    conn = get_db()
    try:
        items = conn.execute(
            """
            SELECT c.*, i.product_name, i.price, i.quantity as stock
            FROM cart c JOIN inventory i ON c.product_id=i.id
            WHERE c.user_id=?
            """,
            (user["id"],),
        ).fetchall()

        if not items:
            flash("Your cart is empty.", "warning")
            return redirect(url_for("cart.view_cart"))

        delivery_address = request.form.get("delivery_address", "").strip()
        if not delivery_address:
            flash("Please enter a delivery address.", "danger")
            return redirect(url_for("cart.view_cart"))

        first_order_id = None
        errors = []

        for item in items:
            if item["quantity"] > item["stock"]:
                errors.append(f"'{item['product_name']}': only {item['stock']} in stock.")
                continue

            total = item["price"] * item["quantity"]
            cursor = conn.execute(
                """INSERT INTO orders (product_id, user_id, quantity, total_amount,
                   status, delivery_address) VALUES (?,?,?,?,?,?)""",
                (item["product_id"], user["id"], item["quantity"], total,
                 "Pending", delivery_address),
            )
            order_id = cursor.lastrowid
            if first_order_id is None:
                first_order_id = order_id

            conn.execute(
                "UPDATE inventory SET quantity=quantity-?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (item["quantity"], item["product_id"]),
            )

        # Clear cart
        conn.execute("DELETE FROM cart WHERE user_id=?", (user["id"],))
        conn.commit()

        for err in errors:
            flash(err, "warning")

        if first_order_id:
            flash(f"{len(items) - len(errors)} order(s) placed! Complete payment below.", "info")
            return redirect(url_for("payments.checkout", order_id=first_order_id))
        else:
            flash("No orders could be placed.", "danger")
            return redirect(url_for("cart.view_cart"))

    except Exception as e:
        logger.error(f"Cart checkout error: {e}")
        flash("Checkout failed. Please try again.", "danger")
        return redirect(url_for("cart.view_cart"))
    finally:
        close_db(conn)


@cart_bp.route("/count")
@login_required
def cart_count():
    """API: get cart item count."""
    user = get_current_user()
    conn = get_db()
    try:
        count = conn.execute(
            "SELECT SUM(quantity) as total FROM cart WHERE user_id=?", (user["id"],)
        ).fetchone()["total"] or 0
        return jsonify({"count": count})
    finally:
        close_db(conn)
