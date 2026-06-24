"""
Employee management routes for CRUD operations on employees.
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

logger = get_logger(__name__)

employee_bp = Blueprint("employees", __name__, url_prefix="/employees")


@employee_bp.route("/")
@login_required
@role_required("Admin", "Employee")
def list_employees():
    """List all employees."""
    user = get_current_user()
    conn = get_db()

    try:
        employees = conn.execute(
            """
            SELECT * FROM employees 
            WHERE is_active = 1
            ORDER BY name ASC
        """
        ).fetchall()

        return render_template(
            "employees.html", employees=employees, user=user
        )
    except Exception as e:
        logger.error(f"Error listing employees: {e}")
        flash("Failed to load employees.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@employee_bp.route("/add", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def add_employee():
    """Add new employee."""
    user = get_current_user()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        department = request.form.get("department", "").strip()
        position = request.form.get("position", "").strip()
        salary = request.form.get("salary")
        join_date = request.form.get("join_date")

        # Validation
        errors = []
        if not name:
            errors.append("Name is required")
        if not department:
            errors.append("Department is required")
        if not position:
            errors.append("Position is required")

        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("add_employee.html", user=user)

        conn = get_db()
        try:
            conn.execute(
                """
                INSERT INTO employees (name, email, phone, department, position, salary, join_date)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                (name, email, phone, department, position, salary, join_date),
            )
            conn.commit()

            log_action(user["id"], "CREATE_EMPLOYEE", "employee", None)
            flash("Employee added successfully!", "success")
            logger.info(f"New employee added: {name} by user {user['id']}")

            return redirect(url_for("employees.list_employees"))
        except sqlite3.IntegrityError:
            flash("Email already exists.", "danger")
        except Exception as e:
            logger.error(f"Error adding employee: {e}")
            flash("An error occurred while adding employee.", "danger")
        finally:
            close_db(conn)

    return render_template("add_employee.html", user=user)


@employee_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def edit_employee(id):
    """Edit employee."""
    user = get_current_user()
    conn = get_db()

    try:
        employee = conn.execute(
            "SELECT * FROM employees WHERE id = ? AND is_active = 1", (id,)
        ).fetchone()

        if not employee:
            flash("Employee not found.", "danger")
            return redirect(url_for("employees.list_employees"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            department = request.form.get("department", "").strip()
            position = request.form.get("position", "").strip()
            salary = request.form.get("salary")
            join_date = request.form.get("join_date")

            conn.execute(
                """
                UPDATE employees
                SET name = ?, email = ?, phone = ?, department = ?, 
                    position = ?, salary = ?, join_date = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """,
                (name, email, phone, department, position, salary, join_date, id),
            )
            conn.commit()

            log_action(user["id"], "UPDATE_EMPLOYEE", "employee", id)
            flash("Employee updated successfully!", "success")
            logger.info(f"Employee {id} updated by user {user['id']}")

            return redirect(url_for("employees.list_employees"))

        return render_template("edit_employee.html", employee=employee, user=user)

    except sqlite3.IntegrityError:
        flash("Email already exists.", "danger")
    except Exception as e:
        logger.error(f"Error editing employee: {e}")
        flash("An error occurred while updating employee.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("employees.list_employees"))


@employee_bp.route("/<int:id>/delete", methods=["POST"])
@login_required
@role_required("Admin", "Employee")
def delete_employee(id):
    """Soft delete employee."""
    user = get_current_user()
    conn = get_db()

    try:
        # Soft delete
        conn.execute(
            """
            UPDATE employees 
            SET is_active = 0, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (id,),
        )
        conn.commit()

        log_action(user["id"], "DELETE_EMPLOYEE", "employee", id)
        flash("Employee deleted successfully!", "success")
        logger.info(f"Employee {id} deleted by user {user['id']}")

    except Exception as e:
        logger.error(f"Error deleting employee: {e}")
        flash("An error occurred while deleting employee.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("employees.list_employees"))
