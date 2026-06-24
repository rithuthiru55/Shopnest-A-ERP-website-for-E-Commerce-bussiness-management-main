"""
Coupon / discount code management.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger
import sqlite3

logger = get_logger(__name__)
coupons_bp = Blueprint("coupons", __name__, url_prefix="/coupons")


@coupons_bp.route("/")
@login_required
@role_required("Admin", "Employee")
def list_coupons():
    user = get_current_user()
    conn = get_db()
    try:
        coupons = conn.execute("SELECT * FROM coupons ORDER BY created_at DESC").fetchall()
        return render_template("coupons/list.html", coupons=coupons, user=user)
    finally:
        close_db(conn)


@coupons_bp.route("/add", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def add_coupon():
    user = get_current_user()
    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        description = request.form.get("description", "").strip()
        discount_type = request.form.get("discount_type", "Percentage")
        discount_value = float(request.form.get("discount_value", 0))
        min_order = float(request.form.get("min_order_amount", 0))
        max_uses = int(request.form.get("max_uses", 100))
        valid_from = request.form.get("valid_from") or None
        valid_until = request.form.get("valid_until") or None

        if not code or discount_value <= 0:
            flash("Code and discount value are required.", "danger")
            return render_template("coupons/add.html", user=user)

        conn = get_db()
        try:
            conn.execute(
                """INSERT INTO coupons (code,description,discount_type,discount_value,
                   min_order_amount,max_uses,valid_from,valid_until) VALUES (?,?,?,?,?,?,?,?)""",
                (code, description, discount_type, discount_value, min_order, max_uses, valid_from, valid_until)
            )
            conn.commit()
            flash(f"Coupon '{code}' created!", "success")
            return redirect(url_for("coupons.list_coupons"))
        except sqlite3.IntegrityError:
            flash("Coupon code already exists.", "danger")
        finally:
            close_db(conn)
    return render_template("coupons/add.html", user=user)


@coupons_bp.route("/<int:id>/toggle", methods=["POST"])
@login_required
@role_required("Admin")
def toggle_coupon(id):
    conn = get_db()
    try:
        conn.execute("UPDATE coupons SET is_active=CASE WHEN is_active=1 THEN 0 ELSE 1 END WHERE id=?", (id,))
        conn.commit()
        flash("Coupon status updated.", "success")
    finally:
        close_db(conn)
    return redirect(url_for("coupons.list_coupons"))


@coupons_bp.route("/validate", methods=["POST"])
@login_required
def validate_coupon():
    """AJAX endpoint to validate a coupon code."""
    code = request.json.get("code", "").strip().upper()
    order_amount = float(request.json.get("order_amount", 0))
    conn = get_db()
    try:
        from datetime import date
        today = date.today().isoformat()
        coupon = conn.execute(
            """SELECT * FROM coupons WHERE code=? AND is_active=1
               AND (valid_from IS NULL OR valid_from<=?) 
               AND (valid_until IS NULL OR valid_until>=?)
               AND used_count < max_uses""",
            (code, today, today)
        ).fetchone()
        if not coupon:
            return jsonify({"valid": False, "message": "Invalid or expired coupon"})
        if order_amount < coupon["min_order_amount"]:
            return jsonify({"valid": False, "message": f"Minimum order ${coupon['min_order_amount']:.2f} required"})
        if coupon["discount_type"] == "Percentage":
            discount = order_amount * coupon["discount_value"] / 100
        else:
            discount = min(coupon["discount_value"], order_amount)
        return jsonify({
            "valid": True, "discount": round(discount, 2),
            "type": coupon["discount_type"], "value": coupon["discount_value"],
            "message": coupon["description"] or f"{coupon['discount_value']}% off"
        })
    finally:
        close_db(conn)


@coupons_bp.route("/offers")
@login_required
def user_coupons():
    """User-facing page showing available coupons/offers."""
    user = get_current_user()
    conn = get_db()
    try:
        from datetime import date
        today = date.today().isoformat()
        coupons = conn.execute(
            """SELECT * FROM coupons
               WHERE is_active=1
               AND (valid_from IS NULL OR valid_from<=?)
               AND (valid_until IS NULL OR valid_until>=?)
               AND used_count < max_uses
               ORDER BY discount_value DESC""",
            (today, today)
        ).fetchall()
        return render_template("coupons/user_coupons.html", coupons=coupons, user=user)
    finally:
        close_db(conn)
