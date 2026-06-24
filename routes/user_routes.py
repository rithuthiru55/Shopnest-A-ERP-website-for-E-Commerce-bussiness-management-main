"""
User management routes for admin operations.
"""

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
)
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger
from werkzeug.security import generate_password_hash
import sqlite3

logger = get_logger(__name__)

user_bp = Blueprint("users", __name__, url_prefix="/users")


@user_bp.route("/")
@login_required
@role_required("Admin")
def list_users():
    """List all users."""
    user = get_current_user()
    conn = get_db()

    try:
        users_list = conn.execute(
            """
            SELECT id, username, role, full_name, email, is_active, created_at
            FROM users
            ORDER BY created_at DESC
        """
        ).fetchall()

        return render_template("users.html", users=users_list, user=user)
    except Exception as e:
        logger.error(f"Error listing users: {e}")
        flash("Failed to load users.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@user_bp.route("/add", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def add_user():
    """Add new user."""
    user = get_current_user()

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")
        role = request.form.get("role", "User")
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()

        # Validation
        errors = []
        if not username or len(username) < 3:
            errors.append("Username must be at least 3 characters")
        if not password or len(password) < 6:
            errors.append("Password must be at least 6 characters")
        if password != password_confirm:
            errors.append("Passwords do not match")
        if not full_name:
            errors.append("Full name is required")
        if not email or "@" not in email:
            errors.append("Valid email is required")

        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("add_user.html", user=user)

        conn = get_db()
        try:
            hashed_password = generate_password_hash(password)
            conn.execute(
                """
                INSERT INTO users (username, password, role, full_name, email)
                VALUES (?, ?, ?, ?, ?)
            """,
                (username, hashed_password, role, full_name, email),
            )
            conn.commit()

            log_action(user["id"], "CREATE_USER", "users", None)
            flash("User added successfully!", "success")
            logger.info(f"New user created: {username} by admin {user['id']}")

            return redirect(url_for("users.list_users"))
        except sqlite3.IntegrityError as e:
            if "username" in str(e):
                flash("Username already exists.", "danger")
            elif "email" in str(e):
                flash("Email already exists.", "danger")
            else:
                flash("A duplicate entry was found.", "danger")
        except Exception as e:
            logger.error(f"Error adding user: {e}")
            flash("An error occurred while adding user.", "danger")
        finally:
            close_db(conn)

    return render_template("add_user.html", user=user)


@user_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def edit_user(id):
    """Edit user."""
    user = get_current_user()
    conn = get_db()

    try:
        user_data = conn.execute(
            "SELECT * FROM users WHERE id = ?", (id,)
        ).fetchone()

        if not user_data:
            flash("User not found.", "danger")
            return redirect(url_for("users.list_users"))

        if request.method == "POST":
            role = request.form.get("role", "User")
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip()
            is_active = request.form.get("is_active") == "on"

            conn.execute(
                """
                UPDATE users
                SET role = ?, full_name = ?, email = ?, is_active = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """,
                (role, full_name, email, is_active, id),
            )
            conn.commit()

            log_action(user["id"], "UPDATE_USER", "users", id)
            flash("User updated successfully!", "success")
            logger.info(f"User {id} updated by admin {user['id']}")

            return redirect(url_for("users.list_users"))

        return render_template("edit_user.html", user_data=user_data, user=user)

    except Exception as e:
        logger.error(f"Error editing user: {e}")
        flash("An error occurred while updating user.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("users.list_users"))


@user_bp.route("/<int:id>/delete", methods=["POST"])
@login_required
@role_required("Admin")
def delete_user(id):
    """Delete user account."""
    user = get_current_user()

    # Prevent deleting own account
    if id == user["id"]:
        flash("You cannot delete your own account!", "danger")
        return redirect(url_for("users.list_users"))

    conn = get_db()
    try:
        conn.execute("DELETE FROM users WHERE id = ?", (id,))
        conn.commit()

        log_action(user["id"], "DELETE_USER", "users", id)
        flash("User deleted successfully!", "success")
        logger.info(f"User {id} deleted by admin {user['id']}")

    except Exception as e:
        logger.error(f"Error deleting user: {e}")
        flash("An error occurred while deleting user.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("users.list_users"))
