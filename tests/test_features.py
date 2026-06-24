"""
Tests for dashboard, coupon validation, and returns routes.
"""
import pytest
import json


class TestDashboard:
    def test_dashboard_requires_login(self, client):
        response = client.get("/dashboard", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_admin_can_access_dashboard(self, auth_client):
        response = auth_client.get("/dashboard")
        assert response.status_code == 200

    def test_employee_can_access_dashboard(self, employee_client):
        response = employee_client.get("/dashboard")
        assert response.status_code == 200


class TestCouponValidation:
    def test_valid_coupon(self, user_client):
        response = user_client.post(
            "/payments/api/validate-coupon",
            data=json.dumps({"code": "SAVE10", "order_amount": 1000}),
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["valid"] is True
        assert data["discount"] > 0

    def test_invalid_coupon_code(self, user_client):
        response = user_client.post(
            "/payments/api/validate-coupon",
            data=json.dumps({"code": "FAKECODE", "order_amount": 1000}),
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["valid"] is False

    def test_coupon_minimum_order_not_met(self, user_client):
        response = user_client.post(
            "/payments/api/validate-coupon",
            data=json.dumps({"code": "FLAT500", "order_amount": 100}),
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["valid"] is False
        assert "minimum" in data["message"].lower()

    def test_coupon_requires_login(self, client):
        response = client.post(
            "/payments/api/validate-coupon",
            data=json.dumps({"code": "SAVE10", "order_amount": 1000}),
            content_type="application/json",
            follow_redirects=True,
        )
        assert b"log in" in response.data.lower()


class TestReturns:
    def test_returns_page_requires_login(self, client):
        response = client.get("/returns/", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_user_can_view_returns(self, user_client):
        response = user_client.get("/returns/")
        assert response.status_code == 200

    def test_admin_can_view_all_returns(self, auth_client):
        response = auth_client.get("/returns/")
        assert response.status_code == 200


class TestCart:
    def test_cart_requires_login(self, client):
        response = client.get("/cart/", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_user_can_view_cart(self, user_client):
        response = user_client.get("/cart/")
        assert response.status_code == 200

    def test_add_to_cart(self, user_client):
        response = user_client.post(
            "/cart/add",
            data={"product_id": "1", "quantity": "1"},
            follow_redirects=True,
        )
        assert response.status_code == 200


class TestWishlist:
    def test_wishlist_requires_login(self, client):
        response = client.get("/wishlist/", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_user_can_view_wishlist(self, user_client):
        response = user_client.get("/wishlist/")
        assert response.status_code == 200
