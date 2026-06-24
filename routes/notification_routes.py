"""
Notification system for in-app alerts and messages.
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
from datetime import datetime
import sqlite3

logger = get_logger(__name__)

notification_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notification_bp.route("/")
@login_required
def view_notifications():
    """View all notifications for current user."""
    user = get_current_user()
    conn = get_db()

    try:
        # Get unread count
        unread_count = conn.execute(
            "SELECT COUNT(*) as count FROM notifications WHERE user_id = ? AND is_read = 0",
            (user["id"],),
        ).fetchone()

        # Get notifications
        notifications = conn.execute(
            """
            SELECT * FROM notifications 
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 50
        """,
            (user["id"],),
        ).fetchall()

        return render_template(
            "notifications.html",
            notifications=notifications,
            unread_count=unread_count["count"],
            user=user,
        )

    except Exception as e:
        logger.error(f"Error loading notifications: {e}")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@notification_bp.route("/unread-count")
@login_required
def get_unread_count():
    """Get unread notification count (for AJAX)."""
    user = get_current_user()
    conn = get_db()

    try:
        count = conn.execute(
            "SELECT COUNT(*) as count FROM notifications WHERE user_id = ? AND is_read = 0",
            (user["id"],),
        ).fetchone()

        return jsonify({"unread_count": count["count"]})

    except Exception as e:
        logger.error(f"Error getting unread count: {e}")
        return jsonify({"error": "Failed to get count"}), 500
    finally:
        close_db(conn)


@notification_bp.route("/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_as_read(notification_id):
    """Mark notification as read."""
    user = get_current_user()
    conn = get_db()

    try:
        notification = conn.execute(
            "SELECT * FROM notifications WHERE id = ? AND user_id = ?",
            (notification_id, user["id"]),
        ).fetchone()

        if not notification:
            return jsonify({"success": False, "message": "Notification not found"}), 404

        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,)
        )
        conn.commit()

        log_action(user["id"], "READ_NOTIFICATION", "notifications", notification_id)

        return jsonify({"success": True, "message": "Marked as read"})

    except Exception as e:
        logger.error(f"Error marking notification as read: {e}")
        return jsonify({"success": False, "message": "Error marking as read"}), 500
    finally:
        close_db(conn)


@notification_bp.route("/mark-all-read", methods=["POST"])
@login_required
def mark_all_read():
    """Mark all notifications as read."""
    user = get_current_user()
    conn = get_db()

    try:
        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0",
            (user["id"],),
        )
        conn.commit()

        log_action(user["id"], "READ_ALL_NOTIFICATIONS")

        return jsonify({"success": True, "message": "All marked as read"})

    except Exception as e:
        logger.error(f"Error marking all as read: {e}")
        return jsonify({"success": False, "message": "Error"}), 500
    finally:
        close_db(conn)


@notification_bp.route("/<int:notification_id>/delete", methods=["POST"])
@login_required
def delete_notification(notification_id):
    """Delete notification."""
    user = get_current_user()
    conn = get_db()

    try:
        conn.execute(
            "DELETE FROM notifications WHERE id = ? AND user_id = ?",
            (notification_id, user["id"]),
        )
        conn.commit()

        log_action(
            user["id"], "DELETE_NOTIFICATION", "notifications", notification_id
        )

        return jsonify({"success": True, "message": "Notification deleted"})

    except Exception as e:
        logger.error(f"Error deleting notification: {e}")
        return jsonify({"success": False, "message": "Error deleting"}), 500
    finally:
        close_db(conn)


@notification_bp.route("/preferences")
@login_required
def notification_preferences():
    """View notification preferences."""
    user = get_current_user()
    conn = get_db()

    try:
        prefs = conn.execute(
            "SELECT * FROM notification_preferences WHERE user_id = ?",
            (user["id"],),
        ).fetchone()

        if not prefs:
            # Create default preferences
            conn.execute(
                """
                INSERT INTO notification_preferences 
                (user_id, email_orders, email_inventory, email_system, 
                 in_app_orders, in_app_inventory, in_app_system)
                VALUES (?, 1, 1, 1, 1, 1, 1)
            """,
                (user["id"],),
            )
            conn.commit()
            prefs = conn.execute(
                "SELECT * FROM notification_preferences WHERE user_id = ?",
                (user["id"],),
            ).fetchone()

        return render_template(
            "notification_preferences.html", preferences=prefs, user=user
        )

    except Exception as e:
        logger.error(f"Error loading preferences: {e}")
        flash("Failed to load preferences.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@notification_bp.route("/preferences/update", methods=["POST"])
@login_required
def update_preferences():
    """Update notification preferences."""
    user = get_current_user()
    conn = get_db()

    try:
        email_orders = request.form.get("email_orders") == "on"
        email_inventory = request.form.get("email_inventory") == "on"
        email_system = request.form.get("email_system") == "on"
        in_app_orders = request.form.get("in_app_orders") == "on"
        in_app_inventory = request.form.get("in_app_inventory") == "on"
        in_app_system = request.form.get("in_app_system") == "on"

        # Check if preferences exist
        existing = conn.execute(
            "SELECT * FROM notification_preferences WHERE user_id = ?",
            (user["id"],),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE notification_preferences
                SET email_orders = ?, email_inventory = ?, email_system = ?,
                    in_app_orders = ?, in_app_inventory = ?, in_app_system = ?
                WHERE user_id = ?
            """,
                (
                    email_orders,
                    email_inventory,
                    email_system,
                    in_app_orders,
                    in_app_inventory,
                    in_app_system,
                    user["id"],
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO notification_preferences
                (user_id, email_orders, email_inventory, email_system,
                 in_app_orders, in_app_inventory, in_app_system)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    user["id"],
                    email_orders,
                    email_inventory,
                    email_system,
                    in_app_orders,
                    in_app_inventory,
                    in_app_system,
                ),
            )

        conn.commit()

        log_action(user["id"], "UPDATE_NOTIFICATION_PREFERENCES")
        flash("Preferences updated successfully!", "success")

    except Exception as e:
        logger.error(f"Error updating preferences: {e}")
        flash("An error occurred while updating preferences.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("notifications.notification_preferences"))
