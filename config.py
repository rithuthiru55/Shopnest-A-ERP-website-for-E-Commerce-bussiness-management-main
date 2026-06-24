"""
Configuration management for Flask ERP application.
Supports development, testing, and production environments.
"""

import os
from datetime import timedelta


class Config:
    """Base configuration class with common settings."""

    # Flask Settings
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = False
    TESTING = False

    # Secret key - MUST be changed in production
    SECRET_KEY = os.getenv(
        "SECRET_KEY", "dev-key-change-in-production-immediately"
    )

    # Session configuration
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)

    # Database configuration
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False

    # Security Headers
    SECURITY_HEADERS = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "SAMEORIGIN",
        "X-XSS-Protection": "1; mode=block",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com; img-src 'self' data: https: https://images.unsplash.com; font-src 'self' cdn.jsdelivr.net",
    }

    # Rate limiting
    RATELIMIT_STORAGE_URL = os.getenv("RATELIMIT_STORAGE_URL", "memory://")
    RATELIMIT_ENABLED = True

    # Logging
    LOG_LEVEL = "INFO"
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    # Pagination
    ITEMS_PER_PAGE = 10
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file upload

    # Email configuration (for future use)
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", True)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "noreply@erp.local")

    # Sentry Configuration (Error tracking)
    SENTRY_DSN = os.getenv("SENTRY_DSN")


class DevelopmentConfig(Config):
    """Development configuration."""

    DEBUG = True
    TESTING = False
    SESSION_COOKIE_SECURE = False
    SQLALCHEMY_ECHO = True
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "sqlite:///erp_dev.db"
    )
    LOG_LEVEL = "DEBUG"
    RATELIMIT_ENABLED = False
    # Allow all origins in dev for convenience
    CORS_ALLOWED_ORIGINS = ["*"]


class TestingConfig(Config):
    """Testing configuration."""

    TESTING = True
    DEBUG = True
    SESSION_COOKIE_SECURE = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False


class ProductionConfig(Config):
    """Production configuration."""

    DEBUG = False
    TESTING = False

    # Production database - use PostgreSQL
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///erp_prod.db"  # Allow SQLite for now
    )

    # Require HTTPS in production
    SESSION_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"

    # Production logging
    LOG_LEVEL = "WARNING"

    # Rate limiting should be enabled
    RATELIMIT_ENABLED = True

    # CORS: restrict to explicit domains only — never wildcard in production
    # Set CORS_ALLOWED_ORIGINS env var as comma-separated list
    CORS_ALLOWED_ORIGINS = [
        o.strip()
        for o in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
        if o.strip()
    ]

    # Enforce a strong secret key in production — validated at runtime, not import time
    # (see get_config() below)
    SECRET_KEY = os.getenv("SECRET_KEY", "")


# Configuration factory
def get_config(env=None):
    """Get configuration based on environment."""
    if env is None:
        env = os.getenv("FLASK_ENV", "development")

    config_map = {
        "development": DevelopmentConfig,
        "testing": TestingConfig,
        "production": ProductionConfig,
    }

    config = config_map.get(env, DevelopmentConfig)

    # Enforce SECRET_KEY is explicitly set in production — fail fast at startup
    if env == "production" and not os.environ.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY environment variable must be set in production. "
            "Run: python3 -c \"import secrets; print(secrets.token_hex(32))\""
        )

    return config
