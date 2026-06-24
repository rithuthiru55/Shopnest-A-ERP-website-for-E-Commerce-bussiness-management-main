"""
Wishlist management routes for saving products for later.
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
from auth import login_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger
import sqlite3

logger = get_logger(__name__)

wishlist_bp = Blueprint("wishlist", __name__, url_prefix="/wishlist")


@wishlist_bp.route("/")
@login_required
def view_wishlist():
    """View user's wishlist."""
    user = get_current_user()
    conn = get_db()

    try:
        wishlist_items = conn.execute(
            """
            SELECT w.*, i.product_name, i.price, i.image_url, i.quantity as stock
            FROM wishlist w
            JOIN inventory i ON w.product_id = i.id
            WHERE w.user_id = ?
            ORDER BY w.added_at DESC
        """,
            (user["id"],),
        ).fetchall()

        return render_template(
            "wishlist.html", wishlist_items=wishlist_items, user=user
        )

    except Exception as e:
        logger.error(f"Error loading wishlist: {e}")
        flash("Failed to load wishlist.", "danger")
        return redirect(url_for("inventory.list_inventory"))
    finally:
        close_db(conn)


@wishlist_bp.route("/add/<int:product_id>", methods=["POST"])
@login_required
def add_to_wishlist(product_id):
    """Add product to wishlist."""
    user = get_current_user()
    conn = get_db()

    try:
        # Check if product exists
        product = conn.execute(
            "SELECT * FROM inventory WHERE id = ? AND is_active = 1", (product_id,)
        ).fetchone()

        if not product:
            return jsonify({"success": False, "message": "Product not found"}), 404

        # Check if already in wishlist
        existing = conn.execute(
            "SELECT * FROM wishlist WHERE user_id = ? AND product_id = ?",
            (user["id"], product_id),
        ).fetchone()

        if existing:
            return jsonify(
                {"success": False, "message": "Already in wishlist"}
            ), 400

        # Add to wishlist
        conn.execute(
            """
            INSERT INTO wishlist (user_id, product_id)
            VALUES (?, ?)
        """,
            (user["id"], product_id),
        )
        conn.commit()

        log_action(user["id"], "ADD_TO_WISHLIST", "inventory", product_id)
        logger.info(f"Product {product_id} added to wishlist by user {user['id']}")

        return jsonify({"success": True, "message": "Added to wishlist"})

    except Exception as e:
        logger.error(f"Error adding to wishlist: {e}")
        return jsonify({"success": False, "message": "Error adding to wishlist"}), 500
    finally:
        close_db(conn)


@wishlist_bp.route("/remove/<int:product_id>", methods=["POST"])
@login_required
def remove_from_wishlist(product_id):
    """Remove product from wishlist."""
    user = get_current_user()
    conn = get_db()

    try:
        conn.execute(
            "DELETE FROM wishlist WHERE user_id = ? AND product_id = ?",
            (user["id"], product_id),
        )
        conn.commit()

        log_action(user["id"], "REMOVE_FROM_WISHLIST", "inventory", product_id)
        logger.info(
            f"Product {product_id} removed from wishlist by user {user['id']}"
        )

        return jsonify({"success": True, "message": "Removed from wishlist"})

    except Exception as e:
        logger.error(f"Error removing from wishlist: {e}")
        return (
            jsonify(
                {"success": False, "message": "Error removing from wishlist"}
            ),
            500,
        )
    finally:
        close_db(conn)


@wishlist_bp.route("/move-to-cart/<int:product_id>", methods=["POST"])
@login_required
def move_to_cart(product_id):
    """Move wishlist item to cart."""
    user = get_current_user()
    conn = get_db()

    try:
        # Get product details
        product = conn.execute(
            "SELECT * FROM inventory WHERE id = ? AND is_active = 1", (product_id,)
        ).fetchone()

        if not product:
            return jsonify({"success": False, "message": "Product not found"}), 404

        # Check stock
        if product["quantity"] <= 0:
            return jsonify({"success": False, "message": "Out of stock"}), 400

        # Add to cart
        existing_cart = conn.execute(
            "SELECT * FROM cart WHERE user_id = ? AND product_id = ?",
            (user["id"], product_id),
        ).fetchone()

        if existing_cart:
            conn.execute(
                "UPDATE cart SET quantity = quantity + 1 WHERE user_id = ? AND product_id = ?",
                (user["id"], product_id),
            )
        else:
            conn.execute(
                "INSERT INTO cart (user_id, product_id, quantity) VALUES (?, ?, 1)",
                (user["id"], product_id),
            )

        # Remove from wishlist
        conn.execute(
            "DELETE FROM wishlist WHERE user_id = ? AND product_id = ?",
            (user["id"], product_id),
        )

        conn.commit()

        log_action(user["id"], "WISHLIST_TO_CART", "inventory", product_id)

        return jsonify({"success": True, "message": "Moved to cart"})

    except Exception as e:
        logger.error(f"Error moving to cart: {e}")
        return (
            jsonify({"success": False, "message": "Error moving to cart"}),
            500,
        )
    finally:
        close_db(conn)


@wishlist_bp.route("/check/<int:product_id>")
@login_required
def check_wishlist(product_id):
    """Check if product is in wishlist."""
    user = get_current_user()
    conn = get_db()

    try:
        item = conn.execute(
            "SELECT * FROM wishlist WHERE user_id = ? AND product_id = ?",
            (user["id"], product_id),
        ).fetchone()

        return jsonify({"in_wishlist": item is not None})

    except Exception as e:
        logger.error(f"Error checking wishlist: {e}")
        return jsonify({"error": "Error checking wishlist"}), 500
    finally:
        close_db(conn)
