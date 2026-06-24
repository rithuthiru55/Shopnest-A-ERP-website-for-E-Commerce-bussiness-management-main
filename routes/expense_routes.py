"""
Expense tracking for company expenses.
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
from datetime import datetime, timedelta
import sqlite3

logger = get_logger(__name__)

expense_bp = Blueprint("expenses", __name__, url_prefix="/expenses")


@expense_bp.route("/")
@login_required
@role_required("Admin", "Employee")
def list_expenses():
    """List all expenses with filters."""
    user = get_current_user()
    conn = get_db()

    # Get filter parameters
    category = request.args.get("category")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    try:
        query = """
            SELECT e.*, u.full_name
            FROM expenses e
            JOIN users u ON e.created_by = u.id
            WHERE e.is_active = 1
        """
        params = []

        if category:
            query += " AND e.category = ?"
            params.append(category)

        if start_date:
            query += " AND DATE(e.expense_date) >= ?"
            params.append(start_date)

        if end_date:
            query += " AND DATE(e.expense_date) <= ?"
            params.append(end_date)

        query += " ORDER BY e.expense_date DESC"

        expenses = conn.execute(query, params).fetchall()

        # Get categories for filter
        categories = conn.execute(
            "SELECT DISTINCT category FROM expenses WHERE is_active = 1"
        ).fetchall()

        # Calculate statistics
        total = conn.execute(
            "SELECT SUM(amount) as total FROM expenses WHERE is_active = 1"
        ).fetchone()

        return render_template(
            "expenses/list.html",
            expenses=expenses,
            categories=[c["category"] for c in categories],
            total=total["total"] or 0,
            user=user,
        )

    except Exception as e:
        logger.error(f"Error listing expenses: {e}")
        flash("Failed to load expenses.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@expense_bp.route("/add", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def add_expense():
    """Add new expense."""
    user = get_current_user()

    if request.method == "POST":
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        amount = request.form.get("amount", 0)
        expense_date = request.form.get("expense_date")
        payment_method = request.form.get("payment_method", "Cash")
        notes = request.form.get("notes", "").strip()

        # Validation
        errors = []
        if not category:
            errors.append("Category is required")
        if not description:
            errors.append("Description is required")
        if not amount or float(amount) <= 0:
            errors.append("Amount must be greater than 0")
        if not expense_date:
            errors.append("Date is required")

        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("expenses/add.html", user=user)

        conn = get_db()
        try:
            conn.execute(
                """
                INSERT INTO expenses (category, description, amount, expense_date, 
                                      payment_method, notes, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                (category, description, amount, expense_date, payment_method, notes, user["id"]),
            )
            conn.commit()

            log_action(user["id"], "CREATE_EXPENSE")
            flash("Expense added successfully!", "success")
            logger.info(f"New expense added: {category} ${amount} by user {user['id']}")

            return redirect(url_for("expenses.list_expenses"))

        except Exception as e:
            logger.error(f"Error adding expense: {e}")
            flash("An error occurred while adding expense.", "danger")
        finally:
            close_db(conn)

    return render_template("expenses/add.html", user=user)


@expense_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def edit_expense(id):
    """Edit expense."""
    user = get_current_user()
    conn = get_db()

    try:
        expense = conn.execute(
            "SELECT * FROM expenses WHERE id = ? AND is_active = 1", (id,)
        ).fetchone()

        if not expense:
            flash("Expense not found.", "danger")
            return redirect(url_for("expenses.list_expenses"))

        if request.method == "POST":
            category = request.form.get("category", "").strip()
            description = request.form.get("description", "").strip()
            amount = request.form.get("amount", 0)
            expense_date = request.form.get("expense_date")
            notes = request.form.get("notes", "").strip()

            conn.execute(
                """
                UPDATE expenses
                SET category = ?, description = ?, amount = ?, 
                    expense_date = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """,
                (category, description, amount, expense_date, notes, id),
            )
            conn.commit()

            log_action(user["id"], "UPDATE_EXPENSE", "expenses", id)
            flash("Expense updated successfully!", "success")
            logger.info(f"Expense {id} updated by user {user['id']}")

            return redirect(url_for("expenses.list_expenses"))

        return render_template("expenses/edit.html", expense=expense, user=user)

    except Exception as e:
        logger.error(f"Error editing expense: {e}")
        flash("An error occurred while updating expense.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("expenses.list_expenses"))


@expense_bp.route("/<int:id>/delete", methods=["POST"])
@login_required
@role_required("Admin")
def delete_expense(id):
    """Soft delete expense."""
    user = get_current_user()
    conn = get_db()

    try:
        conn.execute(
            "UPDATE expenses SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (id,),
        )
        conn.commit()

        log_action(user["id"], "DELETE_EXPENSE", "expenses", id)
        flash("Expense deleted successfully!", "success")
        logger.info(f"Expense {id} deleted by user {user['id']}")

    except Exception as e:
        logger.error(f"Error deleting expense: {e}")
        flash("An error occurred while deleting expense.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("expenses.list_expenses"))


@expense_bp.route("/report/category")
@login_required
@role_required("Admin", "Employee")
def expense_by_category():
    """Get expenses grouped by category for report."""
    conn = get_db()

    try:
        expenses = conn.execute(
            """
            SELECT category, COUNT(*) as count, SUM(amount) as total
            FROM expenses
            WHERE is_active = 1
            GROUP BY category
        """
        ).fetchall()

        return jsonify(
            {
                "categories": [e["category"] for e in expenses],
                "counts": [e["count"] for e in expenses],
                "totals": [float(e["total"]) for e in expenses],
            }
        )

    except Exception as e:
        logger.error(f"Error generating category report: {e}")
        return jsonify({"error": "Failed to generate report"}), 500
    finally:
        close_db(conn)


@expense_bp.route("/report/monthly")
@login_required
@role_required("Admin", "Employee")
def expense_by_month():
    """Get expenses grouped by month for report."""
    conn = get_db()

    try:
        expenses = conn.execute(
            """
            SELECT strftime('%Y-%m', expense_date) as month, SUM(amount) as total
            FROM expenses
            WHERE is_active = 1
            GROUP BY month
            ORDER BY month DESC
            LIMIT 12
        """
        ).fetchall()

        return jsonify(
            {
                "months": [e["month"] for e in expenses],
                "totals": [float(e["total"]) for e in expenses],
            }
        )

    except Exception as e:
        logger.error(f"Error generating monthly report: {e}")
        return jsonify({"error": "Failed to generate report"}), 500
    finally:
        close_db(conn)
