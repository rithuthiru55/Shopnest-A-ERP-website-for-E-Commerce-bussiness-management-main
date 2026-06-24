"""
Authentication routes for login, signup, and logout.
"""

from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db, close_db
from logging_config import get_logger
from auth import log_action, login_required
import sqlite3

logger = get_logger(__name__)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    """Redirect to dashboard if logged in, otherwise to login."""
    if "user_id" in session:
        return redirect(url_for("dashboard.dashboard"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Handle user login."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Username and password are required.", "danger")
            return render_template("login.html")

        conn = get_db()
        try:
            user = conn.execute(
                "SELECT * FROM users WHERE username = ? AND is_active = 1",
                (username,),
            ).fetchone()

            if user and check_password_hash(user["password"], password):
                # Update session
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user["role"]
                session["full_name"] = user["full_name"]
                session.permanent = True

                log_action(user["id"], "LOGIN")
                logger.info(f"User {username} logged in successfully")
                flash(f"Welcome back, {user['full_name']}!", "success")
                return redirect(url_for("dashboard.dashboard"))
            else:
                logger.warning(f"Failed login attempt for username: {username}")
                flash("Invalid username or password.", "danger")
        except Exception as e:
            logger.error(f"Login error: {e}")
            flash("An error occurred during login.", "danger")
        finally:
            close_db(conn)

    return render_template("login.html")


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    """Handle user registration with full profile details."""
    if request.method == "POST":
        # Account fields
        username         = request.form.get("username", "").strip()
        password         = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")
        # Personal fields
        full_name   = request.form.get("full_name", "").strip()
        email       = request.form.get("email", "").strip()
        phone       = request.form.get("phone", "").strip()
        dob         = request.form.get("dob", "").strip() or None
        gender      = request.form.get("gender", "").strip() or None
        # Address fields (stored as JSON in a separate shipping_address row)
        address_line = request.form.get("address_line", "").strip()
        city         = request.form.get("city", "").strip()
        state        = request.form.get("state", "").strip()
        pincode      = request.form.get("pincode", "").strip()

        # Validation
        errors = []
        if not username or len(username) < 3:
            errors.append("Username must be at least 3 characters long")
        if not password or len(password) < 6:
            errors.append("Password must be at least 6 characters long")
        if password != password_confirm:
            errors.append("Passwords do not match")
        if not full_name:
            errors.append("Full name is required")
        if not email or "@" not in email:
            errors.append("Valid email is required")

        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("signup.html")

        conn = get_db()
        try:
            hashed_password = generate_password_hash(password)
            cursor = conn.execute(
                "INSERT INTO users (username, password, role, full_name, email) VALUES (?,?,?,?,?)",
                (username, hashed_password, "User", full_name, email),
            )
            new_user_id = cursor.lastrowid

            # Save shipping address if provided
            if address_line and city and state:
                conn.execute(
                    """INSERT INTO shipping_addresses
                       (user_id, label, full_name, phone, address_line1, city, state, zip_code, country, is_default)
                       VALUES (?,?,?,?,?,?,?,?,?,1)""",
                    (new_user_id, "Home", full_name, phone or "",
                     address_line, city, state, pincode, "India"),
                )

            conn.commit()
            flash("Account created successfully! Welcome to ShopNest.", "success")
            logger.info(f"New user registered: {username}")
            return redirect(url_for("auth.login"))

        except sqlite3.IntegrityError as e:
            logger.warning(f"Signup error - duplicate entry: {e}")
            if "username" in str(e):
                flash("Username already taken. Please choose another.", "danger")
            elif "email" in str(e):
                flash("An account with that email already exists.", "danger")
            else:
                flash("An error occurred during registration.", "danger")
        except Exception as e:
            logger.error(f"Signup error: {e}")
            flash("An error occurred during registration.", "danger")
        finally:
            close_db(conn)

    return render_template("signup.html")


@auth_bp.route("/logout")
def logout():
    """Handle user logout."""
    user_id = session.get("user_id")
    username = session.get("username")

    if user_id:
        log_action(user_id, "LOGOUT")

    session.clear()
    flash("You have been logged out successfully.", "info")
    logger.info(f"User {username} logged out")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profile")
def profile():
    """User profile page."""
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    conn = get_db()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        return render_template("profile.html", user=user)
    finally:
        close_db(conn)


@auth_bp.route("/profile/update", methods=["POST"])
def update_profile():
    """Update user profile."""
    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("auth.login"))

    user_id = session["user_id"]
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()

    if not full_name or not email:
        flash("Full name and email are required.", "danger")
        return redirect(url_for("auth.profile"))

    conn = get_db()
    try:
        conn.execute(
            """
            UPDATE users 
            SET full_name = ?, email = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (full_name, email, user_id),
        )
        conn.commit()

        # Update session
        session["full_name"] = full_name

        log_action(user_id, "UPDATE_PROFILE")
        flash("Profile updated successfully.", "success")
        logger.info(f"User {user_id} updated profile")

    except sqlite3.IntegrityError:
        flash("Email already in use.", "danger")
    except Exception as e:
        logger.error(f"Profile update error: {e}")
        flash("An error occurred while updating profile.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("auth.profile"))


@auth_bp.route("/change-password", methods=["POST"])
@login_required
def change_password():
    """Change user password."""
    from werkzeug.security import generate_password_hash, check_password_hash
    user_id = session.get("user_id")
    current_pw = request.form.get("current_password", "")
    new_pw = request.form.get("new_password", "")
    confirm_pw = request.form.get("confirm_password", "")

    if not all([current_pw, new_pw, confirm_pw]):
        flash("All password fields are required.", "danger")
        return redirect(url_for("auth.profile"))

    if new_pw != confirm_pw:
        flash("New passwords do not match.", "danger")
        return redirect(url_for("auth.profile"))

    if len(new_pw) < 6:
        flash("Password must be at least 6 characters.", "danger")
        return redirect(url_for("auth.profile"))

    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not user or not check_password_hash(user["password"], current_pw):
            flash("Current password is incorrect.", "danger")
            return redirect(url_for("auth.profile"))

        conn.execute(
            "UPDATE users SET password=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (generate_password_hash(new_pw), user_id),
        )
        conn.commit()
        flash("Password changed successfully!", "success")
        logger.info(f"User {user_id} changed password")
    except Exception as e:
        logger.error(f"Password change error: {e}")
        flash("Error changing password.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("auth.profile"))
