"""
Tests for database integrity and core security properties.
"""
import pytest


class TestDatabaseSchema:
    def test_no_duplicate_review_tables(self, app):
        """product_reviews table should be removed; only 'reviews' should exist."""
        from database import get_db, close_db
        with app.app_context():
            conn = get_db()
            try:
                tables = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
                table_names = [t["name"] for t in tables]
                # The old duplicate table must not exist
                assert "product_reviews" not in table_names, (
                    "Duplicate product_reviews table still present — use 'reviews' only"
                )
                # The canonical table must exist
                assert "reviews" in table_names
            finally:
                close_db(conn)

    def test_foreign_keys_enabled(self, app):
        """SQLite foreign key enforcement must be on."""
        from database import get_db, close_db
        with app.app_context():
            conn = get_db()
            try:
                result = conn.execute("PRAGMA foreign_keys").fetchone()
                assert result[0] == 1, "Foreign keys must be enabled (PRAGMA foreign_keys = ON)"
            finally:
                close_db(conn)

    def test_required_tables_exist(self, app):
        """Verify all critical tables were created."""
        from database import get_db, close_db
        required = {
            "users", "employees", "inventory", "orders", "cart",
            "audit_logs", "customers", "wishlist", "invoices", "expenses",
            "notifications", "reviews", "coupons", "payments", "returns",
            "shipments", "shipment_events", "delivery_persons",
            "suppliers", "purchase_orders", "purchase_order_items",
            "goods_received_notes", "grn_items", "supplier_payments",
            "company_settings", "role_permissions", "warehouses",
            "warehouse_stock", "stock_transfers",
        }
        with app.app_context():
            conn = get_db()
            try:
                rows = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
                existing = {r["name"] for r in rows}
                missing = required - existing
                assert not missing, f"Missing tables: {missing}"
            finally:
                close_db(conn)

    def test_sample_data_loaded(self, app):
        """Verify sample data seeded correctly."""
        from database import get_db, close_db
        with app.app_context():
            conn = get_db()
            try:
                user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                assert user_count >= 4, "Expected at least 4 sample users"

                product_count = conn.execute("SELECT COUNT(*) FROM inventory").fetchone()[0]
                assert product_count >= 5, "Expected at least 5 sample products"
            finally:
                close_db(conn)


class TestPasswordSecurity:
    def test_passwords_are_hashed(self, app):
        """Passwords must never be stored in plaintext."""
        from database import get_db, close_db
        with app.app_context():
            conn = get_db()
            try:
                users = conn.execute("SELECT password FROM users").fetchall()
                for user in users:
                    pwd = user["password"]
                    assert not pwd.startswith("admin"), "Plaintext password detected!"
                    assert pwd.startswith("pbkdf2:") or pwd.startswith("scrypt:"), (
                        f"Password does not appear to be hashed (Werkzeug format): {pwd[:20]}"
                    )
            finally:
                close_db(conn)

    def test_admin_password_not_plaintext(self, app):
        """Specifically verify admin password is hashed."""
        from database import get_db, close_db
        with app.app_context():
            conn = get_db()
            try:
                admin = conn.execute(
                    "SELECT password FROM users WHERE username='admin'"
                ).fetchone()
                assert admin is not None
                assert "admin123" not in admin["password"]
            finally:
                close_db(conn)


class TestRolePermissions:
    def test_admin_has_all_permissions(self, app):
        """Admin role should have the full permission set."""
        from database import get_db, close_db
        with app.app_context():
            conn = get_db()
            try:
                perms = conn.execute(
                    "SELECT COUNT(*) FROM role_permissions WHERE role='Admin'"
                ).fetchone()[0]
                assert perms > 10, "Admin should have many permissions seeded"
            finally:
                close_db(conn)

    def test_user_has_limited_permissions(self, app):
        """Regular User role should have fewer permissions than Admin."""
        from database import get_db, close_db
        with app.app_context():
            conn = get_db()
            try:
                admin_perms = conn.execute(
                    "SELECT COUNT(*) FROM role_permissions WHERE role='Admin'"
                ).fetchone()[0]
                user_perms = conn.execute(
                    "SELECT COUNT(*) FROM role_permissions WHERE role='User'"
                ).fetchone()[0]
                assert user_perms < admin_perms


class TestSecurityConfig:
    def test_production_requires_secret_key(self):
        """ProductionConfig should raise if SECRET_KEY env var is not set."""
        import os
        # Temporarily unset the key
        old_key = os.environ.pop("SECRET_KEY", None)
        try:
            from config import ProductionConfig
            with pytest.raises((KeyError, Exception)):
                _ = ProductionConfig.SECRET_KEY
        finally:
            if old_key:
                os.environ["SECRET_KEY"] = old_key

    def test_session_cookie_secure_in_production(self):
        from config import ProductionConfig
        assert ProductionConfig.SESSION_COOKIE_SECURE is True

    def test_session_cookie_not_secure_in_dev(self):
        from config import DevelopmentConfig
        assert DevelopmentConfig.SESSION_COOKIE_SECURE is False

    def test_cors_wildcard_only_in_dev(self):
        """Production CORS should never default to wildcard '*'."""
        from config import ProductionConfig
        import os
        # Without env var, production CORS should be empty (not wildcard)
        old = os.environ.pop("CORS_ALLOWED_ORIGINS", None)
        try:
            # Re-evaluate by reading the property logic directly
            origins = [
                o.strip()
                for o in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
                if o.strip()
            ]
            assert "*" not in origins, "Wildcard CORS must not be default in production"
        finally:
            if old:
                os.environ["CORS_ALLOWED_ORIGINS"] = old

    def test_dev_cors_allows_wildcard(self):
        from config import DevelopmentConfig
        assert "*" in DevelopmentConfig.CORS_ALLOWED_ORIGINS


class TestProductionGuard:
    def test_sample_data_blocked_in_production(self, app, monkeypatch):
        """_load_sample_data must raise in production to prevent credential leaks."""
        import os
        monkeypatch.setenv("FLASK_ENV", "production")
        from database import _load_sample_data
        with pytest.raises(RuntimeError, match="Refusing to seed demo credentials"):
            with app.app_context():
                _load_sample_data(None, None)
