"""
Granular permission matrix management routes.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger

logger = get_logger(__name__)
permissions_bp = Blueprint("permissions", __name__, url_prefix="/permissions")

ROLES = ["Admin", "Manager", "Employee", "User"]
MODULES = {
    "inventory": ["view", "create", "edit", "delete"],
    "orders":    ["view", "create", "edit", "delete"],
    "employees": ["view", "create", "edit", "delete"],
    "reports":   ["view", "export"],
    "users":     ["view", "create", "edit", "delete"],
    "warehouse": ["view", "manage"],
    "finance":   ["view", "approve"],
    "audit":     ["view"],
    "settings":  ["manage"],
}


@permissions_bp.route("/")
@login_required
@role_required("Admin")
def permission_matrix():
    user = get_current_user()
    conn = get_db()
    try:
        perms = conn.execute(
            "SELECT DISTINCT module, action FROM role_permissions ORDER BY module, action"
        ).fetchall()
        all_perms = conn.execute("SELECT * FROM role_permissions").fetchall()
        perm_map = {}
        for p in all_perms:
            key = f"{p['module']}::{p['action']}::{p['role']}"
            perm_map[key] = bool(p['is_granted'])
        # legacy dict for any old code
        perm_dict = {}
        for p in all_perms:
            perm_dict[f"{p['role']}_{p['module']}_{p['action']}"] = p['is_granted']

        module_icons = {
            'inventory':'fas fa-boxes-stacked', 'orders':'fas fa-bag-shopping',
            'employees':'fas fa-id-card', 'reports':'fas fa-chart-bar',
            'users':'fas fa-users-gear', 'warehouse':'fas fa-warehouse',
            'finance':'fas fa-wallet', 'audit':'fas fa-list-check',
            'settings':'fas fa-gear',
        }
        return render_template("permissions/matrix.html", user=user,
                               roles=ROLES, permissions=perms,
                               perm_map=perm_map, perm_dict=perm_dict,
                               module_icons=module_icons)
    finally:
        close_db(conn)


@permissions_bp.route("/update", methods=["POST"])
@login_required
@role_required("Admin")
def update_permissions():
    user = get_current_user()
    conn = get_db()
    try:
        # Handle JSON (from new toggle UI) or legacy form submit
        if request.is_json:
            data = request.get_json()
            perm_list = data.get("permissions", [])
            for p in perm_list:
                role   = p.get("role")
                module = p.get("module")
                action = p.get("action")
                granted = 1 if p.get("granted") else 0
                conn.execute("""
                    INSERT INTO role_permissions (role, module, action, is_granted, updated_by)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(role, module, action) DO UPDATE SET
                        is_granted = ?, updated_by = ?, updated_at = CURRENT_TIMESTAMP
                """, (role, module, action, granted, user["id"], granted, user["id"]))
            conn.commit()
            log_action(user["id"], "UPDATE_PERMISSIONS", "role_permissions", None)
            return jsonify({"success": True})
        else:
            # Legacy form
            conn.execute("UPDATE role_permissions SET is_granted = 0, updated_by = ?", (user["id"],))
            for key in request.form:
                if key.startswith("perm_"):
                    parts = key[5:].split("_", 2)
                    if len(parts) == 3:
                        role, module, action = parts
                        conn.execute("""
                            INSERT INTO role_permissions (role, module, action, is_granted, updated_by)
                            VALUES (?, ?, ?, 1, ?)
                            ON CONFLICT(role, module, action) DO UPDATE SET
                                is_granted = 1, updated_by = ?, updated_at = CURRENT_TIMESTAMP
                        """, (role, module, action, user["id"], user["id"]))
            conn.commit()
            log_action(user["id"], "UPDATE_PERMISSIONS", "role_permissions", None)
            flash("Permission matrix updated successfully!", "success")
            return redirect(url_for("permissions.permission_matrix"))
    except Exception as e:
        conn.rollback()
        logger.error(f"Error updating permissions: {e}")
        if request.is_json:
            return jsonify({"success": False, "error": str(e)}), 500
        flash("Failed to update permissions.", "danger")
        return redirect(url_for("permissions.permission_matrix"))
    finally:
        close_db(conn)


@permissions_bp.route("/api/check", methods=["POST"])
@login_required
def check_permission():
    data = request.get_json()
    conn = get_db()
    try:
        result = conn.execute(
            "SELECT is_granted FROM role_permissions WHERE role=? AND module=? AND action=?",
            (data.get("role"), data.get("module"), data.get("action"))
        ).fetchone()
        return jsonify({"granted": bool(result and result["is_granted"])})
    finally:
        close_db(conn)
