"""
Reporting and analytics routes for data export and analysis.
"""

from flask import (
    Blueprint,
    render_template,
    request,
    send_file,
    flash,
    redirect,
    url_for,
)
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger
from io import StringIO, BytesIO
import csv
from datetime import datetime, timedelta
import json
from flask import jsonify

logger = get_logger(__name__)

report_bp = Blueprint("reports", __name__, url_prefix="/reports")


@report_bp.route("/")
@login_required
@role_required("Admin", "Employee", "Manager")
def reports():
    """Main reports dashboard."""
    user = get_current_user()
    conn = get_db()

    try:
        # Inventory by category
        inventory_by_category = conn.execute(
            """
            SELECT category, SUM(quantity) as total_quantity, COUNT(*) as product_count
            FROM inventory
            WHERE is_active = 1
            GROUP BY category
        """
        ).fetchall()

        # Orders by status
        orders_by_status = conn.execute(
            """
            SELECT status, COUNT(*) as count, SUM(total_amount) as total
            FROM orders
            GROUP BY status
        """
        ).fetchall()

        # Top selling products
        top_products = conn.execute(
            """
            SELECT i.product_name, SUM(o.quantity) as total_sold, SUM(o.total_amount) as revenue
            FROM orders o
            JOIN inventory i ON o.product_id = i.id
            GROUP BY o.product_id
            ORDER BY total_sold DESC
            LIMIT 5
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

        # Revenue summary
        total_revenue = conn.execute(
            "SELECT SUM(total_amount) as total FROM orders WHERE status = 'Completed'"
        ).fetchone()

        # Monthly revenue trend (last 6 months)
        from datetime import datetime as _dt
        _MONTH_MAP = {'01':'Jan','02':'Feb','03':'Mar','04':'Apr','05':'May','06':'Jun',
                      '07':'Jul','08':'Aug','09':'Sep','10':'Oct','11':'Nov','12':'Dec'}
        _raw_monthly = conn.execute("""
            SELECT strftime('%Y-%m', order_date) as sort_key,
                   SUM(total_amount) as revenue,
                   COUNT(*) as order_count
            FROM orders
            WHERE status IN ('Completed','Shipped','Delivered','Processing')
              AND order_date IS NOT NULL AND order_date != ''
            GROUP BY sort_key
            ORDER BY sort_key ASC
            LIMIT 6
        """).fetchall()
        # Convert sort_key to friendly label: '2025-09' → 'Sep 25'
        monthly_revenue = []
        for row in _raw_monthly:
            sk = row['sort_key'] or ''
            if sk and len(sk) == 7:
                yr, mo = sk.split('-')
                label = _MONTH_MAP.get(mo, mo) + " '" + yr[2:]
            else:
                label = sk
            monthly_revenue.append({'month': label, 'sort_key': sk,
                                     'revenue': row['revenue'], 'order_count': row['order_count']})

        # Low stock products
        low_stock = conn.execute("""
            SELECT product_name, quantity, reorder_level, category
            FROM inventory
            WHERE quantity <= reorder_level AND is_active=1
            ORDER BY quantity ASC
            LIMIT 10
        """).fetchall()

        # Customer revenue
        top_customers = conn.execute("""
            SELECT u.full_name, COUNT(o.id) as order_count, SUM(o.total_amount) as total_spent
            FROM orders o JOIN users u ON u.id = o.user_id
            WHERE o.status IN ('Completed','Delivered')
            GROUP BY o.user_id ORDER BY total_spent DESC LIMIT 5
        """).fetchall()

        # KPI summary
        total_orders = conn.execute("SELECT COUNT(*) as c FROM orders").fetchone()["c"]
        total_products = conn.execute("SELECT COUNT(*) as c FROM inventory WHERE is_active=1").fetchone()["c"]
        total_employees = conn.execute("SELECT COUNT(*) as c FROM employees WHERE is_active=1").fetchone()["c"]
        total_customers = conn.execute("SELECT COUNT(*) as c FROM users WHERE role='User'").fetchone()["c"]

        return render_template(
            "reports.html",
            user=user,
            inventory_by_category=inventory_by_category,
            orders_by_status=orders_by_status,
            top_products=top_products,
            dept_stats=dept_stats,
            total_revenue=total_revenue["total"] or 0.0,
            monthly_revenue=list(monthly_revenue),
            low_stock=low_stock,
            top_customers=top_customers,
            kpi={"orders": total_orders, "products": total_products,
                 "employees": total_employees, "customers": total_customers},
        )

    except Exception as e:
        logger.error(f"Error generating reports: {e}")
        flash("Failed to generate reports.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@report_bp.route("/export/<report_type>")
@login_required
@role_required("Admin", "Employee", "Manager")
def export_report(report_type):
    """Export report to CSV."""
    user = get_current_user()
    conn = get_db()
    fmt = request.args.get("format", "csv")

    try:
        valid_types = ["inventory", "orders", "employees", "customers", "expenses"]
        if report_type not in valid_types:
            flash("Invalid report type.", "danger")
            return redirect(url_for("reports.reports"))

        data = None
        columns = []
        filename_base = f"{report_type}_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        if report_type == "inventory":
            data = conn.execute("""
                SELECT id, product_name, category, quantity, price, reorder_level, supplier, sku
                FROM inventory WHERE is_active = 1 ORDER BY product_name
            """).fetchall()
            columns = ["ID", "Product Name", "Category", "Quantity", "Price", "Reorder Level", "Supplier", "SKU"]

        elif report_type == "orders":
            data = conn.execute("""
                SELECT o.id, i.product_name, u.full_name, o.quantity,
                       o.total_amount, o.status, o.order_date
                FROM orders o
                JOIN inventory i ON o.product_id = i.id
                JOIN users u ON o.user_id = u.id
                ORDER BY o.order_date DESC
            """).fetchall()
            columns = ["ID", "Product", "User", "Quantity", "Total Amount", "Status", "Order Date"]

        elif report_type == "employees":
            data = conn.execute("""
                SELECT id, name, email, phone, department, position, salary, join_date
                FROM employees WHERE is_active = 1 ORDER BY name
            """).fetchall()
            columns = ["ID", "Name", "Email", "Phone", "Department", "Position", "Salary", "Join Date"]

        elif report_type == "customers":
            data = conn.execute("""
                SELECT u.id, u.full_name, u.email, u.created_at,
                       COUNT(o.id) as orders, COALESCE(SUM(o.total_amount),0) as total_spent
                FROM users u LEFT JOIN orders o ON o.user_id = u.id
                WHERE u.role='User' GROUP BY u.id ORDER BY total_spent DESC
            """).fetchall()
            columns = ["ID", "Name", "Email", "Joined", "Total Orders", "Total Spent"]

        elif report_type == "expenses":
            data = conn.execute("""
                SELECT e.id, e.category, e.amount, e.description, e.expense_date,
                       u.full_name as created_by
                FROM expenses e JOIN users u ON u.id = e.created_by
                ORDER BY e.expense_date DESC
            """).fetchall()
            columns = ["ID", "Category", "Amount", "Description", "Date", "Created By"]

        if fmt == "excel":
            try:
                import openpyxl
                from openpyxl.styles import Font, PatternFill, Alignment
                from openpyxl.utils import get_column_letter
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = report_type.capitalize()

                # Header styling
                header_fill = PatternFill("solid", fgColor="FF6B35")
                header_font = Font(bold=True, color="FFFFFF", size=11)
                for ci, col in enumerate(columns, 1):
                    cell = ws.cell(row=1, column=ci, value=col)
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center")

                for ri, row in enumerate(data, 2):
                    for ci, val in enumerate(row, 1):
                        ws.cell(row=ri, column=ci, value=val)
                    if ri % 2 == 0:
                        for ci in range(1, len(columns)+1):
                            ws.cell(row=ri, column=ci).fill = PatternFill("solid", fgColor="FFF3F0")

                # Auto column width
                for ci in range(1, len(columns)+1):
                    ws.column_dimensions[get_column_letter(ci)].width = 18

                output = BytesIO()
                wb.save(output)
                output.seek(0)
                log_action(user["id"], f"EXPORT_{report_type.upper()}_EXCEL")
                return send_file(output, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                 as_attachment=True, download_name=f"{filename_base}.xlsx")
            except ImportError:
                flash("Excel export requires openpyxl. Falling back to CSV.", "warning")

        if fmt == "pdf":
            try:
                from reportlab.lib.pagesizes import letter, landscape
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib import colors
                from reportlab.lib.units import inch

                output = BytesIO()
                doc = SimpleDocTemplate(output, pagesize=landscape(letter), leftMargin=0.5*inch, rightMargin=0.5*inch)
                styles = getSampleStyleSheet()
                story = []

                # Title
                title_style = ParagraphStyle('title', parent=styles['Title'],
                    textColor=colors.HexColor('#FF6B35'), fontSize=18, spaceAfter=12)
                story.append(Paragraph(f"ShopNest ERP — {report_type.capitalize()} Report", title_style))
                story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
                story.append(Spacer(1, 20))

                table_data = [columns] + [list(row) for row in data]
                t = Table(table_data, repeatRows=1)
                t.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#FF6B35')),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0,0), (-1,0), 10),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#FFF3F0')]),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#EEEEEE')),
                    ('FONTSIZE', (0,1), (-1,-1), 8),
                    ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                    ('PADDING', (0,0), (-1,-1), 6),
                ]))
                story.append(t)
                doc.build(story)
                output.seek(0)
                log_action(user["id"], f"EXPORT_{report_type.upper()}_PDF")
                return send_file(output, mimetype="application/pdf",
                                 as_attachment=True, download_name=f"{filename_base}.pdf")
            except ImportError:
                flash("PDF export requires reportlab. Falling back to CSV.", "warning")

        # Default CSV
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(columns)
        for row in data:
            writer.writerow(list(row))

        log_action(user["id"], f"EXPORT_{report_type.upper()}_REPORT")
        output.seek(0)
        return send_file(
            BytesIO(output.getvalue().encode()),
            mimetype="text/csv",
            as_attachment=True,
            download_name=f"{filename_base}.csv",
        )

    except Exception as e:
        logger.error(f"Error exporting report: {e}")
        flash("An error occurred while exporting report.", "danger")
        return redirect(url_for("reports.reports"))
    finally:
        close_db(conn)


@report_bp.route("/api/analytics")
@login_required
@role_required("Admin", "Manager", "Employee")
def analytics_api():
    """JSON API for advanced analytics charts."""
    user = get_current_user()
    conn = get_db()
    try:
        # Monthly revenue last 12 months
        _MMAP = {'01':'Jan','02':'Feb','03':'Mar','04':'Apr','05':'May','06':'Jun',
                 '07':'Jul','08':'Aug','09':'Sep','10':'Oct','11':'Nov','12':'Dec'}
        monthly_raw = conn.execute("""
            SELECT strftime('%Y-%m', order_date) as sk,
                   SUM(total_amount) as revenue,
                   COUNT(*) as orders
            FROM orders WHERE status IN ('Completed','Shipped','Delivered','Processing')
              AND order_date IS NOT NULL AND order_date != ''
            GROUP BY sk ORDER BY sk ASC LIMIT 12
        """).fetchall()
        monthly_labels = []
        for r in monthly_raw:
            sk = r['sk'] or ''
            if sk and len(sk)==7:
                yr, mo = sk.split('-')
                monthly_labels.append(_MMAP.get(mo, mo) + " '" + yr[2:])
            else:
                monthly_labels.append(sk)

        # Category breakdown
        categories = conn.execute("""
            SELECT i.category, SUM(o.total_amount) as revenue
            FROM orders o JOIN inventory i ON i.id = o.product_id
            WHERE o.status IN ('Completed','Shipped','Delivered')
            GROUP BY i.category ORDER BY revenue DESC
        """).fetchall()

        # Order status distribution
        status_dist = conn.execute("""
            SELECT status, COUNT(*) as count FROM orders GROUP BY status
        """).fetchall()

        # Daily orders last 30 days
        daily = conn.execute("""
            SELECT date(order_date) as day, COUNT(*) as orders, SUM(total_amount) as revenue
            FROM orders
            WHERE order_date >= date('now','-30 days')
            GROUP BY day ORDER BY day ASC
        """).fetchall()

        return jsonify({
            "monthly_revenue": {
                "labels": monthly_labels,
                "revenue": [float(r["revenue"] or 0) for r in monthly_raw],
                "orders": [r["orders"] for r in monthly_raw],
            },
            "categories": {
                "labels": [r["category"] for r in categories],
                "revenue": [float(r["revenue"] or 0) for r in categories],
            },
            "status_distribution": {
                "labels": [r["status"] for r in status_dist],
                "counts": [r["count"] for r in status_dist],
            },
            "daily_trend": {
                "labels": [r["day"] for r in daily],
                "orders": [r["orders"] for r in daily],
                "revenue": [float(r["revenue"] or 0) for r in daily],
            }
        })
    finally:
        close_db(conn)



@login_required
def get_dashboard_data():
    """API endpoint for dashboard data (for charts)."""
    user = get_current_user()
    conn = get_db()

    try:
        # Get data for charts
        inventory_data = conn.execute(
            """
            SELECT category, SUM(quantity) as quantity
            FROM inventory
            WHERE is_active = 1
            GROUP BY category
        """
        ).fetchall()

        status_data = conn.execute(
            """
            SELECT status, COUNT(*) as count
            FROM orders
            GROUP BY status
        """
        ).fetchall()

        return jsonify({
            "inventory": {
                "labels": [row["category"] for row in inventory_data],
                "data": [row["quantity"] for row in inventory_data],
            },
            "orders": {
                "labels": [row["status"] for row in status_data],
                "data": [row["count"] for row in status_data],
            },
        })

    except Exception as e:
        logger.error(f"Error fetching dashboard data: {e}")
        return jsonify({"error": "Failed to fetch data"}), 500
    finally:
        close_db(conn)
