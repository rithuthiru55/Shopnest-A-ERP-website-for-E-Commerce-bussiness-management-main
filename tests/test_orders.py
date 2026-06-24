"""
Tests for order routes: list, create, update status.
"""
import pytest


class TestOrderList:
    def test_order_list_requires_login(self, client):
        response = client.get("/orders/", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_admin_sees_all_orders(self, auth_client):
        response = auth_client.get("/orders/")
        assert response.status_code == 200

    def test_user_sees_orders_page(self, user_client):
        response = user_client.get("/orders/")
        assert response.status_code == 200

    def test_employee_sees_orders(self, employee_client):
        response = employee_client.get("/orders/")
        assert response.status_code == 200


class TestAddOrder:
    def test_add_order_page_loads(self, user_client):
        response = user_client.get("/orders/add")
        assert response.status_code == 200

    def test_add_order_valid(self, user_client):
        response = user_client.post(
            "/orders/add",
            data={
                "product_id": "1",
                "quantity": "1",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        # Either success message or redirect to payment
        assert b"order" in response.data.lower()

    def test_add_order_zero_quantity(self, user_client):
        response = user_client.post(
            "/orders/add",
            data={"product_id": "1", "quantity": "0"},
            follow_redirects=True,
        )
        assert b"greater than 0" in response.data.lower()

    def test_add_order_missing_product(self, user_client):
        response = user_client.post(
            "/orders/add",
            data={"product_id": "", "quantity": "1"},
            follow_redirects=True,
        )
        assert b"required" in response.data.lower()

    def test_add_order_excessive_quantity(self, user_client):
        """Ordering more than stock should fail gracefully."""
        response = user_client.post(
            "/orders/add",
            data={"product_id": "1", "quantity": "99999"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        # Should show insufficient stock message
        assert b"insufficient" in response.data.lower() or b"stock" in response.data.lower()


class TestOrderStatusUpdate:
    def test_employee_can_update_order_status(self, employee_client):
        response = employee_client.post(
            "/orders/update_status/1",
            data={"status": "Processing"},
            follow_redirects=True,
        )
        assert response.status_code == 200

    def test_regular_user_cannot_update_status(self, user_client):
        response = user_client.post(
            "/orders/update_status/1",
            data={"status": "Completed"},
            follow_redirects=True,
        )
        # Must be denied
        assert b"permission" in response.data.lower() or b"access denied" in response.data.lower()
