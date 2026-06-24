"""
Inventory management routes for CRUD operations on products.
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
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger
import sqlite3

logger = get_logger(__name__)

inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


@inventory_bp.route("/")
@login_required
@role_required("Admin", "Employee", "Manager")
def list_inventory():
    """List all products."""
    user = get_current_user()
    conn = get_db()

    try:
        products = conn.execute(
            """
            SELECT * FROM inventory 
            WHERE is_active = 1
            ORDER BY product_name ASC
        """
        ).fetchall()

        return render_template(
            "inventory.html", products=products, user=user
        )
    except Exception as e:
        logger.error(f"Error listing inventory: {e}")
        flash("Failed to load inventory.", "danger")
        return redirect(url_for("dashboard.dashboard"))
    finally:
        close_db(conn)


@inventory_bp.route("/add", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def add_product():
    """Add new product."""
    user = get_current_user()

    if request.method == "POST":
        product_name = request.form.get("product_name", "").strip()
        category = request.form.get("category", "").strip()
        quantity = request.form.get("quantity", 0)
        price = request.form.get("price", 0)
        reorder_level = request.form.get("reorder_level", 10)
        supplier = request.form.get("supplier", "").strip()
        sku = request.form.get("sku", "").strip()
        description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip()

        # Validation
        errors = []
        if not product_name:
            errors.append("Product name is required")
        if not category:
            errors.append("Category is required")
        if not price or float(price) <= 0:
            errors.append("Price must be greater than 0")

        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("add_product.html", user=user)

        conn = get_db()
        try:
            conn.execute(
                """
                INSERT INTO inventory 
                (product_name, category, quantity, price, reorder_level, supplier, sku, description, image_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    product_name,
                    category,
                    quantity,
                    price,
                    reorder_level,
                    supplier,
                    sku,
                    description,
                    image_url or "/static/default-product.png",
                ),
            )
            conn.commit()

            log_action(user["id"], "CREATE_PRODUCT", "inventory", None)
            flash("Product added successfully!", "success")
            logger.info(f"New product added: {product_name} by user {user['id']}")

            return redirect(url_for("inventory.list_inventory"))
        except sqlite3.IntegrityError as e:
            if "product_name" in str(e):
                flash("Product name already exists.", "danger")
            elif "sku" in str(e):
                flash("SKU already exists.", "danger")
            else:
                flash("A duplicate entry was found.", "danger")
        except Exception as e:
            logger.error(f"Error adding product: {e}")
            flash("An error occurred while adding product.", "danger")
        finally:
            close_db(conn)

    return render_template("add_product.html", user=user)


@inventory_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def edit_product(id):
    """Edit product."""
    user = get_current_user()
    conn = get_db()

    try:
        product = conn.execute(
            "SELECT * FROM inventory WHERE id = ? AND is_active = 1", (id,)
        ).fetchone()

        if not product:
            flash("Product not found.", "danger")
            return redirect(url_for("inventory.list_inventory"))

        if request.method == "POST":
            product_name = request.form.get("product_name", "").strip()
            category = request.form.get("category", "").strip()
            quantity = request.form.get("quantity", 0)
            price = request.form.get("price", 0)
            reorder_level = request.form.get("reorder_level", 10)
            supplier = request.form.get("supplier", "").strip()
            description = request.form.get("description", "").strip()
            image_url = request.form.get("image_url", "").strip()

            conn.execute(
                """
                UPDATE inventory
                SET product_name = ?, category = ?, quantity = ?, price = ?,
                    reorder_level = ?, supplier = ?, description = ?, 
                    image_url = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """,
                (
                    product_name,
                    category,
                    quantity,
                    price,
                    reorder_level,
                    supplier,
                    description,
                    image_url or "/static/default-product.png",
                    id,
                ),
            )
            conn.commit()

            log_action(user["id"], "UPDATE_PRODUCT", "inventory", id)
            flash("Product updated successfully!", "success")
            logger.info(f"Product {id} updated by user {user['id']}")

            return redirect(url_for("inventory.list_inventory"))

        return render_template("edit_product.html", product=product, user=user)

    except Exception as e:
        logger.error(f"Error editing product: {e}")
        flash("An error occurred while updating product.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("inventory.list_inventory"))


@inventory_bp.route("/<int:id>/delete", methods=["POST"])
@login_required
@role_required("Admin")
def delete_product(id):
    """Soft delete product — Admin only."""
    user = get_current_user()
    conn = get_db()

    try:
        # Check if product is in active orders
        active_orders = conn.execute(
            "SELECT COUNT(*) as count FROM orders WHERE product_id = ?", (id,)
        ).fetchone()

        if active_orders["count"] > 0:
            flash(
                "Cannot delete product with existing orders. Please soft-delete instead.",
                "warning",
            )
            return redirect(url_for("inventory.list_inventory"))

        # Soft delete
        conn.execute(
            """
            UPDATE inventory 
            SET is_active = 0, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (id,),
        )
        conn.commit()

        log_action(user["id"], "DELETE_PRODUCT", "inventory", id)
        flash("Product deleted successfully!", "success")
        logger.info(f"Product {id} deleted by user {user['id']}")

    except Exception as e:
        logger.error(f"Error deleting product: {e}")
        flash("An error occurred while deleting product.", "danger")
    finally:
        close_db(conn)

    return redirect(url_for("inventory.list_inventory"))


# ── USER-FACING STORE ───────────────────────────────────────────

@inventory_bp.route("/store")
@login_required
def store():
    """User-facing product browsing store."""
    user = get_current_user()
    conn = get_db()
    try:
        products = conn.execute(
            """SELECT * FROM inventory WHERE is_active = 1 AND quantity > 0
               ORDER BY product_name ASC"""
        ).fetchall()
        categories = conn.execute(
            "SELECT DISTINCT category FROM inventory WHERE is_active=1 AND category IS NOT NULL ORDER BY category"
        ).fetchall()
        categories = [c["category"] for c in categories]
        return render_template("store.html", products=products, categories=categories, user=user)
    except Exception as e:
        logger.error(f"Store error: {e}")
        flash("Failed to load store.", "danger")
        return redirect(url_for("orders.list_orders"))
    finally:
        close_db(conn)


@inventory_bp.route("/<int:id>/buy", methods=["GET", "POST"])
@login_required
def buy_product(id):
    """User purchases a specific product."""
    user = get_current_user()
    conn = get_db()
    try:
        product = conn.execute(
            "SELECT * FROM inventory WHERE id=? AND is_active=1", (id,)
        ).fetchone()
        if not product:
            flash("Product not found.", "danger")
            return redirect(url_for("inventory.store"))
        if product["quantity"] <= 0:
            flash("This product is out of stock.", "warning")
            return redirect(url_for("inventory.store"))

        if request.method == "POST":
            quantity = int(request.form.get("quantity", 1))
            delivery_address = request.form.get("delivery_address", "").strip()
            coupon_code = request.form.get("coupon_code", "").strip().upper()
            discount_amount = 0.0

            if quantity <= 0 or quantity > product["quantity"]:
                flash(f"Invalid quantity. Available: {product['quantity']}", "danger")
                return render_template("buy_product.html", product=product, user=user)

            if not delivery_address:
                flash("Delivery address is required.", "danger")
                return render_template("buy_product.html", product=product, user=user)

            total_amount = product["price"] * quantity

            # Apply coupon
            if coupon_code:
                from datetime import date
                today = date.today().isoformat()
                coupon = conn.execute(
                    """SELECT * FROM coupons WHERE code=? AND is_active=1
                       AND (valid_from IS NULL OR valid_from<=?)
                       AND (valid_until IS NULL OR valid_until>=?)
                       AND used_count < max_uses""",
                    (coupon_code, today, today)
                ).fetchone()
                if coupon and total_amount >= coupon["min_order_amount"]:
                    if coupon["discount_type"] == "Percentage":
                        discount_amount = total_amount * coupon["discount_value"] / 100
                    else:
                        discount_amount = min(coupon["discount_value"], total_amount)
                    conn.execute("UPDATE coupons SET used_count=used_count+1 WHERE code=?", (coupon_code,))

            final_amount = max(0, total_amount - discount_amount)

            cur = conn.execute(
                """INSERT INTO orders (product_id, user_id, quantity, total_amount, status,
                                       delivery_address, coupon_code, discount_amount)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (id, user["id"], quantity, final_amount, "Pending",
                 delivery_address, coupon_code or None, discount_amount)
            )
            new_order_id = cur.lastrowid
            conn.execute(
                "UPDATE inventory SET quantity=quantity-?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (quantity, id)
            )
            conn.commit()
            log_action(user["id"], "BUY_PRODUCT", "inventory", id)
            flash("Order placed! Please complete your payment.", "info")
            return redirect(url_for("payments.checkout", order_id=new_order_id))

        return render_template("buy_product.html", product=product, user=user)
    except Exception as e:
        logger.error(f"Buy product error: {e}")
        flash("An error occurred.", "danger")
        return redirect(url_for("inventory.store"))
    finally:
        close_db(conn)


@inventory_bp.route("/barcode-scanner")
@login_required
@role_required("Admin", "Manager", "Employee")
def barcode_scanner():
    """Live barcode/QR code scanner page."""
    user = get_current_user()
    return render_template("barcode_scanner.html", user=user)


@inventory_bp.route("/barcode-lookup")
@login_required
def barcode_lookup():
    """JSON endpoint: look up product by SKU or name."""
    from flask import jsonify
    sku = request.args.get("sku", "").strip()
    if not sku:
        return jsonify({"found": False, "error": "No SKU provided"})
    conn = get_db()
    try:
        p = conn.execute(
            """SELECT id, product_name, category, quantity, price, reorder_level,
                      supplier, sku, description
               FROM inventory WHERE (sku=? OR id=?) AND is_active=1 LIMIT 1""",
            (sku, sku if sku.isdigit() else -1)
        ).fetchone()
        if p:
            return jsonify({"found": True, "product": dict(p)})
        return jsonify({"found": False, "error": f"No product for: {sku}"})
    finally:
        close_db(conn)


@inventory_bp.route("/<int:id>/quick-adjust", methods=["POST"])
@login_required
@role_required("Admin", "Manager", "Employee")
def quick_adjust(id):
    """Quick stock adjustment from barcode scanner."""
    from flask import jsonify
    data = request.get_json()
    conn = get_db()
    try:
        conn.execute("UPDATE inventory SET quantity=? WHERE id=?", (data.get("quantity", 0), id))
        conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        close_db(conn)


@inventory_bp.route("/<int:id>/qr-svg")
@login_required
def product_qr_svg(id):
    """Return SVG QR-like visual for a product."""
    from flask import Response
    conn = get_db()
    try:
        p = conn.execute("SELECT id, product_name, sku, price FROM inventory WHERE id=?", (id,)).fetchone()
        if not p:
            return "Not found", 404
        sku = p["sku"] or str(p["id"])
        # Visual QR using hash-based pattern
        h = abs(hash(sku + p["product_name"]))
        cells = []
        for r in range(15):
            for c in range(15):
                if (h >> ((r * 15 + c) % 60)) & 1:
                    cells.append(f'<rect x="{c*8}" y="{r*8}" width="7" height="7" rx="1" fill="#0A0C14"/>')
        # Fixed corner markers
        for ox, oy in [(0,0),(88,0),(0,88)]:
            cells += [
                f'<rect x="{ox}" y="{oy}" width="24" height="24" rx="3" fill="#0A0C14"/>',
                f'<rect x="{ox+4}" y="{oy+4}" width="16" height="16" rx="2" fill="#fff"/>',
                f'<rect x="{ox+8}" y="{oy+8}" width="8" height="8" rx="1" fill="#0A0C14"/>',
            ]
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" fill="#fff" rx="8"/>
  {"".join(cells)}
</svg>'''
        return Response(svg, mimetype="image/svg+xml")
    finally:
        close_db(conn)


@inventory_bp.route("/<int:id>/barcode-svg")
@login_required
def product_barcode_svg(id):
    """Return a simple SVG barcode for a product."""
    from flask import Response
    conn = get_db()
    try:
        p = conn.execute("SELECT id, sku, product_name FROM inventory WHERE id=?", (id,)).fetchone()
        if not p:
            return "Not found", 404
        code = p["sku"] or f"SN{p['id']:06d}"
        h = abs(hash(code))
        bars, x = [], 0
        for i in range(36):
            w = 2 + ((h >> (i * 2)) & 0x3)
            if i % 2 == 0:
                bars.append(f'<rect x="{x}" y="0" width="{w}" height="40" fill="#0A0C14"/>')
            x += w
        total_w = x
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w} 52" width="200" height="52">
  <rect width="{total_w}" height="52" fill="#fff"/>
  {"".join(bars)}
  <text x="{total_w//2}" y="50" text-anchor="middle" font-family="monospace" font-size="8" fill="#0A0C14">{code}</text>
</svg>'''
        return Response(svg, mimetype="image/svg+xml")
    finally:
        close_db(conn)
