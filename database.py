"""
Database utilities and initialization for the ERP application.
"""

import sqlite3
import os
from pathlib import Path
from logging_config import get_logger
from werkzeug.security import generate_password_hash

logger = get_logger(__name__)


def get_db(database_path="erp_database.db"):
    """Get database connection."""
    db_path = Path(database_path)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    # Enable foreign keys
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def close_db(conn):
    """Close database connection."""
    if conn:
        conn.close()


def init_database(database_path="erp_database.db"):
    """Initialize database with schema and sample data."""
    conn = get_db(database_path)
    cursor = conn.cursor()

    try:
        logger.info("Initializing database...")

        # Create tables
        _create_tables(cursor)

        # Check if admin exists
        cursor.execute("SELECT * FROM users WHERE username = ?", ("admin",))
        if not cursor.fetchone():
            logger.info("Loading sample data...")
            _load_sample_data(cursor, conn)

        conn.commit()
        logger.info("Database initialized successfully")

    except Exception as e:
        conn.rollback()
        logger.error(f"Database initialization failed: {e}")
        raise
    finally:
        close_db(conn)


def _create_tables(cursor):
    """Create all database tables."""

    # Users table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'User',
            full_name TEXT,
            email TEXT UNIQUE,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    # Employees table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE,
            phone TEXT,
            department TEXT,
            position TEXT,
            salary REAL,
            join_date DATE,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    # Inventory table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL UNIQUE,
            category TEXT,
            quantity INTEGER DEFAULT 0,
            price REAL NOT NULL,
            reorder_level INTEGER DEFAULT 10,
            supplier TEXT,
            image_url TEXT DEFAULT '/static/default-product.png',
            description TEXT,
            sku TEXT UNIQUE,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    # Orders table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT DEFAULT 'Pending',
            notes TEXT,
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES inventory(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """
    )

    # Cart table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS cart (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER DEFAULT 1,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES inventory(id) ON DELETE CASCADE,
            UNIQUE(user_id, product_id)
        )
    """
    )

    # Audit log table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            entity_type TEXT,
            entity_id INTEGER,
            old_values TEXT,
            new_values TEXT,
            ip_address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
        )
    """
    )

    # Customers table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT NOT NULL UNIQUE,
            contact_name TEXT,
            email TEXT UNIQUE,
            phone TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            zip_code TEXT,
            country TEXT,
            tax_id TEXT UNIQUE,
            credit_limit REAL DEFAULT 0,
            customer_type TEXT DEFAULT 'B2B',
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    # Wishlist table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS wishlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES inventory(id) ON DELETE CASCADE,
            UNIQUE(user_id, product_id)
        )
    """
    )

    # Invoices table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL UNIQUE,
            invoice_number TEXT UNIQUE,
            status TEXT DEFAULT 'Generated',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
        )
    """
    )

    # Expenses table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            amount REAL NOT NULL,
            expense_date DATE NOT NULL,
            payment_method TEXT DEFAULT 'Cash',
            notes TEXT,
            created_by INTEGER,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
        )
    """
    )

    # Notifications table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT,
            notification_type TEXT,
            entity_type TEXT,
            entity_id INTEGER,
            is_read BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """
    )

    # Notification preferences table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS notification_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            email_orders BOOLEAN DEFAULT 1,
            email_inventory BOOLEAN DEFAULT 1,
            email_system BOOLEAN DEFAULT 1,
            in_app_orders BOOLEAN DEFAULT 1,
            in_app_inventory BOOLEAN DEFAULT 1,
            in_app_system BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """
    )

    # Product reviews (consolidated — see `reviews` table below for full schema)
    # product_reviews table removed: use the `reviews` table for all review data.

    # Stock alerts table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS stock_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL UNIQUE,
            alert_level INTEGER DEFAULT 10,
            notify_email TEXT,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES inventory(id) ON DELETE CASCADE
        )
    """
    )


    # ── NEW TABLES FOR SHOPPING ERP ──────────────────────────────

    # Delivery persons / couriers
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS delivery_persons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL UNIQUE,
            email TEXT UNIQUE,
            vehicle_type TEXT DEFAULT 'Bike',
            vehicle_number TEXT,
            license_number TEXT,
            zone TEXT,
            is_available BOOLEAN DEFAULT 1,
            is_active BOOLEAN DEFAULT 1,
            total_deliveries INTEGER DEFAULT 0,
            rating REAL DEFAULT 5.0,
            joined_date DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    # Shipping addresses
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS shipping_addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            label TEXT DEFAULT 'Home',
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address_line1 TEXT NOT NULL,
            address_line2 TEXT,
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            zip_code TEXT NOT NULL,
            country TEXT DEFAULT 'India',
            is_default BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """
    )

    # Shipments linked to orders
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS shipments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL UNIQUE,
            delivery_person_id INTEGER,
            tracking_number TEXT UNIQUE,
            carrier TEXT DEFAULT 'Internal',
            status TEXT DEFAULT 'Preparing',
            estimated_delivery DATE,
            actual_delivery TIMESTAMP,
            shipping_cost REAL DEFAULT 0,
            delivery_address TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (delivery_person_id) REFERENCES delivery_persons(id) ON DELETE SET NULL
        )
    """
    )

    # Shipment tracking events
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS shipment_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shipment_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            location TEXT,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (shipment_id) REFERENCES shipments(id) ON DELETE CASCADE
        )
    """
    )

    # Returns / Refunds
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS returns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            reason TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'Requested',
            refund_amount REAL DEFAULT 0,
            refund_method TEXT DEFAULT 'Original Payment',
            admin_notes TEXT,
            requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """
    )

    # Coupons / Discount codes
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS coupons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            description TEXT,
            discount_type TEXT DEFAULT 'Percentage',
            discount_value REAL NOT NULL,
            min_order_amount REAL DEFAULT 0,
            max_uses INTEGER DEFAULT 100,
            used_count INTEGER DEFAULT 0,
            valid_from DATE,
            valid_until DATE,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    # Product reviews
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            order_id INTEGER,
            rating INTEGER CHECK(rating >= 1 AND rating <= 5) NOT NULL,
            title TEXT,
            comment TEXT,
            is_verified_purchase BOOLEAN DEFAULT 0,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES inventory(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(product_id, user_id)
        )
    """
    )

    # Extend orders table with new columns (safe ALTER TABLE)
    for col_sql in [
        "ALTER TABLE orders ADD COLUMN delivery_address TEXT",
        "ALTER TABLE orders ADD COLUMN shipping_cost REAL DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN discount_amount REAL DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN coupon_code TEXT",
        "ALTER TABLE orders ADD COLUMN payment_status TEXT DEFAULT 'Pending'",
        "ALTER TABLE orders ADD COLUMN payment_method TEXT",
        "ALTER TABLE orders ADD COLUMN payment_txn_id TEXT",
    ]:
        try:
            cursor.execute(col_sql)
        except sqlite3.OperationalError:
            pass  # Column already exists — safe to ignore

    # Payments table (full payment ledger)
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            payment_method TEXT NOT NULL,
            txn_id TEXT UNIQUE,
            status TEXT DEFAULT 'Pending',
            gateway_response TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """
    )

    # ── FEATURE 1: PURCHASE / SUPPLIER MANAGEMENT ──────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact_person TEXT,
            email TEXT,
            phone TEXT,
            address TEXT,
            gstin TEXT,
            payment_terms TEXT DEFAULT 'Net 30',
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            po_number TEXT UNIQUE,
            supplier_id INTEGER NOT NULL,
            created_by INTEGER NOT NULL,
            approved_by INTEGER,
            status TEXT DEFAULT 'Draft',
            total_amount REAL DEFAULT 0,
            tax_amount REAL DEFAULT 0,
            grand_total REAL DEFAULT 0,
            expected_date DATE,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id),
            FOREIGN KEY (created_by) REFERENCES users(id),
            FOREIGN KEY (approved_by) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            po_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            tax_rate REAL DEFAULT 18.0,
            tax_amount REAL DEFAULT 0,
            line_total REAL DEFAULT 0,
            received_qty INTEGER DEFAULT 0,
            FOREIGN KEY (po_id) REFERENCES purchase_orders(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES inventory(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS goods_received_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            grn_number TEXT UNIQUE,
            po_id INTEGER NOT NULL,
            received_by INTEGER NOT NULL,
            received_date DATE DEFAULT CURRENT_DATE,
            status TEXT DEFAULT 'Partial',
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (po_id) REFERENCES purchase_orders(id),
            FOREIGN KEY (received_by) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS grn_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            grn_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            ordered_qty INTEGER NOT NULL,
            received_qty INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (grn_id) REFERENCES goods_received_notes(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES inventory(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS supplier_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER NOT NULL,
            po_id INTEGER,
            amount REAL NOT NULL,
            payment_method TEXT DEFAULT 'Bank Transfer',
            reference TEXT,
            payment_date DATE DEFAULT CURRENT_DATE,
            notes TEXT,
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id),
            FOREIGN KEY (po_id) REFERENCES purchase_orders(id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        )
    """)

    # ── FEATURE 2: GST CONFIG ───────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS company_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT DEFAULT 'ShopNest Pvt Ltd',
            gstin TEXT,
            state_code TEXT DEFAULT '33',
            state_name TEXT DEFAULT 'Tamil Nadu',
            address TEXT,
            phone TEXT,
            email TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Add GST columns to inventory
    for col in [
        "ALTER TABLE inventory ADD COLUMN hsn_code TEXT",
        "ALTER TABLE inventory ADD COLUMN gst_rate REAL DEFAULT 18.0",
    ]:
        try:
            cursor.execute(col)
        except sqlite3.OperationalError:
            pass  # Column already exists — safe to ignore

    # Add GST columns to orders
    for col in [
        "ALTER TABLE orders ADD COLUMN cgst_amount REAL DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN sgst_amount REAL DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN igst_amount REAL DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN buyer_state TEXT",
        "ALTER TABLE orders ADD COLUMN is_interstate BOOLEAN DEFAULT 0",
    ]:
        try:
            cursor.execute(col)
        except sqlite3.OperationalError:
            pass  # Column already exists — safe to ignore

    # Add GST columns to invoices
    for col in [
        "ALTER TABLE invoices ADD COLUMN cgst_amount REAL DEFAULT 0",
        "ALTER TABLE invoices ADD COLUMN sgst_amount REAL DEFAULT 0",
        "ALTER TABLE invoices ADD COLUMN igst_amount REAL DEFAULT 0",
        "ALTER TABLE invoices ADD COLUMN taxable_amount REAL DEFAULT 0",
        "ALTER TABLE invoices ADD COLUMN grand_total REAL DEFAULT 0",
    ]:
        try:
            cursor.execute(col)
        except sqlite3.OperationalError:
            pass  # Column already exists — safe to ignore

    # ── FEATURE 3: MANAGER ROLE (extend users) ──────────────────────
    # Add Manager role via ALTER if missing
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN department TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists — safe to ignore

    # ── FEATURE 5: P&L (no extra table needed, derived from orders/expenses/purchase_orders) ──

    # ── Insert default company settings ─────────────────────────────
    cursor.execute("""
        INSERT OR IGNORE INTO company_settings
        (id, company_name, gstin, state_code, state_name, address, phone, email)
        VALUES (1, 'ShopNest Pvt Ltd', '33AABCS1429B1ZB', '33', 'Tamil Nadu',
                '123 Anna Salai, Chennai 600002', '044-12345678', 'accounts@shopnest.in')
    """)

    # ── FEATURE: GRANULAR PERMISSION MATRIX ─────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS role_permissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            module TEXT NOT NULL,
            action TEXT NOT NULL,
            is_granted BOOLEAN DEFAULT 1,
            updated_by INTEGER,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(role, module, action)
        )
    """)

    # ── FEATURE: MULTI-WAREHOUSE INVENTORY ──────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS warehouses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            location TEXT,
            city TEXT,
            state TEXT,
            manager_name TEXT,
            phone TEXT,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS warehouse_stock (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            warehouse_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER DEFAULT 0,
            reserved_quantity INTEGER DEFAULT 0,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES inventory(id) ON DELETE CASCADE,
            UNIQUE(warehouse_id, product_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stock_transfers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_warehouse_id INTEGER NOT NULL,
            to_warehouse_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            status TEXT DEFAULT 'Pending',
            notes TEXT,
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP,
            FOREIGN KEY (from_warehouse_id) REFERENCES warehouses(id),
            FOREIGN KEY (to_warehouse_id) REFERENCES warehouses(id),
            FOREIGN KEY (product_id) REFERENCES inventory(id)
        )
    """)

    # Add warehouse_id to orders
    for col in [
        "ALTER TABLE orders ADD COLUMN warehouse_id INTEGER",
        "ALTER TABLE inventory ADD COLUMN warehouse_location TEXT DEFAULT 'Main Warehouse'",
    ]:
        try:
            cursor.execute(col)
        except sqlite3.OperationalError:
            pass  # Column already exists — safe to ignore

    # ── Seed default role permissions ────────────────────────────────
    default_perms = [
        # Admin - all
        ("Admin", "inventory", "view"), ("Admin", "inventory", "create"),
        ("Admin", "inventory", "edit"), ("Admin", "inventory", "delete"),
        ("Admin", "orders", "view"), ("Admin", "orders", "create"),
        ("Admin", "orders", "edit"), ("Admin", "orders", "delete"),
        ("Admin", "employees", "view"), ("Admin", "employees", "create"),
        ("Admin", "employees", "edit"), ("Admin", "employees", "delete"),
        ("Admin", "reports", "view"), ("Admin", "reports", "export"),
        ("Admin", "users", "view"), ("Admin", "users", "create"),
        ("Admin", "users", "edit"), ("Admin", "users", "delete"),
        ("Admin", "warehouse", "view"), ("Admin", "warehouse", "manage"),
        ("Admin", "finance", "view"), ("Admin", "finance", "approve"),
        ("Admin", "audit", "view"), ("Admin", "settings", "manage"),
        # Manager
        ("Manager", "inventory", "view"), ("Manager", "inventory", "create"),
        ("Manager", "inventory", "edit"),
        ("Manager", "orders", "view"), ("Manager", "orders", "edit"),
        ("Manager", "employees", "view"), ("Manager", "employees", "edit"),
        ("Manager", "reports", "view"), ("Manager", "reports", "export"),
        ("Manager", "warehouse", "view"), ("Manager", "warehouse", "manage"),
        ("Manager", "finance", "view"), ("Manager", "finance", "approve"),
        ("Manager", "audit", "view"),
        # Employee
        ("Employee", "inventory", "view"), ("Employee", "inventory", "create"),
        ("Employee", "inventory", "edit"),
        ("Employee", "orders", "view"), ("Employee", "orders", "edit"),
        ("Employee", "reports", "view"),
        ("Employee", "warehouse", "view"),
        # User
        ("User", "orders", "view"), ("User", "orders", "create"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO role_permissions (role, module, action) VALUES (?, ?, ?)",
        default_perms
    )

    # ── Seed warehouses ──────────────────────────────────────────────
    warehouses_data = [
        ("Main Warehouse", "123 Anna Salai", "Chennai", "Tamil Nadu", "Ravi Kumar", "9876540001"),
        ("North Hub", "45 NH-1 Industrial Area", "Delhi", "Delhi", "Amit Singh", "9876540002"),
        ("West Depot", "Plot 88, MIDC", "Mumbai", "Maharashtra", "Priya Joshi", "9876540003"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO warehouses (name, location, city, state, manager_name, phone) VALUES (?,?,?,?,?,?)",
        warehouses_data
    )

    logger.info("Database tables created successfully")


def _load_sample_data(cursor, conn):
    """Load comprehensive demo data for all tables.

    WARNING: This function seeds DEMO credentials (admin/admin123, etc.).
    It is only called when no admin user exists, which should never happen
    in a production environment. Set FLASK_ENV=production to be safe.
    """
    import os
    if os.getenv("FLASK_ENV") == "production":
        logger.error(
            "SAFETY ABORT: _load_sample_data() called in production environment. "
            "Demo data with default credentials must never be seeded to production."
        )
        raise RuntimeError(
            "Refusing to seed demo credentials in production. "
            "Create an admin user manually or use a migration script."
        )

    # ── USERS ─────────────────────────────────────────────────────
    from werkzeug.security import generate_password_hash as gph
    users = [
        ("admin",    gph("admin123"),  "Admin",    "Arjun Kumar",      "arjun@shopx.com"),
        ("manager",  gph("mgr123"),    "Manager",  "Ravi Menon",       "ravi@shopx.com"),
        ("employee", gph("emp123"),    "Employee", "Priya Sharma",     "priya@shopx.com"),
        ("user",     gph("user123"),   "User",     "Sneha Patel",      "sneha@gmail.com"),
        ("user2",    gph("user123"),   "User",     "Karthik Nair",     "karthik@gmail.com"),
        ("user3",    gph("user123"),   "User",     "Divya Reddy",      "divya@gmail.com"),
    ]
    cursor.executemany(
        "INSERT INTO users (username,password,role,full_name,email) VALUES (?,?,?,?,?)", users
    )

    # ── EMPLOYEES ─────────────────────────────────────────────────
    employees = [
        ("Arjun Kumar",    "arjun@shopx.com",   "9876543210", "Management", "CEO",                120000, "2020-01-10"),
        ("Priya Sharma",   "priya@shopx.com",   "9876543211", "Operations", "Operations Manager",  75000, "2021-03-15"),
        ("Ravi Menon",     "ravi@shopx.com",    "9876543212", "Sales",      "Sales Manager",        68000, "2021-07-20"),
        ("Ananya Singh",   "ananya@shopx.com",  "9876543213", "IT",         "Backend Developer",    72000, "2022-01-08"),
        ("Vikram Joshi",   "vikram@shopx.com",  "9876543214", "IT",         "Frontend Developer",   68000, "2022-04-01"),
        ("Meera Nair",     "meera@shopx.com",   "9876543215", "HR",         "HR Manager",           60000, "2021-11-15"),
        ("Suresh Babu",    "suresh@shopx.com",  "9876543216", "Finance",    "Accountant",           55000, "2022-06-10"),
        ("Lakshmi Iyer",   "lakshmi@shopx.com", "9876543217", "Marketing",  "Marketing Lead",       65000, "2022-09-01"),
        ("Deepak Rao",     "deepak@shopx.com",  "9876543218", "Operations", "Warehouse Manager",    52000, "2023-01-20"),
        ("Kavya Pillai",   "kavya@shopx.com",   "9876543219", "Sales",      "Sales Executive",      45000, "2023-05-15"),
    ]
    cursor.executemany(
        "INSERT INTO employees (name,email,phone,department,position,salary,join_date) VALUES (?,?,?,?,?,?,?)",
        employees
    )

    # ── INVENTORY ─────────────────────────────────────────────────
    inventory = [
        ("Samsung Galaxy S24",  "Electronics",  45, 79999, 10, "Samsung India",
         "https://images.unsplash.com/photo-1610945265064-0e34e5519bbf?w=400",
         "6.2-inch AMOLED, 50MP camera, 5000mAh", "PHN-001"),
        ("iPhone 15 Pro",        "Electronics",  20, 134999, 5, "Apple Inc",
         "https://images.unsplash.com/photo-1695048133142-1a20484d2569?w=400",
         "A17 Pro chip, titanium design, ProCamera", "PHN-002"),
        ("Dell Inspiron Laptop", "Electronics",  18, 65999, 5, "Dell Technologies",
         "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400",
         "Intel i7, 16GB RAM, 512GB SSD, 15.6 FHD", "LAP-001"),
        ("Sony WH-1000XM5",      "Electronics",  35, 29999, 8, "Sony India",
         "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400",
         "Industry-leading noise cancellation, 30hr battery", "AUD-001"),
        ("Nike Air Max 270",     "Footwear",     60, 12999, 15, "Nike India",
         "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400",
         "Max Air cushioning, breathable mesh upper", "SHO-001"),
        ("Adidas Ultraboost 22", "Footwear",     40, 14999, 10, "Adidas India",
         "https://images.unsplash.com/photo-1608231387042-66d1773070a5?w=400",
         "Boost midsole technology, Primeknit upper", "SHO-002"),
        ("Levi's 511 Slim Jeans","Clothing",     80, 3999, 20, "Levi Strauss India",
         "https://images.unsplash.com/photo-1542272604-787c3835535d?w=400",
         "Slim fit, stretch denim, 5-pocket styling", "CLO-001"),
        ("Canon EOS R50",        "Electronics",  12, 84999, 3, "Canon India",
         "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=400",
         "24.2MP APS-C sensor, 4K video, compact mirrorless", "CAM-001"),
        ("Whirlpool 1.5T AC",    "Appliances",   8,  42999, 3, "Whirlpool India",
         "https://images.unsplash.com/photo-1558618666-fcd25c85cd64?w=400",
         "5-star rated, inverter compressor, auto-clean", "APP-001"),
        ("Kindle Paperwhite",    "Electronics",  55, 13999, 12, "Amazon India",
         "https://images.unsplash.com/photo-1592890288564-76628a30a657?w=400",
         "6.8-inch display, waterproof, 10-week battery", "TAB-001"),
        ("Yoga Mat Premium",     "Sports",       90, 1999, 25, "Decathlon India",
         "https://images.unsplash.com/photo-1601925228009-a3abbc4a4a6b?w=400",
         "6mm thick, non-slip, eco-friendly TPE material", "SPT-001"),
        ("Instant Pot 6Qt",      "Appliances",   3,  9999, 5,  "Instant Brands",
         "https://images.unsplash.com/photo-1586201375761-83865001e31c?w=400",
         "7-in-1 multi-cooker, pressure cooker, slow cooker", "APP-002"),
    ]
    cursor.executemany(
        "INSERT INTO inventory (product_name,category,quantity,price,reorder_level,supplier,image_url,description,sku) VALUES (?,?,?,?,?,?,?,?,?)",
        inventory
    )

    # ── CUSTOMERS ─────────────────────────────────────────────────
    customers = [
        ("TechWorld Pvt Ltd",    "Rahul Mehta",     "rahul@techworld.com",   "9800001111", "42 MG Road",            "Bengaluru", "Karnataka", "560001", "India", "GST29ABC1234Z1",  500000, "B2B"),
        ("FashionHub India",     "Nisha Kapoor",    "nisha@fashionhub.in",   "9800002222", "88 Brigade Road",       "Bengaluru", "Karnataka", "560025", "India", "GST29DEF5678Z2",  250000, "B2B"),
        ("EduTech Solutions",    "Amit Verma",      "amit@edutech.com",      "9800003333", "15 Koramangala",        "Bengaluru", "Karnataka", "560034", "India", "GST29GHI9012Z3",  150000, "B2B"),
        ("Sneha Retail Chain",   "Sneha Pillai",    "sneha@sneharet.com",    "9800004444", "202 Anna Salai",        "Chennai",   "Tamil Nadu", "600002","India", "GST33JKL3456Z4",  300000, "B2B"),
        ("Kiran Enterprises",    "Kiran Bose",      "kiran@kiranent.com",    "9800005555", "7 Park Street",         "Kolkata",   "West Bengal","700016","India", "GST19MNO7890Z5",  200000, "B2B"),
        ("Direct Consumer 1",    "Aryan Gupta",     "aryan.gupta@gmail.com", "9800006666", "304 Sector 15",         "Noida",     "UP",         "201301","India", None,               50000, "B2C"),
        ("Direct Consumer 2",    "Pooja Rao",       "pooja.rao@gmail.com",   "9800007777", "12 Banjara Hills",      "Hyderabad", "Telangana",  "500034","India", None,               30000, "B2C"),
        ("Sunrise Distributors", "Mohan Lal",       "mohan@sunrise.com",     "9800008888", "56 Linking Road",       "Mumbai",    "Maharashtra","400054","India", "GST27PQR1234Z6",  750000, "B2B"),
    ]
    cursor.executemany(
        "INSERT INTO customers (company_name,contact_name,email,phone,address,city,state,zip_code,country,tax_id,credit_limit,customer_type) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        customers
    )

    # ── DELIVERY PERSONS ──────────────────────────────────────────
    delivery_persons = [
        ("Ramesh Kumar",  "9700001111", "ramesh@delivery.com",  "Bike",    "TN01AB1234", "DL-TN-2019-0001", "North Chennai",  1, 1, 142, 4.8, "2022-03-01"),
        ("Suraj Singh",   "9700002222", "suraj@delivery.com",   "Scooter", "TN01CD5678", "DL-TN-2020-0002", "South Chennai",  1, 1,  98, 4.6, "2022-05-15"),
        ("Manoj Pillai",  "9700003333", "manoj@delivery.com",   "Bike",    "TN02EF9012", "DL-TN-2018-0003", "West Chennai",   0, 1, 215, 4.9, "2021-11-20"),
        ("Venkat Rajan",  "9700004444", "venkat@delivery.com",  "Car",     "TN03GH3456", "DL-TN-2017-0004", "East Chennai",   1, 1,  87, 4.5, "2023-01-10"),
        ("Dinesh Babu",   "9700005555", "dinesh@delivery.com",  "Bike",    "TN04IJ7890", "DL-TN-2021-0005", "Central",        0, 1, 176, 4.7, "2022-08-05"),
        ("Prakash Raj",   "9700006666", "prakash@delivery.com", "Van",     "TN05KL1234", "DL-TN-2016-0006", "All Zones",      1, 1, 310, 4.9, "2021-06-01"),
    ]
    cursor.executemany(
        "INSERT INTO delivery_persons (full_name,phone,email,vehicle_type,vehicle_number,license_number,zone,is_available,is_active,total_deliveries,rating,joined_date) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        delivery_persons
    )

    # ── ORDERS ────────────────────────────────────────────────────
    orders = [
        # (product_id, user_id, quantity, total_amount, status, delivery_address, coupon_code, discount_amount, order_date)
        (1,  4, 1,  79999, "Completed",   "304 Sector 15, Noida, UP 201301",           "SAVE10", 8000,  "2025-09-05 10:30:00"),
        (3,  5, 1,  65999, "Completed",   "12 Banjara Hills, Hyderabad 500034",         None,     0,     "2025-10-12 14:20:00"),
        (4,  6, 2,  59998, "Shipped",     "7 Park Street, Kolkata 700016",              "FLAT500",500,   "2025-10-28 09:15:00"),
        (5,  4, 1,  12999, "Processing",  "304 Sector 15, Noida, UP 201301",            None,     0,     "2025-11-03 16:45:00"),
        (2,  5, 1, 134999, "Pending",     "12 Banjara Hills, Hyderabad 500034",         None,     0,     "2025-11-18 11:00:00"),
        (7,  6, 3,  11997, "Completed",   "7 Park Street, Kolkata 700016",              "SAVE10", 1200,  "2025-11-22 13:30:00"),
        (10, 4, 2,  27998, "Completed",   "304 Sector 15, Noida, UP 201301",            None,     0,     "2025-12-07 10:00:00"),
        (11, 5, 5,   9995, "Processing",  "12 Banjara Hills, Hyderabad 500034",         None,     0,     "2025-12-15 15:20:00"),
        (8,  6, 1,  84999, "Shipped",     "7 Park Street, Kolkata 700016",              None,     0,     "2026-01-08 12:10:00"),
        (6,  4, 1,  14999, "Cancelled",   "304 Sector 15, Noida, UP 201301",            None,     0,     "2026-01-20 09:45:00"),
        (9,  5, 1,  42999, "Completed",   "12 Banjara Hills, Hyderabad 500034",         "FLAT500",500,   "2026-02-05 14:00:00"),
        (1,  6, 1,  79999, "Pending",     "7 Park Street, Kolkata 700016",              None,     0,     "2026-02-20 11:30:00"),
        (3,  4, 2, 131998, "Completed",   "304 Sector 15, Noida, UP 201301",            None,     0,     "2025-08-14 10:00:00"),
        (4,  5, 1,  29999, "Completed",   "12 Banjara Hills, Hyderabad 500034",         None,     0,     "2025-09-25 16:00:00"),
        (12, 6, 3,  17997, "Delivered",   "7 Park Street, Kolkata 700016",              None,     0,     "2025-10-05 09:00:00"),
        (5,  4, 1,  12999, "Completed",   "304 Sector 15, Noida, UP 201301",            "TECH2024",1300, "2025-11-30 14:30:00"),
        (8,  5, 1,  84999, "Completed",   "12 Banjara Hills, Hyderabad 500034",         None,     0,     "2025-12-22 10:15:00"),
        (6,  6, 2,  29998, "Delivered",   "7 Park Street, Kolkata 700016",              None,     0,     "2026-01-14 13:45:00"),
        (10, 4, 1,  13999, "Completed",   "304 Sector 15, Noida, UP 201301",            None,     0,     "2026-02-10 11:00:00"),
        (7,  5, 2,   7998, "Completed",   "12 Banjara Hills, Hyderabad 500034",         "SAVE10", 800,   "2026-02-24 15:30:00"),
    ]
    cursor.executemany(
        "INSERT INTO orders (product_id,user_id,quantity,total_amount,status,delivery_address,coupon_code,discount_amount,order_date) VALUES (?,?,?,?,?,?,?,?,?)",
        orders
    )

    # ── SHIPMENTS ─────────────────────────────────────────────────
    shipments = [
        # (order_id, delivery_person_id, tracking_number, carrier, status, est_delivery, actual_delivery, shipping_cost, delivery_address)
        (1, 1, "TRK001234567890", "Internal", "Delivered",         "2024-11-20", "2024-11-20 14:30:00", 99,  "304 Sector 15, Noida, UP 201301"),
        (2, 3, "TRK002345678901", "FedEx",    "Delivered",         "2024-11-22", "2024-11-21 11:00:00", 150, "12 Banjara Hills, Hyderabad 500034"),
        (3, 5, "TRK003456789012", "BlueDart", "Out for Delivery",  "2024-12-01", None,                  120, "7 Park Street, Kolkata 700016"),
        (7, 2, "TRK004567890123", "Internal", "Delivered",         "2024-11-25", "2024-11-25 16:00:00", 99,  "304 Sector 15, Noida, UP 201301"),
        (9, 4, "TRK005678901234", "DHL",      "In Transit",        "2024-12-03", None,                  200, "7 Park Street, Kolkata 700016"),
        (11,6, "TRK006789012345", "Internal", "Delivered",         "2024-11-28", "2024-11-28 10:00:00", 99,  "12 Banjara Hills, Hyderabad 500034"),
    ]
    cursor.executemany(
        "INSERT INTO shipments (order_id,delivery_person_id,tracking_number,carrier,status,estimated_delivery,actual_delivery,shipping_cost,delivery_address) VALUES (?,?,?,?,?,?,?,?,?)",
        shipments
    )

    # ── SHIPMENT EVENTS ───────────────────────────────────────────
    events = [
        # TRK001 - Delivered
        (1,"Preparing",      "ShopX Warehouse, Chennai",     "Order received, preparing for dispatch"),
        (1,"Dispatched",     "ShopX Warehouse, Chennai",     "Package handed to Ramesh Kumar (Bike TN01AB1234)"),
        (1,"In Transit",     "Chennai Hub",                  "Package in transit to destination city"),
        (1,"Out for Delivery","Noida Sorting Center",        "Out for delivery with courier"),
        (1,"Delivered",      "304 Sector 15, Noida",         "Delivered successfully. Signed by: Aryan Gupta"),
        # TRK002 - Delivered
        (2,"Preparing",      "ShopX Warehouse, Chennai",     "Order packed and ready"),
        (2,"Dispatched",     "ShopX Warehouse, Chennai",     "Handed to FedEx courier"),
        (2,"In Transit",     "FedEx Mumbai Hub",             "In transit via FedEx network"),
        (2,"Delivered",      "12 Banjara Hills, Hyderabad",  "Delivered to customer"),
        # TRK003 - Out for Delivery
        (3,"Preparing",      "ShopX Warehouse, Chennai",     "Order packed"),
        (3,"Dispatched",     "ShopX Warehouse, Chennai",     "Handed to BlueDart"),
        (3,"In Transit",     "BlueDart Kolkata Hub",         "Arrived at destination city hub"),
        (3,"Out for Delivery","Kolkata Delivery Zone",       "Out for delivery with Dinesh Babu"),
        # TRK004 - Delivered
        (4,"Preparing",      "ShopX Warehouse, Chennai",     "Order packed and verified"),
        (4,"Dispatched",     "ShopX Warehouse, Chennai",     "With courier Suraj Singh"),
        (4,"Delivered",      "304 Sector 15, Noida",         "Delivered to customer"),
        # TRK005 - In Transit
        (5,"Preparing",      "ShopX Warehouse, Chennai",     "Processing order"),
        (5,"Dispatched",     "ShopX Warehouse, Chennai",     "Handed to DHL"),
        (5,"In Transit",     "DHL Chennai Gateway",          "Departed Chennai, heading to Kolkata"),
        # TRK006 - Delivered
        (6,"Preparing",      "ShopX Warehouse, Chennai",     "Order ready"),
        (6,"Dispatched",     "ShopX Warehouse, Chennai",     "With Prakash Raj (Van)"),
        (6,"Delivered",      "12 Banjara Hills, Hyderabad",  "Delivered. Signed by: Pooja Rao"),
    ]
    cursor.executemany(
        "INSERT INTO shipment_events (shipment_id,status,location,description) VALUES (?,?,?,?)",
        events
    )

    # ── INVOICES ──────────────────────────────────────────────────
    invoices = [
        (1, "INV-20241115001", "Paid"),
        (2, "INV-20241116002", "Paid"),
        (3, "INV-20241118003", "Generated"),
        (6, "INV-20241120004", "Paid"),
        (7, "INV-20241122005", "Generated"),
        (11,"INV-20241125006", "Paid"),
    ]
    cursor.executemany(
        "INSERT INTO invoices (order_id,invoice_number,status) VALUES (?,?,?)",
        invoices
    )

    # ── EXPENSES ──────────────────────────────────────────────────
    expenses = [
        ("Rent",        "Warehouse rent - November 2024",           85000,  "2024-11-01", "Bank Transfer", "Monthly warehouse lease payment",  2),
        ("Salaries",    "Staff salaries - October 2024",            325000, "2024-10-31", "Bank Transfer", "Monthly payroll",                  2),
        ("Marketing",   "Google Ads campaign - Diwali sale",        45000,  "2024-10-20", "Credit Card",   "Festive season campaign",          2),
        ("Utilities",   "Electricity + Internet - November",         8500,  "2024-11-05", "Bank Transfer", "Utility bills",                    2),
        ("Equipment",   "New barcode scanners x5",                  12500,  "2024-10-15", "Credit Card",   "Purchased from TechSupplier Inc",  2),
        ("Travel",      "Supplier visit to Mumbai",                   6800,  "2024-10-08", "Cash",          "Flight + hotel",                   2),
        ("Marketing",   "Instagram influencer collab",              15000,  "2024-11-10", "Bank Transfer", "Product promotion deal",           2),
        ("Office",      "Stationery and packaging materials",         3200,  "2024-11-12", "Cash",          "Monthly supplies",                 2),
        ("Rent",        "Warehouse rent - December 2024",            85000,  "2024-12-01", "Bank Transfer", "Monthly warehouse lease payment",  2),
        ("Equipment",   "Laptop for new developer hire",             68000,  "2024-11-20", "Credit Card",   "Dell Inspiron for Vikram Joshi",   2),
        ("Marketing",   "SEO tool subscription - annual",           18000,  "2024-11-01", "Credit Card",   "Ahrefs annual plan",               2),
        ("Operations",  "Courier partner onboarding fee",            5000,  "2024-10-25", "Bank Transfer", "BlueDart enterprise account",      2),
    ]
    cursor.executemany(
        "INSERT INTO expenses (category,description,amount,expense_date,payment_method,notes,created_by) VALUES (?,?,?,?,?,?,?)",
        expenses
    )

    # ── COUPONS ───────────────────────────────────────────────────
    coupons = [
        ("SAVE10",   "10% off on all orders",          "Percentage", 10,   500,  500, 87,  "2024-01-01", "2025-12-31", 1),
        ("FLAT500",  "Flat ₹500 off on orders above ₹5000", "Fixed", 500, 5000,  200, 34,  "2024-01-01", "2025-06-30", 1),
        ("NEWUSER",  "20% off for new users",          "Percentage", 20,   0,    100, 12,  "2024-01-01", "2025-12-31", 1),
        ("DIWALI24", "Diwali special - 15% off",       "Percentage", 15,   1000, 1000,243, "2024-10-15", "2024-11-15", 0),
        ("TECH2024", "10% off on Electronics",         "Percentage", 10,   2000, 300, 56,  "2024-06-01", "2025-03-31", 1),
        ("FREESHIP", "Free shipping - ₹99 off",        "Fixed",      99,   0,    500, 178, "2024-01-01", "2025-12-31", 1),
    ]
    cursor.executemany(
        "INSERT INTO coupons (code,description,discount_type,discount_value,min_order_amount,max_uses,used_count,valid_from,valid_until,is_active) VALUES (?,?,?,?,?,?,?,?,?,?)",
        coupons
    )

    # ── RETURNS ───────────────────────────────────────────────────
    returns = [
        (3, 6, "Damaged in Delivery",  "The headphones arrived with a cracked headband. Box was also damaged.",
         "Requested",  59998, "Original Payment", None),
        (9, 5, "Defective Product",    "Air conditioner makes loud noise and cooling is insufficient.",
         "Approved",   42999, "Bank Transfer",    "Verified defect, approved full refund"),
        (7, 6, "Wrong Item Sent",      "Received Nike Air Max 270 but ordered Adidas Ultraboost.",
         "Refunded",   11997, "Original Payment", "Correct item shipped, refund processed"),
    ]
    cursor.executemany(
        "INSERT INTO returns (order_id,user_id,reason,description,status,refund_amount,refund_method,admin_notes) VALUES (?,?,?,?,?,?,?,?)",
        returns
    )

    # ── REVIEWS ───────────────────────────────────────────────────
    reviews = [
        (1, 4, 1, 5, "Amazing phone!", "Absolutely love the Samsung Galaxy S24. Camera is outstanding and battery life is great. Delivery was super fast!", 1),
        (3, 5, 2, 4, "Good laptop, minor issues", "Dell Inspiron performs well for day-to-day tasks. Fan is a bit loud under load. Overall satisfied.", 1),
        (4, 6, 3, 5, "Best headphones ever", "Sony WH-1000XM5 noise cancellation is unbelievable. Worth every rupee!", 1),
        (5, 4, None, 4, "Comfortable shoes", "Nike Air Max are very comfortable for long walks. Sizing runs slightly large.", 0),
        (7, 6, 6, 5, "Great jeans quality", "Levi's 511 fits perfectly and the stretch denim is very comfortable. Good stitching.", 1),
        (10, 4, 7, 5, "Kindle is a game changer", "Reading experience is phenomenal. Waterproof feature is super useful. 10/10 recommend.", 1),
        (11, 5, 8, 4, "Good yoga mat", "Grippy, thick enough and easy to clean. Good value for money.", 0),
    ]
    cursor.executemany(
        "INSERT INTO reviews (product_id,user_id,order_id,rating,title,comment,is_verified_purchase) VALUES (?,?,?,?,?,?,?)",
        reviews
    )

    # ── WISHLIST ──────────────────────────────────────────────────
    wishlist = [
        (4, 2), (4, 8), (4, 9),  # user sneha wishlist
        (5, 7), (5, 10),          # user karthik wishlist
        (6, 6), (6, 11), (6, 12), # user divya wishlist
    ]
    cursor.executemany("INSERT INTO wishlist (user_id,product_id) VALUES (?,?)", wishlist)

    # ── NOTIFICATIONS ─────────────────────────────────────────────
    notifications = [
        (4, "Order Shipped!", "Your Samsung Galaxy S24 is on its way. Tracking: TRK001234567890", "order", "orders", 1, 1),
        (4, "Order Delivered", "Your order #1 has been delivered successfully.", "order", "orders", 1, 1),
        (5, "Order Confirmed", "Your Dell Inspiron Laptop order has been confirmed.", "order", "orders", 2, 1),
        (5, "Order Delivered", "Your order #2 has been delivered. Enjoy!", "order", "orders", 2, 1),
        (6, "Order Update", "Your Sony headphones shipment is out for delivery today.", "order", "orders", 3, 0),
        (2, "Low Stock Alert", "Samsung Galaxy S24 stock is running low (20 units).", "inventory", "inventory", 1, 0),
        (2, "New Return Request", "Customer Divya Reddy requested a return for order #3.", "order", "orders", 3, 0),
        (2, "New Order Placed", "Order #12 placed by Divya Reddy for Samsung Galaxy S24.", "order", "orders", 12, 0),
        (4, "Coupon Applied", "Coupon SAVE10 applied to your order. You saved ₹8000!", "order", "orders", 1, 1),
        (2, "Return Approved", "Return for order #9 has been approved. Refund processing.", "order", "orders", 9, 1),
    ]
    cursor.executemany(
        "INSERT INTO notifications (user_id,title,message,notification_type,entity_type,entity_id,is_read) VALUES (?,?,?,?,?,?,?)",
        notifications
    )

    # ── SHIPPING ADDRESSES ────────────────────────────────────────
    addresses = [
        (4, "Home",   "Aryan Gupta",  "9800006666", "304 Sector 15",    None,          "Noida",     "UP",          "201301", "India", 1),
        (4, "Office", "Aryan Gupta",  "9800006666", "Tech Park, Block B","Floor 3",    "Noida",     "UP",          "201305", "India", 0),
        (5, "Home",   "Pooja Rao",    "9800007777", "12 Banjara Hills",  "Flat 402",   "Hyderabad", "Telangana",   "500034", "India", 1),
        (6, "Home",   "Divya Reddy",  "9800008888", "7 Park Street",     None,         "Kolkata",   "West Bengal", "700016", "India", 1),
    ]
    cursor.executemany(
        "INSERT INTO shipping_addresses (user_id,label,full_name,phone,address_line1,address_line2,city,state,zip_code,country,is_default) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        addresses
    )

    # ── WAREHOUSE STOCK ───────────────────────────────────────────
    wh_stock = [
        (1, 1, 80, 5), (1, 2, 45, 2), (1, 3, 60, 0), (1, 4, 30, 0),
        (1, 5, 25, 0), (1, 6, 55, 3), (1, 7, 40, 0), (1, 8, 100, 0),
        (2, 1, 40, 0), (2, 2, 20, 0), (2, 3, 35, 0), (2, 4, 15, 0),
        (2, 5, 18, 0), (2, 9, 50, 0), (2, 10, 30, 0),
        (3, 1, 30, 0), (3, 3, 25, 0), (3, 6, 20, 0), (3, 8, 70, 0),
        (3, 11, 45, 0), (3, 12, 35, 0),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO warehouse_stock (warehouse_id, product_id, quantity, reserved_quantity) VALUES (?,?,?,?)",
        wh_stock
    )

    # ── COMPANY SETTINGS (GST / Profile) ─────────────────────────
    cursor.execute("""
        INSERT OR IGNORE INTO company_settings
            (id, company_name, gstin, state_code, state_name, address, phone, email)
        VALUES
            (1, 'ShopNest Pvt Ltd', 'GST33AABCS1234A1Z5', '33', 'Tamil Nadu',
             '10 Anna Salai, Nungambakkam, Chennai - 600002', '044-40001234',
             'contact@shopnest.in')
    """)

    # ── GST RATES on INVENTORY ────────────────────────────────────
    gst_rates = [
        (18.0, "8517", 1),   # Samsung Galaxy
        (18.0, "8517", 2),   # iPhone
        (18.0, "8471", 3),   # Laptop
        (18.0, "8518", 4),   # Headphones
        (5.0,  "6403", 5),   # Nike shoes
        (5.0,  "6403", 6),   # Adidas shoes
        (5.0,  "6203", 7),   # Jeans
        (18.0, "8525", 8),   # Camera
        (28.0, "8415", 9),   # AC
        (18.0, "8543", 10),  # Kindle
        (12.0, "9506", 11),  # Yoga mat
        (18.0, "8516", 12),  # Instant pot
    ]
    for rate, hsn, pid in gst_rates:
        try:
            cursor.execute(
                "UPDATE inventory SET gst_rate=?, hsn_code=? WHERE id=?",
                (rate, hsn, pid)
            )
        except Exception:
            pass

    # ── PAYMENTS (for all 20 orders + historic) ───────────────────
    # order_id, user_id, amount, method, txn_id, status, created_at
    payments = [
        (1,  4,  79999, "razorpay", "TXN10001", "Success", "2025-09-05 10:35:00"),
        (2,  5,  65999, "upi",      "TXN10002", "Success", "2025-10-12 14:25:00"),
        (3,  6,  59998, "card",     "TXN10003", "Success", "2025-10-28 09:20:00"),
        (4,  4,  12999, "razorpay", "TXN10004", "Success", "2025-11-03 16:50:00"),
        (5,  5, 134999, "cod",      "TXN10005", "Pending", "2025-11-18 11:05:00"),
        (6,  6,  11997, "upi",      "TXN10006", "Success", "2025-11-22 13:35:00"),
        (7,  4,  27998, "card",     "TXN10007", "Success", "2025-12-07 10:05:00"),
        (8,  5,   9995, "razorpay", "TXN10008", "Success", "2025-12-15 15:25:00"),
        (9,  6,  84999, "card",     "TXN10009", "Success", "2026-01-08 12:15:00"),
        (10, 4,  14999, "upi",      "TXN10010", "Failed",  "2026-01-20 09:50:00"),
        (11, 5,  42999, "razorpay", "TXN10011", "Success", "2026-02-05 14:05:00"),
        (12, 6,  79999, "cod",      "TXN10012", "Pending", "2026-02-20 11:35:00"),
        (13, 4, 131998, "card",     "TXN10013", "Success", "2025-08-14 10:05:00"),
        (14, 5,  29999, "upi",      "TXN10014", "Success", "2025-09-25 16:05:00"),
        (15, 6,  17997, "razorpay", "TXN10015", "Success", "2025-10-05 09:05:00"),
        (16, 4,  12999, "card",     "TXN10016", "Success", "2025-11-30 14:35:00"),
        (17, 5,  84999, "upi",      "TXN10017", "Success", "2025-12-22 10:20:00"),
        (18, 6,  29998, "razorpay", "TXN10018", "Success", "2026-01-14 13:50:00"),
        (19, 4,  13999, "card",     "TXN10019", "Success", "2026-02-10 11:05:00"),
        (20, 5,   7998, "upi",      "TXN10020", "Success", "2026-02-24 15:35:00"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO payments (order_id,user_id,amount,payment_method,txn_id,status,created_at) VALUES (?,?,?,?,?,?,?)",
        payments
    )

    # ── SUPPLIERS ─────────────────────────────────────────────────
    suppliers = [
        ("Samsung India Electronics Pvt Ltd", "Suresh Rajan",   "suresh@samsung.in",     "1800-40-7267", "Sector 81, Noida, UP 201305",          "GST09AABCS9999Z1", "Net 30"),
        ("Apple India Pvt Ltd",               "Preethi Kumar",  "preethi@apple.in",      "1800-2090-144","19th Floor, World Trade Tower, Noida",  "GST09AABCA8888Z2", "Net 45"),
        ("Dell Technologies India",           "Rajan Nair",     "rajan.nair@dell.com",   "1800-425-4026","Embassy Golf Links, Bengaluru 560071",  "GST29AABCD7777Z3", "Net 30"),
        ("Sony India Pvt Ltd",                "Aarav Shah",     "aarav@sony.in",         "1800-103-7799","A-31, MIDC, Andheri East, Mumbai 400093","GST27AABCS6666Z4", "Net 60"),
        ("Nike Sports India Pvt Ltd",         "Meghna Pillai",  "meghna@nike.in",        "1800-102-6453","DLF Cyber City, Gurugram 122002",        "GST06AABCN5555Z5", "Net 30"),
        ("Decathlon Sports India",            "Vikash Sinha",   "vikash@decathlon.in",   "1800-102-5555","Navi Mumbai, Maharashtra 400703",        "GST27AABCD4444Z6", "Net 15"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO suppliers (name,contact_person,email,phone,address,gstin,payment_terms) VALUES (?,?,?,?,?,?,?)",
        suppliers
    )

    # ── PURCHASE ORDERS ────────────────────────────────────────────
    # po_number, supplier_id, created_by, approved_by, status, total_amount, tax_amount, grand_total, expected_date, notes, created_at
    purchase_orders = [
        ("PO-2025-001", 1, 2, 1, "Received",  340000, 61200,  401200,  "2025-08-20", "Q3 Samsung restock",           "2025-08-01"),
        ("PO-2025-002", 3, 2, 1, "Received",  197997, 35640,  233637,  "2025-09-05", "Laptop batch for retail",      "2025-08-20"),
        ("PO-2025-003", 4, 2, 1, "Received",  299990, 53998,  353988,  "2025-09-15", "Sony headphones restock",      "2025-09-01"),
        ("PO-2025-004", 5, 2, 1, "Received",  259980, 13000,  272980,  "2025-10-01", "Footwear collection",          "2025-09-18"),
        ("PO-2025-005", 1, 2, 1, "Received",  539993, 97199,  637192,  "2025-10-20", "Diwali mega restock",          "2025-10-05"),
        ("PO-2025-006", 2, 2, 1, "Received",  539996, 97199,  637195,  "2025-11-05", "iPhone holiday season",        "2025-10-22"),
        ("PO-2025-007", 6, 2, 1, "Received",   79960,  9595,   89555,  "2025-11-15", "Sports goods restock",         "2025-11-01"),
        ("PO-2025-008", 3, 2, 1, "Approved",  131998, 23760,  155758,  "2026-01-10", "Jan laptop order",             "2025-12-15"),
        ("PO-2026-001", 1, 2, 1, "Approved",  399995, 71999,  471994,  "2026-02-15", "Q1 Samsung Galaxy restock",    "2026-01-20"),
        ("PO-2026-002", 4, 2, None,"Draft",   149990, 26998,  176988,  "2026-03-01", "Sony XM5 pending approval",    "2026-02-01"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO purchase_orders (po_number,supplier_id,created_by,approved_by,status,total_amount,tax_amount,grand_total,expected_date,notes,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        purchase_orders
    )

    # ── PURCHASE ORDER ITEMS ───────────────────────────────────────
    # po_id, product_id, quantity, unit_price, tax_rate, tax_amount, line_total, received_qty
    po_items = [
        (1, 1,  4, 72000, 18, 51840,  288000+51840,  4),
        (1, 10, 5, 12000, 18,  10800,  60000+10800,   5),
        (2, 3,  3, 59999, 18, 32399,  179997+32399,   3),
        (3, 4, 10, 27000, 18, 48600,  270000+48600,  10),
        (4, 5, 10, 11700,  5,  5850,  117000+5850,   10),
        (4, 6, 10, 13500,  5,  6750,  135000+6750,   10),
        (5, 1,  5, 71999, 18, 64799,  359995+64799,   5),
        (5, 2,  2,89999, 18, 32399,  179998+32399,   2),
        (6, 2,  4, 89999, 18, 64799,  359996+64799,   4),
        (7, 11,20,  1800, 12,  4320,   36000+4320,   20),
        (7, 12,10,  8999, 18, 16198,   89990+16198,  10),
        (8, 3,  2, 59999, 18, 21600,  119998+21600,   0),
        (9, 1,  5, 71999, 18, 64799,  359995+64799,   0),
        (10,4,  5, 27000, 18, 24300,  135000+24300,   0),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO purchase_order_items (po_id,product_id,quantity,unit_price,tax_rate,tax_amount,line_total,received_qty) VALUES (?,?,?,?,?,?,?,?)",
        po_items
    )

    # ── SUPPLIER PAYMENTS ──────────────────────────────────────────
    sup_payments = [
        (1, 1, 401200, "Bank Transfer", "NEFT2025081001", "2025-08-10", "Full PO-2025-001 payment", 2),
        (3, 2, 233637, "Bank Transfer", "NEFT2025082001", "2025-08-22", "PO-2025-002 cleared",       2),
        (4, 3, 353988, "Bank Transfer", "NEFT2025090501", "2025-09-05", "Sony PO-2025-003",          2),
        (5, 4, 272980, "Bank Transfer", "NEFT2025091801", "2025-09-20", "Nike/Adidas footwear",      2),
        (1, 5, 400000, "Bank Transfer", "NEFT2025100501", "2025-10-07", "Diwali stock advance",      2),
        (1, 5, 237192, "Bank Transfer", "NEFT2025101501", "2025-10-17", "Diwali stock balance",      2),
        (2, 6, 637195, "Bank Transfer", "NEFT2025102201", "2025-10-25", "Apple iPhone holiday",      2),
        (6, 7,  89555, "Bank Transfer", "NEFT2025110201", "2025-11-03", "Decathlon sports goods",    2),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO supplier_payments (supplier_id,po_id,amount,payment_method,reference,payment_date,notes,created_by) VALUES (?,?,?,?,?,?,?,?)",
        sup_payments
    )

    # ── ADDITIONAL ORDERS for 12-month chart richness ─────────────
    # These bulk orders fill in Apr-Jul 2025 so the revenue trend looks realistic
    extra_orders = [
        # April 2025
        (3,  4, 1,  65999, "Completed", "304 Sector 15, Noida",         None,     0,    "2025-04-02 10:00:00"),
        (5,  5, 2,  25998, "Completed", "12 Banjara Hills, Hyderabad",  None,     0,    "2025-04-10 14:30:00"),
        (7,  6, 3,  11997, "Completed", "7 Park Street, Kolkata",       "SAVE10", 1200, "2025-04-18 09:00:00"),
        (10, 4, 1,  13999, "Completed", "304 Sector 15, Noida",         None,     0,    "2025-04-25 16:00:00"),
        # May 2025
        (1,  5, 1,  79999, "Completed", "12 Banjara Hills, Hyderabad",  None,     0,    "2025-05-05 11:00:00"),
        (4,  6, 2,  59998, "Completed", "7 Park Street, Kolkata",       None,     0,    "2025-05-14 15:00:00"),
        (11, 4, 5,   9995, "Completed", "304 Sector 15, Noida",         None,     0,    "2025-05-20 10:30:00"),
        # June 2025
        (2,  5, 1, 134999, "Completed", "12 Banjara Hills, Hyderabad",  None,     0,    "2025-06-03 09:00:00"),
        (8,  6, 1,  84999, "Completed", "7 Park Street, Kolkata",       None,     0,    "2025-06-15 14:00:00"),
        (6,  4, 2,  29998, "Completed", "304 Sector 15, Noida",         None,     0,    "2025-06-28 11:00:00"),
        # July 2025
        (3,  5, 1,  65999, "Completed", "12 Banjara Hills, Hyderabad",  "FLAT500",500,  "2025-07-04 10:00:00"),
        (1,  6, 2, 159998, "Completed", "7 Park Street, Kolkata",       None,     0,    "2025-07-12 15:30:00"),
        (9,  4, 1,  42999, "Completed", "304 Sector 15, Noida",         None,     0,    "2025-07-20 09:00:00"),
        (4,  5, 3,  89997, "Completed", "12 Banjara Hills, Hyderabad",  "SAVE10", 9000, "2025-07-28 14:00:00"),
        # March 2026 (recent)
        (2,  4, 1, 134999, "Pending",   "304 Sector 15, Noida",         None,     0,    "2026-03-05 10:00:00"),
        (8,  5, 1,  84999, "Processing","12 Banjara Hills, Hyderabad",  None,     0,    "2026-03-12 14:00:00"),
        (1,  6, 1,  79999, "Shipped",   "7 Park Street, Kolkata",       None,     0,    "2026-03-20 09:00:00"),
        (3,  4, 1,  65999, "Completed", "304 Sector 15, Noida",         None,     0,    "2026-03-28 15:00:00"),
    ]
    cursor.executemany(
        "INSERT INTO orders (product_id,user_id,quantity,total_amount,status,delivery_address,coupon_code,discount_amount,order_date) VALUES (?,?,?,?,?,?,?,?,?)",
        extra_orders
    )

    # Payments for the extra orders (get their IDs)
    cursor.execute("SELECT id FROM orders ORDER BY id DESC LIMIT 18")
    extra_ids = [row[0] for row in cursor.fetchall()][::-1]
    extra_payments = []
    methods = ["upi","card","razorpay","cod","upi","card","razorpay","upi","card",
               "razorpay","upi","card","razorpay","upi","cod","card","upi","razorpay"]
    amounts = [65999,25998,11997,13999,79999,59998,9995,134999,84999,29998,
               65999,159998,42999,89997,134999,84999,79999,65999]
    statuses = ["Success"]*14 + ["Pending","Success","Success","Success"]
    for i, oid in enumerate(extra_ids):
        txn = f"TXN200{50+i:02d}"
        u = [4,5,6,4,5,6,4,5,6,4,5,6,4,5,4,5,6,4][i]
        extra_payments.append((oid, u, amounts[i], methods[i], txn, statuses[i]))
    cursor.executemany(
        "INSERT OR IGNORE INTO payments (order_id,user_id,amount,payment_method,txn_id,status) VALUES (?,?,?,?,?,?)",
        extra_payments
    )

    # ── AUDIT LOGS (demo activity trail) ──────────────────────────
    audit_logs = [
        (1, "login",   "users",           1, None, None,                    "192.168.1.10", "2026-03-30 09:01:00"),
        (2, "login",   "users",           2, None, None,                    "192.168.1.11", "2026-03-30 09:10:00"),
        (1, "update",  "inventory",       1, None, '{"quantity":50}',       "192.168.1.10", "2026-03-30 09:15:00"),
        (2, "create",  "orders",         21, None, None,                    "192.168.1.11", "2026-03-30 09:30:00"),
        (1, "approve", "purchase_orders", 9, None, '{"status":"Approved"}', "192.168.1.10", "2026-03-30 10:00:00"),
        (2, "update",  "inventory",       3, None, '{"quantity":20}',       "192.168.1.11", "2026-03-30 10:20:00"),
        (1, "create",  "coupons",         7, None, None,                    "192.168.1.10", "2026-03-30 11:00:00"),
        (3, "login",   "users",           3, None, None,                    "192.168.1.20", "2026-03-31 08:55:00"),
        (3, "update",  "orders",         22, None, '{"status":"Shipped"}',  "192.168.1.20", "2026-03-31 09:30:00"),
        (1, "login",   "users",           1, None, None,                    "192.168.1.10", "2026-04-01 08:50:00"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO audit_logs (user_id,action,entity_type,entity_id,old_values,new_values,ip_address,created_at) VALUES (?,?,?,?,?,?,?,?)",
        audit_logs
    )

    logger.info("Demo sample data loaded successfully — all tables populated")
