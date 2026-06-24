"""
Dashboard routes for the main dashboard view.
"""

from flask import Blueprint, render_template, redirect, url_for
from auth import login_required, get_current_user
from flask import session
from database import get_db, close_db
from logging_config import get_logger

logger = get_logger(__name__)

dashboard_bp = Blueprint("dashboard", __name__)




def user_dashboard(user):
    """Render the user-specific dashboard."""
    conn = get_db()
    try:
        uid = user["id"]

        # Order counts by status
        order_stats = conn.execute(
            """SELECT status, COUNT(*) as count, SUM(total_amount) as total
               FROM orders WHERE user_id=? GROUP BY status""", (uid,)
        ).fetchall()
        orders_map = {r["status"]: {"count": r["count"], "total": r["total"] or 0} for r in order_stats}

        total_orders   = sum(r["count"] for r in order_stats)
        total_spent    = sum(r["total"] for r in order_stats if r["status"] == "Completed")
        pending_orders = orders_map.get("Pending", {}).get("count", 0)
        active_orders  = sum(orders_map.get(s, {}).get("count", 0) for s in ["Processing", "Shipped"])

        # Recent orders
        recent_orders = conn.execute(
            """SELECT o.*, i.product_name, i.image_url
               FROM orders o
               JOIN inventory i ON o.product_id=i.id
               WHERE o.user_id=?
               ORDER BY o.order_date DESC LIMIT 5""", (uid,)
        ).fetchall()

        # Wishlist count
        try:
            wishlist_count = conn.execute(
                "SELECT COUNT(*) as count FROM wishlist WHERE user_id=?", (uid,)
            ).fetchone()["count"]
        except Exception:
            wishlist_count = 0

        # Active shipments
        try:
            active_shipments = conn.execute(
                """SELECT s.*, i.product_name, s.status as ship_status
                   FROM shipments s
                   JOIN orders o ON s.order_id=o.id
                   JOIN inventory i ON o.product_id=i.id
                   WHERE o.user_id=? AND s.status NOT IN ('Delivered','Cancelled','Returned')
                   ORDER BY s.created_at DESC LIMIT 3""", (uid,)
            ).fetchall()
        except Exception:
            active_shipments = []

        # Available coupons count
        try:
            from datetime import date
            today = date.today().isoformat()
            coupons_count = conn.execute(
                """SELECT COUNT(*) as count FROM coupons
                   WHERE is_active=1
                   AND (valid_from IS NULL OR valid_from<=?)
                   AND (valid_until IS NULL OR valid_until>=?)
                   AND used_count < max_uses""", (today, today)
            ).fetchone()["count"]
        except Exception:
            coupons_count = 0

        return render_template(
            "user_dashboard.html",
            user=user,
            total_orders=total_orders,
            total_spent=total_spent,
            pending_orders=pending_orders,
            active_orders=active_orders,
            recent_orders=recent_orders,
            wishlist_count=wishlist_count,
            active_shipments=active_shipments,
            coupons_count=coupons_count,
        )
    except Exception as e:
        logger.error(f"User dashboard error: {e}")
        return render_template("user_dashboard.html", user=user,
            total_orders=0, total_spent=0, pending_orders=0, active_orders=0,
            recent_orders=[], wishlist_count=0, active_shipments=[], coupons_count=0)
    finally:
        close_db(conn)

@dashboard_bp.route("/dashboard")
@login_required
def dashboard():
    """Main dashboard view."""
    user = get_current_user()
    
    # Regular users get their own dashboard
    if session.get("role") == "User":
        return user_dashboard(user)
    
    conn = get_db()

    try:
        # Get dashboard statistics
        total_products = conn.execute(
            "SELECT COUNT(*) as count FROM inventory WHERE is_active = 1"
        ).fetchone()

        low_stock_products = conn.execute(
            """
            SELECT id, product_name, quantity, reorder_level 
            FROM inventory 
            WHERE quantity <= reorder_level AND is_active = 1
            LIMIT 5
        """
        ).fetchall()

        total_orders = conn.execute(
            "SELECT COUNT(*) as count FROM orders"
        ).fetchone()

        recent_orders = conn.execute(
            """
            SELECT o.*, i.product_name, u.full_name
            FROM orders o
            JOIN inventory i ON o.product_id = i.id
            JOIN users u ON o.user_id = u.id
            ORDER BY o.order_date DESC
            LIMIT 10
        """
        ).fetchall()

        # Department statistics
        dept_stats = conn.execute(
            """
            SELECT department, COUNT(*) as count, AVG(salary) as avg_salary
            FROM employees
            WHERE is_active = 1
            GROUP BY department
        """
        ).fetchall()

        # Order status summary
        order_summary = conn.execute(
            """
            SELECT status, COUNT(*) as count
            FROM orders
            GROUP BY status
        """
        ).fetchall()

        # Total revenue
        total_revenue = conn.execute(
            """SELECT COALESCE(SUM(amount), 0) as total FROM payments WHERE status='Success'"""
        ).fetchone()

        # Payment stats for dashboard
        payment_stats = conn.execute(
            """SELECT
               COUNT(*) as total_txns,
               SUM(CASE WHEN status='Success' THEN amount ELSE 0 END) as revenue,
               SUM(CASE WHEN status='Failed' THEN 1 ELSE 0 END) as failed,
               SUM(CASE WHEN status='Refunded' THEN 1 ELSE 0 END) as refunded,
               SUM(CASE WHEN payment_method='cod' THEN 1 ELSE 0 END) as cod_count
               FROM payments"""
        ).fetchone()

        # Delivery stats
        try:
            delivery_stats = conn.execute(
                """SELECT
                    (SELECT COUNT(*) FROM delivery_persons WHERE is_active=1) as total_couriers,
                    (SELECT COUNT(*) FROM delivery_persons WHERE is_available=1 AND is_active=1) as available_couriers,
                    (SELECT COUNT(*) FROM shipments WHERE status NOT IN ('Delivered','Cancelled','Returned')) as active_shipments,
                    (SELECT COUNT(*) FROM shipments WHERE status='Delivered') as delivered_today
                """
            ).fetchone()
            pending_returns = conn.execute(
                "SELECT COUNT(*) as count FROM returns WHERE status='Requested'"
            ).fetchone()
        except Exception:
            delivery_stats = None
            pending_returns = {"count": 0}

        # Monthly sales for Chart.js (last 12 months)
        monthly_sales = conn.execute("""
            SELECT strftime('%Y-%m', order_date) as month,
                   COALESCE(SUM(total_amount), 0) as revenue,
                   COUNT(*) as orders
            FROM orders WHERE status IN ('Completed','Shipped','Processing')
            GROUP BY month ORDER BY month ASC
        """).fetchall()
        monthly_sales = [dict(r) for r in monthly_sales][-12:]

        # Top 5 products by revenue
        top_products = conn.execute("""
            SELECT i.product_name, SUM(o.total_amount) as revenue
            FROM orders o JOIN inventory i ON o.product_id=i.id
            WHERE o.status IN ('Completed','Shipped','Processing')
            GROUP BY o.product_id ORDER BY revenue DESC LIMIT 5
        """).fetchall()

        # Total expenses for Revenue vs Expense chart
        total_expenses = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as total FROM expenses"
        ).fetchone()["total"] or 0

        return render_template(
            "dashboard.html",
            user=user,
            total_products=total_products["count"],
            low_stock_products=low_stock_products,
            total_orders=total_orders["count"],
            recent_orders=recent_orders,
            dept_stats=dept_stats,
            order_summary=order_summary,
            total_revenue=total_revenue["total"] or 0.0,
            delivery_stats=delivery_stats,
            pending_returns=pending_returns["count"],
            payment_stats=payment_stats,
            monthly_sales=monthly_sales,
            top_products=top_products,
            total_expenses=total_expenses,
        )

    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        return render_template(
            "dashboard.html",
            error="Failed to load dashboard data",
            user=user,
        ), 500
    finally:
        close_db(conn)
