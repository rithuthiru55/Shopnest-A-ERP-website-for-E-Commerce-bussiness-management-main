"""
Authentication utilities and decorators for the ERP application.
Roles: Admin > Manager > Employee > User (Customer)
"""

from functools import wraps
from flask import session, redirect, url_for, flash, request
from logging_config import get_logger
from errors import AuthenticationError, AuthorizationError

logger = get_logger(__name__)

# Role hierarchy
ROLE_HIERARCHY = {
    "Admin":    4,
    "Manager":  3,
    "Employee": 2,
    "User":     1,
}

# Permission matrix: action -> minimum role level
PERMISSIONS = {
    # Products
    "delete_product":        "Admin",
    "add_product":           "Employee",
    "edit_product":          "Employee",
    # Orders
    "update_order_status":   "Employee",
    "view_all_orders":       "Employee",
    # Purchase
    "create_po":             "Employee",
    "approve_po":            "Manager",
    "receive_grn":           "Employee",
    "manage_suppliers":      "Manager",
    # Finance
    "view_reports":          "Employee",
    "view_pnl":              "Manager",
    "manage_expenses":       "Employee",
    # Users
    "manage_users":          "Admin",
    "manage_employees":      "Manager",
    # Audit
    "view_audit_log":        "Manager",
}


def has_permission(action):
    """Check if current user has permission for an action."""
    required_role = PERMISSIONS.get(action, "Admin")
    user_role = session.get("role", "User")
    return ROLE_HIERARCHY.get(user_role, 0) >= ROLE_HIERARCHY.get(required_role, 99)


def permission_required(action):
    """Decorator to require a specific permission."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in.", "warning")
                return redirect(url_for("auth.login"))
            if not has_permission(action):
                flash(f"Access denied. Requires {PERMISSIONS.get(action, 'Admin')} role or higher.", "danger")
                logger.warning(f"User {session.get('user_id')} denied permission '{action}'")
                return redirect(url_for("dashboard.dashboard"))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def login_required(f):
    """Decorator to require login."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            logger.warning(f"Unauthorized access attempt to {request.endpoint}")
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated_function


def role_required(*roles):
    """Decorator to require specific roles."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "role" not in session or session["role"] not in roles:
                logger.warning(
                    f"User {session.get('user_id')} attempted unauthorized access to {request.endpoint}"
                )
                flash("You do not have permission to access this page.", "danger")
                return redirect(url_for("dashboard.dashboard"))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def get_current_user():
    """Get current authenticated user information."""
    return {
        "id": session.get("user_id"),
        "username": session.get("username"),
        "role": session.get("role"),
        "full_name": session.get("full_name"),
    }


def is_admin():
    return session.get("role") == "Admin"


def is_manager_or_above():
    return ROLE_HIERARCHY.get(session.get("role", "User"), 0) >= ROLE_HIERARCHY["Manager"]


def is_employee():
    return session.get("role") in ("Admin", "Manager", "Employee")


def log_action(user_id, action, entity_type=None, entity_id=None, ip_address=None,
               old_values=None, new_values=None):
    """Log user action for audit trail with old/new values."""
    from database import get_db, close_db
    import json

    try:
        if ip_address is None:
            ip_address = request.remote_addr

        conn = get_db()
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, entity_type, entity_id, ip_address, old_values, new_values)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
            (user_id, action, entity_type, entity_id, ip_address,
             json.dumps(old_values) if old_values else None,
             json.dumps(new_values) if new_values else None),
        )
        conn.commit()
        close_db(conn)
        logger.info(f"Audit: {action} by user {user_id} on {entity_type}#{entity_id}")
    except Exception as e:
        logger.error(f"Failed to log action: {e}")


def require_ajax(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json and not request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return {"error": "AJAX request required"}, 400
        return f(*args, **kwargs)
    return decorated_function
