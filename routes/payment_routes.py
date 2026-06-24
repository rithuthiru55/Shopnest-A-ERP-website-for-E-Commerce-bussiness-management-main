"""
Payment Integration Routes for ShopNest ERP.
Supports: Credit/Debit Card (Stripe simulation), UPI, Net Banking, COD, Wallet.
"""

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, jsonify, session
)
from auth import login_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger
from datetime import datetime
import sqlite3
import secrets

logger = get_logger(__name__)

payment_bp = Blueprint("payments", __name__, url_prefix="/payments")


def generate_txn_id():
    """Generate a cryptographically secure unique transaction ID."""
    return "TXN" + secrets.token_hex(8).upper()


def generate_invoice_number():
    """Generate a unique invoice number using a secure random suffix."""
    return f"INV-{datetime.now().strftime('%Y%m%d%H%M%S')}-{secrets.randbelow(900) + 100}"


# ─────────────────────────────────────────────
# Checkout – payment method selection
# ─────────────────────────────────────────────
@payment_bp.route("/checkout/<int:order_id>", methods=["GET"])
@login_required
def checkout(order_id):
    """Payment gateway selection page."""
    user = get_current_user()
    conn = get_db()
    try:
        order = conn.execute(
            """
            SELECT o.*, i.product_name, i.price as unit_price, i.image_url,
                   u.full_name, u.email
            FROM orders o
            JOIN inventory i ON o.product_id = i.id
            JOIN users u ON o.user_id = u.id
            WHERE o.id = ? AND o.user_id = ?
            """,
            (order_id, user["id"]),
        ).fetchone()

        if not order:
            flash("Order not found or access denied.", "danger")
            return redirect(url_for("orders.list_orders"))

        if order["payment_status"] == "Paid":
            flash("This order is already paid.", "info")
            return redirect(url_for("payments.payment_success", order_id=order_id))

        return render_template("payments/checkout.html", order=order, user=user)
    except Exception as e:
        logger.error(f"Checkout error: {e}")
        flash("Could not load checkout.", "danger")
        return redirect(url_for("orders.list_orders"))
    finally:
        close_db(conn)


# ─────────────────────────────────────────────
# Process payment (card / UPI / netbanking / cod / wallet)
# ─────────────────────────────────────────────
@payment_bp.route("/process/<int:order_id>", methods=["POST"])
@login_required
def process_payment(order_id):
    """Process payment for an order."""
    user = get_current_user()
    conn = get_db()
    try:
        order = conn.execute(
            """
            SELECT o.*, i.product_name FROM orders o
            JOIN inventory i ON o.product_id = i.id
            WHERE o.id = ? AND o.user_id = ?
            """,
            (order_id, user["id"]),
        ).fetchone()

        if not order:
            flash("Order not found.", "danger")
            return redirect(url_for("orders.list_orders"))

        if order["payment_status"] == "Paid":
            flash("Already paid!", "info")
            return redirect(url_for("payments.payment_success", order_id=order_id))

        payment_method = request.form.get("payment_method", "")
        amount = order["total_amount"]

        # ── Simulate payment processing ──
        success, message = _simulate_payment(payment_method, request.form, amount)

        txn_id = generate_txn_id()

        if success:
            # Update order
            conn.execute(
                """UPDATE orders SET payment_status='Paid', payment_method=?,
                   payment_txn_id=?, status='Processing',
                   updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (payment_method, txn_id, order_id),
            )

            # Auto-generate invoice
            inv_num = generate_invoice_number()
            existing_inv = conn.execute(
                "SELECT id FROM invoices WHERE order_id=?", (order_id,)
            ).fetchone()
            if not existing_inv:
                conn.execute(
                    """INSERT INTO invoices (order_id, invoice_number, status)
                       VALUES (?, ?, 'Paid')""",
                    (order_id, inv_num),
                )

            # Save payment record
            conn.execute(
                """INSERT INTO payments
                   (order_id, user_id, amount, payment_method, txn_id, status, gateway_response)
                   VALUES (?, ?, ?, ?, ?, 'Success', ?)""",
                (order_id, user["id"], amount, payment_method, txn_id,
                 f"Simulated success via {payment_method}"),
            )

            conn.commit()
            log_action(user["id"], "PAYMENT_SUCCESS", "payments", order_id)
            log_action(user["id"], "GENERATE_INVOICE", "invoices", order_id,
                       new_values={"invoice_number": inv_num, "order_id": order_id})
            flash(f"Payment successful! Transaction ID: {txn_id}", "success")
            return redirect(url_for("payments.payment_success", order_id=order_id))
        else:
            # Save failed payment record
            conn.execute(
                """INSERT INTO payments
                   (order_id, user_id, amount, payment_method, txn_id, status, gateway_response)
                   VALUES (?, ?, ?, ?, ?, 'Failed', ?)""",
                (order_id, user["id"], amount, payment_method, txn_id, message),
            )
            conn.commit()
            flash(f"Payment failed: {message}", "danger")
            return redirect(url_for("payments.checkout", order_id=order_id))

    except Exception as e:
        logger.error(f"Payment processing error: {e}")
        flash("Payment processing error. Please try again.", "danger")
        return redirect(url_for("payments.checkout", order_id=order_id))
    finally:
        close_db(conn)


def _simulate_payment(method, form_data, amount):
    """
    Simulate payment gateway processing.
    Returns (success: bool, message: str)
    """
    if method == "card":
        card_number = form_data.get("card_number", "").replace(" ", "")
        expiry = form_data.get("card_expiry", "")
        cvv = form_data.get("card_cvv", "")
        name = form_data.get("card_name", "")

        if not all([card_number, expiry, cvv, name]):
            return False, "All card details are required."
        if len(card_number) < 12 or not card_number.isdigit():
            return False, "Invalid card number."
        if len(cvv) < 3:
            return False, "Invalid CVV."
        # Simulate decline for test card 4000000000000002
        if card_number == "4000000000000002":
            return False, "Card declined. Insufficient funds."
        return True, "Card payment successful."

    elif method == "upi":
        upi_id = form_data.get("upi_id", "")
        if not upi_id or "@" not in upi_id:
            return False, "Enter a valid UPI ID (e.g. name@upi)."
        return True, "UPI payment successful."

    elif method == "netbanking":
        bank = form_data.get("bank", "")
        if not bank:
            return False, "Please select a bank."
        return True, "Net banking payment successful."

    elif method == "cod":
        if amount > 10000:
            return False, "COD not available for orders above $10,000."
        return True, "Cash on Delivery confirmed."

    elif method == "wallet":
        wallet = form_data.get("wallet_type", "")
        if not wallet:
            return False, "Please select a wallet."
        return True, f"{wallet} wallet payment successful."

    return False, "Invalid payment method."


# ─────────────────────────────────────────────
# Payment success page
# ─────────────────────────────────────────────
@payment_bp.route("/success/<int:order_id>")
@login_required
def payment_success(order_id):
    user = get_current_user()
    conn = get_db()
    try:
        order = conn.execute(
            """
            SELECT o.*, i.product_name, i.image_url, u.full_name, u.email
            FROM orders o
            JOIN inventory i ON o.product_id = i.id
            JOIN users u ON o.user_id = u.id
            WHERE o.id = ? AND o.user_id = ?
            """,
            (order_id, user["id"]),
        ).fetchone()

        invoice = conn.execute(
            "SELECT * FROM invoices WHERE order_id=?", (order_id,)
        ).fetchone()

        payment = conn.execute(
            "SELECT * FROM payments WHERE order_id=? ORDER BY id DESC LIMIT 1",
            (order_id,),
        ).fetchone()

        if not order:
            flash("Order not found.", "danger")
            return redirect(url_for("orders.list_orders"))

        return render_template(
            "payments/success.html",
            order=order, invoice=invoice, payment=payment, user=user
        )
    except Exception as e:
        logger.error(f"Success page error: {e}")
        flash("Could not load payment confirmation.", "danger")
        return redirect(url_for("orders.list_orders"))
    finally:
        close_db(conn)


# ─────────────────────────────────────────────
# Payment history (admin/employee)
# ─────────────────────────────────────────────
@payment_bp.route("/history")
@login_required
def payment_history():
    user = get_current_user()
    conn = get_db()
    try:
        if user["role"] == "User":
            payments = conn.execute(
                """
                SELECT p.*, o.total_amount, i.product_name, u.full_name
                FROM payments p
                JOIN orders o ON p.order_id = o.id
                JOIN inventory i ON o.product_id = i.id
                JOIN users u ON p.user_id = u.id
                WHERE p.user_id = ?
                ORDER BY p.created_at DESC
                """,
                (user["id"],),
            ).fetchall()
        else:
            payments = conn.execute(
                """
                SELECT p.*, o.total_amount, i.product_name, u.full_name
                FROM payments p
                JOIN orders o ON p.order_id = o.id
                JOIN inventory i ON o.product_id = i.id
                JOIN users u ON p.user_id = u.id
                ORDER BY p.created_at DESC
                """
            ).fetchall()

        # Stats for admin
        stats = {}
        if user["role"] in ("Admin", "Employee"):
            stats = conn.execute(
                """
                SELECT
                  COUNT(*) as total_transactions,
                  SUM(CASE WHEN status='Success' THEN amount ELSE 0 END) as total_revenue,
                  SUM(CASE WHEN status='Failed' THEN 1 ELSE 0 END) as failed_count,
                  SUM(CASE WHEN status='Refunded' THEN amount ELSE 0 END) as refunded_amount
                FROM payments
                """
            ).fetchone()

        return render_template(
            "payments/history.html",
            payments=payments, stats=stats, user=user
        )
    except Exception as e:
        logger.error(f"Payment history error: {e}")
        flash("Failed to load payment history.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


# ─────────────────────────────────────────────
# Refund
# ─────────────────────────────────────────────
@payment_bp.route("/refund/<int:payment_id>", methods=["POST"])
@login_required
def process_refund(payment_id):
    """Admin: process a refund."""
    user = get_current_user()
    if user["role"] not in ("Admin", "Employee"):
        flash("Access denied.", "danger")
        return redirect(url_for("payments.payment_history"))

    conn = get_db()
    try:
        payment = conn.execute(
            "SELECT * FROM payments WHERE id=?", (payment_id,)
        ).fetchone()

        if not payment:
            flash("Payment not found.", "danger")
            return redirect(url_for("payments.payment_history"))

        if payment["status"] != "Success":
            flash("Only successful payments can be refunded.", "warning")
            return redirect(url_for("payments.payment_history"))

        conn.execute(
            "UPDATE payments SET status='Refunded', updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (payment_id,),
        )
        conn.execute(
            "UPDATE orders SET payment_status='Refunded', status='Cancelled', updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (payment["order_id"],),
        )
        conn.execute(
            "UPDATE invoices SET status='Refunded' WHERE order_id=?",
            (payment["order_id"],),
        )

        # Restore inventory
        order = conn.execute(
            "SELECT * FROM orders WHERE id=?", (payment["order_id"],)
        ).fetchone()
        if order:
            conn.execute(
                "UPDATE inventory SET quantity=quantity+?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (order["quantity"], order["product_id"]),
            )

        conn.commit()
        log_action(user["id"], "REFUND", "payments", payment_id)
        flash("Refund processed successfully.", "success")
    except Exception as e:
        logger.error(f"Refund error: {e}")
        flash("Refund failed.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("payments.payment_history"))


# ─────────────────────────────────────────────
# API: validate coupon (used by JS)
# ─────────────────────────────────────────────
@payment_bp.route("/api/validate-coupon", methods=["POST"])
@login_required
def validate_coupon_api():
    data = request.get_json() or {}
    code = data.get("code", "").upper()
    order_amount = float(data.get("order_amount", 0))
    conn = get_db()
    try:
        from datetime import date
        today = date.today().isoformat()
        coupon = conn.execute(
            """SELECT * FROM coupons WHERE code=? AND is_active=1
               AND (valid_from IS NULL OR valid_from<=?)
               AND (valid_until IS NULL OR valid_until>=?)
               AND used_count < max_uses""",
            (code, today, today),
        ).fetchone()
        if not coupon:
            return jsonify({"valid": False, "message": "Invalid or expired coupon."})
        if order_amount < coupon["min_order_amount"]:
            return jsonify({
                "valid": False,
                "message": f"Minimum order ${coupon['min_order_amount']:.2f} required."
            })
        if coupon["discount_type"] == "Percentage":
            discount = order_amount * coupon["discount_value"] / 100
        else:
            discount = min(coupon["discount_value"], order_amount)
        return jsonify({
            "valid": True,
            "discount": round(discount, 2),
            "message": f"{coupon['discount_value']}{'%' if coupon['discount_type']=='Percentage' else '$'} off applied!"
        })
    except Exception as e:
        logger.error(f"Coupon validate error: {e}")
        return jsonify({"valid": False, "message": "Error validating coupon."})
    finally:
        close_db(conn)
