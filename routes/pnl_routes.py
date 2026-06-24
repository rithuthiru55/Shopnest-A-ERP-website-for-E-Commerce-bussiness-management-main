"""
Profit & Loss Report — Feature 5.
P&L = Total Sales - Total Expenses - Purchase Costs
"""
from flask import Blueprint, render_template, request
from auth import login_required, role_required, get_current_user
from database import get_db, close_db
from logging_config import get_logger
from datetime import date, timedelta

logger = get_logger(__name__)
pnl_bp = Blueprint("pnl", __name__, url_prefix="/pnl")


@pnl_bp.route("/")
@login_required
@role_required("Admin", "Manager")
def pnl_report():
    """Profit & Loss Statement."""
    user = get_current_user()
    conn = get_db()
    try:
        # Date range filter
        period = request.args.get("period", "month")
        today = date.today()
        if period == "week":
            from_date = today - timedelta(days=7)
            period_label = "Last 7 Days"
        elif period == "month":
            from_date = today.replace(day=1)
            period_label = today.strftime("%B %Y")
        elif period == "quarter":
            q_start_month = ((today.month - 1) // 3) * 3 + 1
            from_date = today.replace(month=q_start_month, day=1)
            period_label = f"Q{(today.month-1)//3+1} {today.year}"
        elif period == "year":
            from_date = today.replace(month=4, day=1)  # Indian FY starts April
            if today.month < 4:
                from_date = from_date.replace(year=today.year - 1)
            period_label = f"FY {from_date.year}-{from_date.year+1}"
        else:
            from_date = date(2000, 1, 1)
            period_label = "All Time"

        from_str = from_date.isoformat()
        to_str = today.isoformat()

        # ── REVENUE (Sales) ──────────────────────────────────────────
        sales = conn.execute("""
            SELECT
              COUNT(*) as order_count,
              COALESCE(SUM(total_amount), 0) as gross_sales,
              COALESCE(SUM(discount_amount), 0) as total_discounts
            FROM orders
            WHERE payment_status='Paid'
            AND DATE(order_date) BETWEEN ? AND ?
        """, (from_str, to_str)).fetchone()

        net_sales = (sales["gross_sales"] or 0) - (sales["total_discounts"] or 0)

        # Sales by month (for chart)
        monthly_sales = conn.execute("""
            SELECT strftime('%Y-%m', order_date) as month,
                   COALESCE(SUM(total_amount),0) as revenue,
                   COUNT(*) as orders
            FROM orders WHERE payment_status='Paid'
            GROUP BY month ORDER BY month DESC LIMIT 12
        """).fetchall()

        # ── COST OF GOODS (Purchase cost) ────────────────────────────
        purchase_cost = conn.execute("""
            SELECT COALESCE(SUM(total_amount), 0) as total
            FROM purchase_orders
            WHERE status IN ('Completed','Partial')
            AND DATE(created_at) BETWEEN ? AND ?
        """, (from_str, to_str)).fetchone()

        # ── OPERATING EXPENSES ────────────────────────────────────────
        expenses = conn.execute("""
            SELECT
              COALESCE(SUM(amount), 0) as total,
              COUNT(*) as count
            FROM expenses
            WHERE DATE(expense_date) BETWEEN ? AND ?
        """, (from_str, to_str)).fetchone()

        # Expenses by category
        expense_by_cat = conn.execute("""
            SELECT category, SUM(amount) as total, COUNT(*) as count
            FROM expenses
            WHERE DATE(expense_date) BETWEEN ? AND ?
            GROUP BY category ORDER BY total DESC
        """, (from_str, to_str)).fetchall()

        # ── SALARY COST ───────────────────────────────────────────────
        salary_cost = conn.execute("""
            SELECT COALESCE(SUM(salary), 0) as total
            FROM employees WHERE is_active=1
        """).fetchone()

        # ── REFUNDS ───────────────────────────────────────────────────
        refunds = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) as total
            FROM payments WHERE status='Refunded'
            AND DATE(created_at) BETWEEN ? AND ?
        """, (from_str, to_str)).fetchone()

        # ── CALCULATIONS ──────────────────────────────────────────────
        total_revenue = net_sales
        cogs = purchase_cost["total"] or 0
        gross_profit = total_revenue - cogs
        gross_margin = (gross_profit / total_revenue * 100) if total_revenue > 0 else 0

        opex = (expenses["total"] or 0) + (salary_cost["total"] or 0) + (refunds["total"] or 0)
        net_profit = gross_profit - opex
        net_margin = (net_profit / total_revenue * 100) if total_revenue > 0 else 0

        # Top selling products in period
        top_products = conn.execute("""
            SELECT i.product_name, SUM(o.quantity) as qty_sold, SUM(o.total_amount) as revenue
            FROM orders o JOIN inventory i ON o.product_id=i.id
            WHERE o.payment_status='Paid' AND DATE(o.order_date) BETWEEN ? AND ?
            GROUP BY o.product_id ORDER BY revenue DESC LIMIT 5
        """, (from_str, to_str)).fetchall()

        company = conn.execute("SELECT * FROM company_settings WHERE id=1").fetchone()

        return render_template("pnl/report.html",
            user=user, period=period, period_label=period_label,
            from_date=from_str, to_date=to_str,
            sales=sales, net_sales=net_sales,
            purchase_cost=cogs, expenses=expenses,
            expense_by_cat=expense_by_cat,
            salary_cost=salary_cost["total"] or 0,
            refunds=refunds["total"] or 0,
            gross_profit=gross_profit, gross_margin=gross_margin,
            opex=opex, net_profit=net_profit, net_margin=net_margin,
            top_products=top_products,
            monthly_sales=list(reversed(monthly_sales)),
            company=company,
        )
    except Exception as e:
        logger.error(f"P&L error: {e}")
        raise
    finally:
        close_db(conn)
