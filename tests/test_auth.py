"""
Tests for authentication routes: login, signup, logout, profile.
"""
import pytest


class TestLogin:
    def test_login_page_loads(self, client):
        response = client.get("/login")
        assert response.status_code == 200
        assert b"login" in response.data.lower()

    def test_valid_admin_login(self, client):
        response = client.post(
            "/login",
            data={"username": "admin", "password": "admin123"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Welcome back" in response.data

    def test_valid_user_login(self, client):
        response = client.post(
            "/login",
            data={"username": "user", "password": "user123"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Welcome back" in response.data

    def test_wrong_password(self, client):
        response = client.post(
            "/login",
            data={"username": "admin", "password": "wrongpassword"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Invalid username or password" in response.data

    def test_unknown_user(self, client):
        response = client.post(
            "/login",
            data={"username": "ghost", "password": "anything"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Invalid username or password" in response.data

    def test_empty_credentials(self, client):
        response = client.post(
            "/login",
            data={"username": "", "password": ""},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"required" in response.data.lower()

    def test_login_sets_session(self, client):
        with client.session_transaction() as sess:
            assert "user_id" not in sess
        client.post("/login", data={"username": "admin", "password": "admin123"})
        with client.session_transaction() as sess:
            assert "user_id" in sess
            assert sess["role"] == "Admin"


class TestLogout:
    def test_logout_clears_session(self, auth_client):
        with auth_client.session_transaction() as sess:
            assert "user_id" in sess
        auth_client.get("/logout", follow_redirects=True)
        with auth_client.session_transaction() as sess:
            assert "user_id" not in sess

    def test_logout_redirects_to_login(self, auth_client):
        response = auth_client.get("/logout", follow_redirects=True)
        assert response.status_code == 200
        assert b"login" in response.data.lower()


class TestSignup:
    def test_signup_page_loads(self, client):
        response = client.get("/signup")
        assert response.status_code == 200

    def test_valid_signup(self, client):
        response = client.post(
            "/signup",
            data={
                "username": "newuser_test",
                "password": "securepass123",
                "password_confirm": "securepass123",
                "full_name": "New Test User",
                "email": "newtest@example.com",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Account created successfully" in response.data

    def test_signup_password_mismatch(self, client):
        response = client.post(
            "/signup",
            data={
                "username": "mismatch_user",
                "password": "pass1",
                "password_confirm": "pass2",
                "full_name": "Mismatch User",
                "email": "mismatch@example.com",
            },
            follow_redirects=True,
        )
        assert b"do not match" in response.data.lower()

    def test_signup_short_password(self, client):
        response = client.post(
            "/signup",
            data={
                "username": "shortpass_user",
                "password": "abc",
                "password_confirm": "abc",
                "full_name": "Short Pass User",
                "email": "short@example.com",
            },
            follow_redirects=True,
        )
        assert b"at least 6" in response.data.lower()

    def test_signup_duplicate_username(self, client):
        response = client.post(
            "/signup",
            data={
                "username": "admin",
                "password": "newpass123",
                "password_confirm": "newpass123",
                "full_name": "Duplicate Admin",
                "email": "unique_dup@example.com",
            },
            follow_redirects=True,
        )
        assert b"already exists" in response.data.lower()

    def test_signup_invalid_email(self, client):
        response = client.post(
            "/signup",
            data={
                "username": "bademail_user",
                "password": "securepass",
                "password_confirm": "securepass",
                "full_name": "Bad Email",
                "email": "notanemail",
            },
            follow_redirects=True,
        )
        assert b"valid email" in response.data.lower()


class TestProfileProtected:
    def test_profile_requires_login(self, client):
        response = client.get("/profile", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_profile_accessible_when_logged_in(self, auth_client):
        response = auth_client.get("/profile")
        assert response.status_code == 200
