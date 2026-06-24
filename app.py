"""
Flask application factory for the ERP system.
"""
import os
from flask import Flask, request
from config import get_config
from logging_config import setup_logging, get_logger
from database import init_database
from errors import register_error_handlers

logger = get_logger(__name__)


def create_app(config_name=None):
    if config_name is None:
        config_name = os.getenv("FLASK_ENV", "development")
    config = get_config(config_name)
    app = Flask(__name__)
    app.config.from_object(config)
    logger.info(f"Creating Flask app with {config_name} configuration")
    try:
        init_database()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise
    setup_logging(app)

    # ── CSRF Protection ──────────────────────────────────────────────
    try:
        from flask_wtf.csrf import CSRFProtect
        csrf = CSRFProtect(app)
        logger.info("CSRF protection enabled")
        app.extensions["csrf"] = csrf
    except ImportError:
        logger.warning(
            "Flask-WTF not installed — CSRF protection is DISABLED. "
            "Run: pip install Flask-WTF"
        )

    try:
        from flask_cors import CORS
        allowed_origins = app.config.get("CORS_ALLOWED_ORIGINS", [])
        CORS(app, resources={r"/api/*": {"origins": allowed_origins}})
    except ImportError:
        pass
    register_error_handlers(app)

    @app.after_request
    def add_security_headers(response):
        for header, value in app.config.get("SECURITY_HEADERS", {}).items():
            response.headers[header] = value
        return response

    @app.before_request
    def log_request():
        if request.endpoint and "static" not in request.endpoint:
            logger.debug(f"{request.method} {request.path} from {request.remote_addr}")

    register_blueprints(app)
    logger.info("Flask app created successfully")
    return app


def register_blueprints(app):
    from routes.auth_routes import auth_bp
    from routes.dashboard_routes import dashboard_bp
    from routes.employee_routes import employee_bp
    from routes.inventory_routes import inventory_bp
    from routes.order_routes import order_bp
    from routes.user_routes import user_bp
    from routes.report_routes import report_bp
    from routes.customer_routes import customer_bp
    from routes.wishlist_routes import wishlist_bp
    from routes.invoice_routes import invoice_bp
    from routes.expense_routes import expense_bp
    from routes.notification_routes import notification_bp
    from routes.delivery_routes import delivery_bp
    from routes.returns_routes import returns_bp
    from routes.coupons_routes import coupons_bp
    from routes.payment_routes import payment_bp
    from routes.cart_routes import cart_bp
    from routes.reviews_routes import reviews_bp
    from routes.purchase_routes import purchase_bp
    from routes.gst_routes import gst_bp
    from routes.audit_routes import audit_bp
    from routes.pnl_routes import pnl_bp
    from routes.permissions_routes import permissions_bp
    from routes.warehouse_routes import warehouse_bp
    from routes.api_routes import api_bp

    for bp in [auth_bp, dashboard_bp, employee_bp, inventory_bp, order_bp,
               user_bp, report_bp, customer_bp, wishlist_bp, invoice_bp,
               expense_bp, notification_bp, delivery_bp, returns_bp,
               coupons_bp, payment_bp, cart_bp, reviews_bp, purchase_bp,
               gst_bp, audit_bp, pnl_bp, permissions_bp, warehouse_bp, api_bp]:
        app.register_blueprint(bp)

    logger.info("All blueprints registered")


if __name__ == "__main__":
    app = create_app()
    app.run(debug=app.config["DEBUG"])
