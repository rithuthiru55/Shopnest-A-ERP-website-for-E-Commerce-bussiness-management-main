"""
REST API documentation and API endpoint routes.
"""
from flask import Blueprint, render_template, jsonify, request
from auth import login_required, get_current_user
from database import get_db, close_db
from logging_config import get_logger

logger = get_logger(__name__)
api_bp = Blueprint("api", __name__, url_prefix="/api")


# ── API Documentation ──────────────────────────────────────────────
@api_bp.route("/docs")
@login_required
def api_docs():
    user = get_current_user()
    endpoints = get_api_spec()
    return render_template("api/docs.html", user=user, endpoints=endpoints, version="v1")


@api_bp.route("/spec.json")
def api_spec():
    """OpenAPI-style JSON spec."""
    spec = {
        "openapi": "3.0.0",
        "info": {
            "title": "ShopNest ERP API",
            "version": "1.0.0",
            "description": "Complete REST API for ShopNest Enterprise Resource Planning system",
            "contact": {"email": "api@shopnest.in"}
        },
        "servers": [{"url": "/api/v1", "description": "Production"}],
        "paths": get_api_spec()
    }
    return jsonify(spec)


def get_api_spec():
    return {
        "Dashboard": [
            {
                "method": "GET", "path": "/api/v1/dashboard/summary",
                "description": "Get dashboard KPI summary",
                "auth": True,
                "roles": ["Admin", "Manager", "Employee"],
                "response": {"total_revenue": 0, "total_orders": 0, "total_products": 0, "total_customers": 0},
                "params": []
            }
        ],
        "Inventory": [
            {
                "method": "GET", "path": "/api/v1/inventory",
                "description": "List all active products",
                "auth": True, "roles": ["Admin", "Manager", "Employee"],
                "params": [
                    {"name": "category", "type": "string", "required": False, "desc": "Filter by category"},
                    {"name": "search", "type": "string", "required": False, "desc": "Search by product name"},
                    {"name": "page", "type": "integer", "required": False, "desc": "Page number (default: 1)"},
                    {"name": "per_page", "type": "integer", "required": False, "desc": "Items per page (default: 20)"},
                ],
                "response": {"products": [], "total": 0, "pages": 0}
            },
            {
                "method": "GET", "path": "/api/v1/inventory/{id}",
                "description": "Get single product by ID",
                "auth": True, "roles": ["Admin", "Manager", "Employee"],
                "params": [{"name": "id", "type": "integer", "required": True, "desc": "Product ID"}],
                "response": {"id": 0, "product_name": "", "category": "", "quantity": 0, "price": 0}
            },
            {
                "method": "POST", "path": "/api/v1/inventory",
                "description": "Create new product",
                "auth": True, "roles": ["Admin", "Employee"],
                "params": [
                    {"name": "product_name", "type": "string", "required": True, "desc": "Product name"},
                    {"name": "category", "type": "string", "required": True, "desc": "Category"},
                    {"name": "quantity", "type": "integer", "required": True, "desc": "Initial stock quantity"},
                    {"name": "price", "type": "number", "required": True, "desc": "Unit price"},
                    {"name": "sku", "type": "string", "required": False, "desc": "Stock Keeping Unit"},
                ],
                "response": {"id": 0, "message": "Product created successfully"}
            },
            {
                "method": "PUT", "path": "/api/v1/inventory/{id}",
                "description": "Update product",
                "auth": True, "roles": ["Admin", "Employee"],
                "params": [{"name": "id", "type": "integer", "required": True, "desc": "Product ID"}],
                "response": {"message": "Product updated"}
            },
            {
                "method": "DELETE", "path": "/api/v1/inventory/{id}",
                "description": "Delete (deactivate) product",
                "auth": True, "roles": ["Admin"],
                "params": [{"name": "id", "type": "integer", "required": True, "desc": "Product ID"}],
                "response": {"message": "Product deleted"}
            }
        ],
        "Orders": [
            {
                "method": "GET", "path": "/api/v1/orders",
                "description": "List orders with filters",
                "auth": True, "roles": ["Admin", "Manager", "Employee"],
                "params": [
                    {"name": "status", "type": "string", "required": False, "desc": "Filter by status"},
                    {"name": "user_id", "type": "integer", "required": False, "desc": "Filter by user"},
                    {"name": "from_date", "type": "date", "required": False, "desc": "Start date (YYYY-MM-DD)"},
                    {"name": "to_date", "type": "date", "required": False, "desc": "End date (YYYY-MM-DD)"},
                ],
                "response": {"orders": [], "total": 0}
            },
            {
                "method": "POST", "path": "/api/v1/orders",
                "description": "Create new order",
                "auth": True, "roles": ["Admin", "Employee", "User"],
                "params": [
                    {"name": "product_id", "type": "integer", "required": True, "desc": "Product ID"},
                    {"name": "quantity", "type": "integer", "required": True, "desc": "Order quantity"},
                    {"name": "notes", "type": "string", "required": False, "desc": "Order notes"},
                ],
                "response": {"order_id": 0, "message": "Order placed"}
            },
            {
                "method": "PATCH", "path": "/api/v1/orders/{id}/status",
                "description": "Update order status",
                "auth": True, "roles": ["Admin", "Employee"],
                "params": [
                    {"name": "id", "type": "integer", "required": True, "desc": "Order ID"},
                    {"name": "status", "type": "string", "required": True, "desc": "New status: Pending|Confirmed|Shipped|Delivered|Completed|Cancelled"},
                ],
                "response": {"message": "Status updated"}
            }
        ],
        "Users": [
            {
                "method": "GET", "path": "/api/v1/users",
                "description": "List all users (Admin only)",
                "auth": True, "roles": ["Admin"],
                "params": [],
                "response": {"users": []}
            },
            {
                "method": "POST", "path": "/api/v1/users",
                "description": "Create new user",
                "auth": True, "roles": ["Admin"],
                "params": [
                    {"name": "username", "type": "string", "required": True, "desc": "Unique username"},
                    {"name": "password", "type": "string", "required": True, "desc": "Password (min 6 chars)"},
                    {"name": "role", "type": "string", "required": True, "desc": "Role: Admin|Manager|Employee|User"},
                    {"name": "email", "type": "string", "required": True, "desc": "Email address"},
                    {"name": "full_name", "type": "string", "required": True, "desc": "Full name"},
                ],
                "response": {"id": 0, "message": "User created"}
            }
        ],
        "Warehouse": [
            {
                "method": "GET", "path": "/api/v1/warehouses",
                "description": "List all warehouses with stock summary",
                "auth": True, "roles": ["Admin", "Manager", "Employee"],
                "params": [],
                "response": {"warehouses": []}
            },
            {
                "method": "GET", "path": "/api/v1/warehouses/{id}/stock",
                "description": "Get stock levels for a specific warehouse",
                "auth": True, "roles": ["Admin", "Manager", "Employee"],
                "params": [{"name": "id", "type": "integer", "required": True, "desc": "Warehouse ID"}],
                "response": {"warehouse": {}, "stock": []}
            },
            {
                "method": "POST", "path": "/api/v1/warehouses/transfer",
                "description": "Transfer stock between warehouses",
                "auth": True, "roles": ["Admin", "Manager"],
                "params": [
                    {"name": "from_warehouse_id", "type": "integer", "required": True, "desc": "Source warehouse"},
                    {"name": "to_warehouse_id", "type": "integer", "required": True, "desc": "Destination warehouse"},
                    {"name": "product_id", "type": "integer", "required": True, "desc": "Product to transfer"},
                    {"name": "quantity", "type": "integer", "required": True, "desc": "Quantity to transfer"},
                ],
                "response": {"message": "Transfer completed"}
            }
        ],
        "Reports & Analytics": [
            {
                "method": "GET", "path": "/api/v1/analytics",
                "description": "Get full analytics data for charts",
                "auth": True, "roles": ["Admin", "Manager", "Employee"],
                "params": [
                    {"name": "period", "type": "string", "required": False, "desc": "Period: 7d|30d|90d|1y (default: 30d)"},
                ],
                "response": {"monthly_revenue": {}, "categories": {}, "status_distribution": {}, "daily_trend": {}}
            },
            {
                "method": "GET", "path": "/reports/export/{type}",
                "description": "Export report as CSV, Excel or PDF",
                "auth": True, "roles": ["Admin", "Manager", "Employee"],
                "params": [
                    {"name": "type", "type": "string", "required": True, "desc": "Report type: inventory|orders|employees|customers|expenses"},
                    {"name": "format", "type": "string", "required": False, "desc": "Format: csv|excel|pdf (default: csv)"},
                ],
                "response": "Binary file download"
            }
        ],
        "Authentication": [
            {
                "method": "POST", "path": "/auth/login",
                "description": "Authenticate and create session",
                "auth": False, "roles": [],
                "params": [
                    {"name": "username", "type": "string", "required": True, "desc": "Username"},
                    {"name": "password", "type": "string", "required": True, "desc": "Password"},
                ],
                "response": {"message": "Login successful", "role": "Admin"}
            },
            {
                "method": "POST", "path": "/auth/logout",
                "description": "Terminate session",
                "auth": True, "roles": ["Admin", "Manager", "Employee", "User"],
                "params": [],
                "response": {"message": "Logged out"}
            }
        ]
    }


# ── Live API v1 Endpoints ─────────────────────────────────────────
@api_bp.route("/v1/dashboard/summary")
@login_required
def api_dashboard_summary():
    conn = get_db()
    try:
        rev = conn.execute("SELECT COALESCE(SUM(total_amount),0) as t FROM orders WHERE status='Completed'").fetchone()
        orders = conn.execute("SELECT COUNT(*) as c FROM orders").fetchone()
        products = conn.execute("SELECT COUNT(*) as c FROM inventory WHERE is_active=1").fetchone()
        customers = conn.execute("SELECT COUNT(*) as c FROM users WHERE role='User'").fetchone()
        return jsonify({
            "total_revenue": float(rev["t"]),
            "total_orders": orders["c"],
            "total_products": products["c"],
            "total_customers": customers["c"],
        })
    finally:
        close_db(conn)


@api_bp.route("/v1/inventory")
@login_required
def api_inventory():
    conn = get_db()
    try:
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 20, type=int)
        category = request.args.get("category")
        search = request.args.get("search")
        query = "SELECT * FROM inventory WHERE is_active=1"
        params = []
        if category:
            query += " AND category=?"
            params.append(category)
        if search:
            query += " AND product_name LIKE ?"
            params.append(f"%{search}%")
        offset = (page - 1) * per_page
        query += f" ORDER BY product_name LIMIT {per_page} OFFSET {offset}"
        products = conn.execute(query, params).fetchall()
        return jsonify({"products": [dict(p) for p in products], "page": page, "per_page": per_page})
    finally:
        close_db(conn)


@api_bp.route("/v1/inventory/<int:pid>")
@login_required
def api_inventory_item(pid):
    conn = get_db()
    try:
        p = conn.execute("SELECT * FROM inventory WHERE id=?", (pid,)).fetchone()
        if not p:
            return jsonify({"error": "Not found"}), 404
        return jsonify(dict(p))
    finally:
        close_db(conn)


@api_bp.route("/v1/orders")
@login_required
def api_orders():
    conn = get_db()
    try:
        status = request.args.get("status")
        query = """SELECT o.*, i.product_name, u.full_name
                   FROM orders o JOIN inventory i ON i.id=o.product_id JOIN users u ON u.id=o.user_id
                   WHERE 1=1"""
        params = []
        if status:
            query += " AND o.status=?"
            params.append(status)
        query += " ORDER BY o.order_date DESC LIMIT 100"
        orders = conn.execute(query, params).fetchall()
        return jsonify({"orders": [dict(o) for o in orders]})
    finally:
        close_db(conn)


@api_bp.route("/v1/warehouses")
@login_required
def api_warehouses():
    conn = get_db()
    try:
        wh = conn.execute("""
            SELECT w.*, COUNT(ws.product_id) as products, COALESCE(SUM(ws.quantity),0) as total_units
            FROM warehouses w LEFT JOIN warehouse_stock ws ON ws.warehouse_id=w.id
            WHERE w.is_active=1 GROUP BY w.id
        """).fetchall()
        return jsonify({"warehouses": [dict(w) for w in wh]})
    finally:
        close_db(conn)


@api_bp.route("/v1/analytics")
@login_required
def api_analytics():
    """Redirect to reports analytics endpoint."""
    from routes.report_routes import analytics_api
    return analytics_api()
