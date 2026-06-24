"""
Customer management routes for customer database and profiles.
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
import sqlite3
from datetime import datetime

logger = get_logger(__name__)

customer_bp = Blueprint("customers", __name__, url_prefix="/customers")


@customer_bp.route("/")
@login_required
@role_required("Admin", "Employee", "User")
def list_customers():
    """List all customers."""
    user = get_current_user()
    conn = get_db()

    try:
        # Only employees and admins see all customers, users see their own
        if user["role"] == "User":
            # Customers table is B2B; regular users see all active customers
            customers = conn.execute(
                """
                SELECT * FROM customers
                WHERE is_active = 1
                ORDER BY company_name ASC
            """
            ).fetchall()
        else:
            customers = conn.execute(
                """
                SELECT * FROM customers 
                WHERE is_active = 1
                ORDER BY company_name ASC
            """
            ).fetchall()

        return render_template(
            "customers/list.html", customers=customers, user=user
        )
    except Exception as e:
        logger.error(f"Error listing customers: {e}")
        flash("Failed to load customers.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@customer_bp.route("/add", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def add_customer():
    """Add new customer."""
    user = get_current_user()

    if request.method == "POST":
        company_name = request.form.get("company_name", "").strip()
        contact_name = request.form.get("contact_name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        state = request.form.get("state", "").strip()
        zip_code = request.form.get("zip_code", "").strip()
        country = request.form.get("country", "").strip()
        tax_id = request.form.get("tax_id", "").strip()
        credit_limit = request.form.get("credit_limit", 0)
        customer_type = request.form.get("customer_type", "B2B")

        # Validation
        errors = []
        if not company_name:
            errors.append("Company name is required")
        if not email or "@" not in email:
            errors.append("Valid email is required")

        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("customers/add.html", user=user)

        conn = get_db()
        try:
            conn.execute(
                """
                INSERT INTO customers 
                (company_name, contact_name, email, phone, address, city, 
                 state, zip_code, country, tax_id, credit_limit, customer_type)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    company_name,
                    contact_name,
                    email,
                    phone,
                    address,
                    city,
                    state,
                    zip_code,
                    country,
                    tax_id,
                    credit_limit,
                    customer_type,
                ),
            )
            conn.commit()

            log_action(user["id"], "CREATE_CUSTOMER")
            flash("Customer added successfully!", "success")
            logger.info(f"New customer added: {company_name} by user {user['id']}")

            return redirect(url_for("customers.list_customers"))

        except sqlite3.IntegrityError:
            flash("Email or tax ID already exists.", "danger")
        except Exception as e:
            logger.error(f"Error adding customer: {e}")
            flash("An error occurred while adding customer.", "danger")
        finally:
            close_db(conn)

    return render_template("customers/add.html", user=user)


@customer_bp.route("/<int:id>/view")
@login_required
def view_customer(id):
    """View customer details and history."""
    user = get_current_user()
    conn = get_db()

    try:
        customer = conn.execute(
            "SELECT * FROM customers WHERE id = ? AND is_active = 1", (id,)
        ).fetchone()

        if not customer:
            flash("Customer not found.", "danger")
            return redirect(url_for("customers.list_customers"))

        # Get customer's order history — note: orders are linked via user email match
        # since orders use user_id (not customer_id)
        orders = conn.execute(
            """
            SELECT o.*, i.product_name
            FROM orders o
            JOIN inventory i ON o.product_id = i.id
            JOIN users u ON o.user_id = u.id
            WHERE u.email = ?
            ORDER BY o.order_date DESC
            LIMIT 10
        """,
            (customer["email"],),
        ).fetchall()

        # Get customer statistics
        stats = conn.execute(
            """
            SELECT
                COUNT(*) as total_orders,
                SUM(total_amount) as total_spent,
                AVG(total_amount) as avg_order,
                MAX(order_date) as last_order
            FROM orders o
            JOIN users u ON o.user_id = u.id
            WHERE u.email = ?
        """,
            (customer["email"],),
        ).fetchone()

        return render_template(
            "customers/view.html",
            customer=customer,
            orders=orders,
            stats=stats,
            user=user,
        )

    except Exception as e:
        logger.error(f"Error viewing customer: {e}")
        flash("Failed to load customer details.", "danger")
        return redirect(url_for("customers.list_customers"))
    finally:
        close_db(conn)


@customer_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def edit_customer(id):
    """Edit customer details."""
    user = get_current_user()
    conn = get_db()

    try:
        customer = conn.execute(
            "SELECT * FROM customers WHERE id = ? AND is_active = 1", (id,)
        ).fetchone()

        if not customer:
            flash("Customer not found.", "danger")
            return redirect(url_for("customers.list_customers"))

        if request.method == "POST":
            company_name = request.form.get("company_name", "").strip()
            contact_name = request.form.get("contact_name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            address = request.form.get("address", "").strip()
            city = request.form.get("city", "").strip()
            state = request.form.get("state", "").strip()
            zip_code = request.form.get("zip_code", "").strip()
            country = request.form.get("country", "").strip()
            credit_limit = request.form.get("credit_limit", 0)

            conn.execute(
                """
                UPDATE customers
                SET company_name = ?, contact_name = ?, email = ?, phone = ?,
                    address = ?, city = ?, state = ?, zip_code = ?, 
                    country = ?, credit_limit = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """,
                (
                    company_name,
                    contact_name,
                    email,
                    phone,
                    address,
                    city,
                    state,
                    zip_code,
                    country,
                    credit_limit,
                    id,
                ),
            )
            conn.commit()

            log_action(user["id"], "UPDATE_CUSTOMER", "customers", id)
            flash("Customer updated successfully!", "success")
            logger.info(f"Customer {id} updated by user {user['id']}")

            return redirect(url_for("customers.view_customer", id=id))

        return render_template("customers/edit.html", customer=customer, user=user)

    except Exception as e:
        logger.error(f"Error editing customer: {e}")
        flash("An error occurred while updating customer.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("customers.list_customers"))


@customer_bp.route("/<int:id>/delete", methods=["POST"])
@login_required
@role_required("Admin", "Employee")
def delete_customer(id):
    """Soft delete customer."""
    user = get_current_user()
    conn = get_db()

    try:
        conn.execute(
            """
            UPDATE customers 
            SET is_active = 0, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (id,),
        )
        conn.commit()

        log_action(user["id"], "DELETE_CUSTOMER", "customers", id)
        flash("Customer deleted successfully!", "success")
        logger.info(f"Customer {id} deleted by user {user['id']}")

    except Exception as e:
        logger.error(f"Error deleting customer: {e}")
        flash("An error occurred while deleting customer.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("customers.list_customers"))


@customer_bp.route("/search")
@login_required
def search_customers():
    """Search customers by name or email."""
    query = request.args.get("q", "").strip()
    conn = get_db()

    try:
        customers = conn.execute(
            """
            SELECT * FROM customers 
            WHERE is_active = 1 AND 
            (company_name LIKE ? OR email LIKE ? OR contact_name LIKE ?)
            LIMIT 10
        """,
            (f"%{query}%", f"%{query}%", f"%{query}%"),
        ).fetchall()

        return jsonify(
            [
                {
                    "id": c["id"],
                    "company_name": c["company_name"],
                    "email": c["email"],
                }
                for c in customers
            ]
        )

    except Exception as e:
        logger.error(f"Error searching customers: {e}")
        return jsonify({"error": "Search failed"}), 500
    finally:
        close_db(conn)
