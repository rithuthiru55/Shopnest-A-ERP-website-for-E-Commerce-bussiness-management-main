"""
Product Reviews routes for ShopNest ERP.
NOTE: Uses the `reviews` table (not the removed `product_reviews` table).
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, get_current_user
from database import get_db, close_db
from logging_config import get_logger

logger = get_logger(__name__)
reviews_bp = Blueprint("reviews", __name__, url_prefix="/reviews")


@reviews_bp.route("/product/<int:product_id>")
def product_reviews(product_id):
    """View all reviews for a product."""
    conn = get_db()
    try:
        product = conn.execute(
            "SELECT * FROM inventory WHERE id=? AND is_active=1", (product_id,)
        ).fetchone()
        if not product:
            flash("Product not found.", "danger")
            return redirect(url_for("inventory.store"))

        reviews = conn.execute(
            """SELECT r.*, u.full_name, u.username
               FROM reviews r JOIN users u ON r.user_id=u.id
               WHERE r.product_id=? AND r.is_active=1
               ORDER BY r.created_at DESC""",
            (product_id,),
        ).fetchall()

        avg_rating = conn.execute(
            "SELECT AVG(rating) as avg, COUNT(*) as count FROM reviews WHERE product_id=? AND is_active=1",
            (product_id,),
        ).fetchone()

        return render_template(
            "reviews/product_reviews.html",
            product=product, reviews=reviews, avg_rating=avg_rating,
        )
    finally:
        close_db(conn)


@reviews_bp.route("/add/<int:product_id>", methods=["POST"])
@login_required
def add_review(product_id):
    """Add a product review — only for users who purchased the product."""
    user = get_current_user()
    conn = get_db()
    try:
        purchased = conn.execute(
            """SELECT id FROM orders WHERE product_id=? AND user_id=?
               AND status IN ('Completed','Shipped','Delivered')""",
            (product_id, user["id"]),
        ).fetchone()
        if not purchased:
            flash("You can only review products you have purchased.", "warning")
            return redirect(url_for("inventory.store"))

        existing = conn.execute(
            "SELECT id FROM reviews WHERE product_id=? AND user_id=?",
            (product_id, user["id"]),
        ).fetchone()
        if existing:
            flash("You already reviewed this product.", "info")
            return redirect(url_for("reviews.product_reviews", product_id=product_id))

        rating = int(request.form.get("rating", 5))
        title = request.form.get("title", "").strip()
        comment = request.form.get("body", request.form.get("comment", "")).strip()

        if not 1 <= rating <= 5:
            flash("Rating must be between 1 and 5.", "danger")
            return redirect(url_for("reviews.product_reviews", product_id=product_id))

        conn.execute(
            """INSERT INTO reviews
               (product_id, user_id, order_id, rating, title, comment, is_verified_purchase)
               VALUES (?,?,?,?,?,?,1)""",
            (product_id, user["id"], purchased["id"], rating, title, comment),
        )
        conn.commit()
        flash("Review submitted! Thank you.", "success")
    except Exception as e:
        logger.error(f"Add review error: {e}")
        flash("Error submitting review.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("reviews.product_reviews", product_id=product_id))


@reviews_bp.route("/delete/<int:review_id>", methods=["POST"])
@login_required
def delete_review(review_id):
    """Delete a review (admin or own review only)."""
    user = get_current_user()
    conn = get_db()
    try:
        review = conn.execute("SELECT * FROM reviews WHERE id=?", (review_id,)).fetchone()
        if not review:
            flash("Review not found.", "danger")
            return redirect(url_for("inventory.store"))
        if review["user_id"] != user["id"] and user["role"] != "Admin":
            flash("Access denied.", "danger")
            return redirect(url_for("inventory.store"))
        product_id = review["product_id"]
        conn.execute("UPDATE reviews SET is_active=0 WHERE id=?", (review_id,))
        conn.commit()
        flash("Review deleted.", "success")
        return redirect(url_for("reviews.product_reviews", product_id=product_id))
    except Exception as e:
        logger.error(f"Delete review error: {e}")
        flash("Error deleting review.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("inventory.store"))


@reviews_bp.route("/my-reviews")
@login_required
def my_reviews():
    """View current user's reviews."""
    user = get_current_user()
    conn = get_db()
    try:
        reviews = conn.execute(
            """SELECT r.*, i.product_name, i.image_url
               FROM reviews r JOIN inventory i ON r.product_id=i.id
               WHERE r.user_id=? AND r.is_active=1
               ORDER BY r.created_at DESC""",
            (user["id"],),
        ).fetchall()
        return render_template("reviews/my_reviews.html", reviews=reviews, user=user)
    finally:
        close_db(conn)
