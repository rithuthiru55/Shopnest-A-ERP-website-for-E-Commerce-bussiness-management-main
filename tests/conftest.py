"""
Pytest configuration and shared fixtures for ShopNest ERP tests.
"""
import os
import pytest
import sys

# Ensure the project root is on the path when running tests from /tests
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("FLASK_ENV", "testing")
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")


@pytest.fixture(scope="session")
def app():
    """Create a test application instance with in-memory database."""
    from app import create_app

    application = create_app("testing")
    application.config.update(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,  # Disable CSRF for easier form testing
            "DATABASE": ":memory:",
        }
    )
    yield application


@pytest.fixture
def client(app):
    """Test client for making requests."""
    return app.test_client()


@pytest.fixture
def runner(app):
    """Test CLI runner."""
    return app.test_cli_runner()


@pytest.fixture
def auth_client(client):
    """A test client that is already logged in as admin."""
    client.post(
        "/login",
        data={"username": "admin", "password": "admin123"},
        follow_redirects=True,
    )
    return client


@pytest.fixture
def employee_client(client):
    """A test client logged in as an employee."""
    client.post(
        "/login",
        data={"username": "employee", "password": "emp123"},
        follow_redirects=True,
    )
    return client


@pytest.fixture
def user_client(client):
    """A test client logged in as a regular user (customer)."""
    client.post(
        "/login",
        data={"username": "user", "password": "user123"},
        follow_redirects=True,
    )
    return client
