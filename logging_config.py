"""
Logging configuration for the ERP application.
Handles both file and console logging with proper formatting.
"""

import logging
import logging.handlers
import os
from pathlib import Path


def setup_logging(app):
    """Configure logging for the Flask application."""

    # Create logs directory if it doesn't exist
    logs_dir = Path(app.root_path) / "logs"
    logs_dir.mkdir(exist_ok=True)

    log_level = getattr(logging, app.config.get("LOG_LEVEL", "INFO"))

    # Remove default handlers
    for handler in app.logger.handlers[:]:
        app.logger.removeHandler(handler)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    console_handler.setFormatter(console_formatter)
    app.logger.addHandler(console_handler)

    # File handler (rotating)
    file_handler = logging.handlers.RotatingFileHandler(
        logs_dir / "erp_application.log",
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
    )
    file_handler.setLevel(log_level)
    file_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s"
    )
    file_handler.setFormatter(file_formatter)
    app.logger.addHandler(file_handler)

    # Error file handler
    error_handler = logging.handlers.RotatingFileHandler(
        logs_dir / "erp_errors.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=10,
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(file_formatter)
    app.logger.addHandler(error_handler)

    app.logger.setLevel(log_level)

    app.logger.info("Logging configured successfully")


def get_logger(name):
    """Get a logger instance for a module."""
    return logging.getLogger(name)
