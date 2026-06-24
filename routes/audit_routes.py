"""
Audit Log Routes — Feature 6.
Track every create/update/delete action with user, timestamp, old/new values.
"""
from flask import Blueprint, render_template, request, jsonify
from auth import login_required, role_required, get_current_user
from database import get_db, close_db
from logging_config import get_logger
import json

logger = get_logger(__name__)
audit_bp = Blueprint("audit", __name__, url_prefix="/audit")

ACTION_ICONS = {
    "LOGIN":            ("fas fa-sign-in-alt", "#3B82F6"),
    "LOGOUT":           ("fas fa-sign-out-alt", "#6B7280"),
    "ADD_PRODUCT":      ("fas fa-plus-circle", "#10B981"),
    "EDIT_PRODUCT":     ("fas fa-pen", "#F59E0B"),
    "DELETE_PRODUCT":   ("fas fa-trash", "#EF4444"),
    "CREATE_ORDER":     ("fas fa-bag-shopping", "#8B5CF6"),
    "CANCEL_ORDER":     ("fas fa-xmark-circle", "#EF4444"),
    "PAYMENT_SUCCESS":  ("fas fa-credit-card", "#10B981"),
    "REFUND":           ("fas fa-rotate-left", "#F59E0B"),
    "GENERATE_INVOICE": ("fas fa-file-invoice", "#3B82F6"),
    "CREATE_PO":        ("fas fa-file-text", "#8B5CF6"),
    "APPROVE_PO":       ("fas fa-check-circle", "#10B981"),
    "CREATE_GRN":       ("fas fa-boxes-stacked", "#F59E0B"),
    "ADD_SUPPLIER":     ("fas fa-truck", "#3B82F6"),
    "EDIT_SUPPLIER":    ("fas fa-pen", "#F59E0B"),
    "UPDATE_PROFILE":   ("fas fa-user-pen", "#6B7280"),
    "UPDATE_GST_SETTINGS": ("fas fa-percent", "#F59E0B"),
}


@audit_bp.route("/")
@login_required
@role_required("Admin", "Manager")
def audit_log():
    """View full audit log."""
    user = get_current_user()
    conn = get_db()
    try:
        # Filters
        action_filter = request.args.get("action", "")
        user_filter = request.args.get("user_id", "")
        entity_filter = request.args.get("entity", "")
        limit = int(request.args.get("limit", 200))

        query = """
            SELECT a.*, u.full_name, u.username, u.role
            FROM audit_logs a
            LEFT JOIN users u ON a.user_id=u.id
            WHERE 1=1
        """
        params = []
        if action_filter:
            query += " AND a.action LIKE ?"
            params.append(f"%{action_filter}%")
        if user_filter:
            query += " AND a.user_id=?"
            params.append(user_filter)
        if entity_filter:
            query += " AND a.entity_type=?"
            params.append(entity_filter)
        query += " ORDER BY a.created_at DESC LIMIT ?"
        params.append(limit)

        logs = conn.execute(query, params).fetchall()

        # Stats
        stats = conn.execute("""
            SELECT
              COUNT(*) as total,
              COUNT(DISTINCT user_id) as unique_users,
              SUM(CASE WHEN action LIKE '%DELETE%' THEN 1 ELSE 0 END) as deletes,
              SUM(CASE WHEN action LIKE '%CREATE%' OR action LIKE '%ADD%' THEN 1 ELSE 0 END) as creates,
              SUM(CASE WHEN action LIKE '%EDIT%' OR action LIKE '%UPDATE%' THEN 1 ELSE 0 END) as edits
            FROM audit_logs
        """).fetchone()

        # All users for filter dropdown
        users = conn.execute("SELECT id, full_name, username FROM users WHERE is_active=1 ORDER BY full_name").fetchall()
        # Unique action types
        actions = conn.execute("SELECT DISTINCT action FROM audit_logs ORDER BY action").fetchall()

        return render_template("audit/log.html",
                               logs=logs, stats=stats, users=users, actions=actions,
                               action_icons=ACTION_ICONS, user=user,
                               action_filter=action_filter, user_filter=user_filter,
                               entity_filter=entity_filter)
    finally:
        close_db(conn)


@audit_bp.route("/<int:log_id>")
@login_required
@role_required("Admin", "Manager")
def view_log_entry(log_id):
    """View single audit log entry with old/new values."""
    user = get_current_user()
    conn = get_db()
    try:
        entry = conn.execute(
            """SELECT a.*, u.full_name, u.username, u.role
               FROM audit_logs a LEFT JOIN users u ON a.user_id=u.id
               WHERE a.id=?""", (log_id,)
        ).fetchone()
        if not entry:
            return jsonify({"error": "Not found"}), 404

        old_vals = None
        new_vals = None
        try:
            if entry["old_values"]:
                old_vals = json.loads(entry["old_values"])
            if entry["new_values"]:
                new_vals = json.loads(entry["new_values"])
        except (json.JSONDecodeError, TypeError):
            pass  # Malformed JSON in audit log — return raw None rather than crashing

        return jsonify({
            "id": entry["id"],
            "action": entry["action"],
            "entity_type": entry["entity_type"],
            "entity_id": entry["entity_id"],
            "user": entry["full_name"],
            "role": entry["role"],
            "ip": entry["ip_address"],
            "timestamp": entry["created_at"],
            "old_values": old_vals,
            "new_values": new_vals,
        })
    finally:
        close_db(conn)
