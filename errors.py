"""
Custom exceptions and error handlers for the ERP application.
"""

from flask import jsonify, render_template
from logging_config import get_logger

logger = get_logger(__name__)


class ERPException(Exception):
    """Base exception for ERP application."""

    def __init__(self, message, status_code=400, payload=None):
        super().__init__()
        self.message = message
        self.status_code = status_code
        self.payload = payload

    def to_dict(self):
        """Convert exception to dictionary."""
        rv = dict(self.payload or ())
        rv["message"] = self.message
        rv["status_code"] = self.status_code
        return rv


class ValidationError(ERPException):
    """Raised when data validation fails."""

    def __init__(self, message, status_code=400):
        super().__init__(message, status_code)


class AuthenticationError(ERPException):
    """Raised when authentication fails."""

    def __init__(self, message="Authentication failed", status_code=401):
        super().__init__(message, status_code)


class AuthorizationError(ERPException):
    """Raised when user is not authorized."""

    def __init__(self, message="Access denied", status_code=403):
        super().__init__(message, status_code)


class ResourceNotFoundError(ERPException):
    """Raised when a resource is not found."""

    def __init__(self, message="Resource not found", status_code=404):
        super().__init__(message, status_code)


class DatabaseError(ERPException):
    """Raised when database operation fails."""

    def __init__(self, message="Database operation failed", status_code=500):
        super().__init__(message, status_code)


def register_error_handlers(app):
    """Register error handlers with Flask app."""

    @app.errorhandler(ERPException)
    def handle_erp_exception(error):
        logger.error(f"ERP Exception: {error.message}", exc_info=True)
        response = error.to_dict()
        return jsonify(response), error.status_code

    @app.errorhandler(404)
    def handle_not_found(error):
        logger.warning(f"404 Not Found: {error}")
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def handle_forbidden(error):
        logger.warning(f"403 Forbidden: {error}")
        return render_template("errors/403.html"), 403

    @app.errorhandler(500)
    def handle_internal_error(error):
        logger.error(f"500 Internal Server Error: {error}", exc_info=True)
        return render_template("errors/500.html"), 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        logger.error(f"Unexpected error: {error}", exc_info=True)
        if app.config.get("DEBUG"):
            raise error
        return render_template("errors/500.html"), 500
