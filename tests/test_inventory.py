"""
Tests for inventory routes: list, add, edit, delete products.
"""
import pytest


class TestInventoryAccess:
    def test_inventory_requires_login(self, client):
        response = client.get("/inventory/", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_inventory_accessible_to_employee(self, employee_client):
        response = employee_client.get("/inventory/")
        assert response.status_code == 200

    def test_inventory_accessible_to_admin(self, auth_client):
        response = auth_client.get("/inventory/")
        assert response.status_code == 200

    def test_regular_user_cannot_access_inventory(self, user_client):
        """Customers should not see the staff inventory page."""
        response = user_client.get("/inventory/", follow_redirects=True)
        # Should redirect with permission denied
        assert response.status_code == 200
        assert b"permission" in response.data.lower() or b"dashboard" in response.data.lower()


class TestAddProduct:
    def test_add_product_page_loads(self, auth_client):
        response = auth_client.get("/inventory/add")
        assert response.status_code == 200

    def test_add_valid_product(self, auth_client):
        response = auth_client.post(
            "/inventory/add",
            data={
                "product_name": "Test Widget Pro",
                "category": "Electronics",
                "quantity": "50",
                "price": "999.99",
                "reorder_level": "5",
                "supplier": "Test Supplier Ltd",
                "sku": "TEST-WIDGET-001",
                "description": "A test product",
                "image_url": "",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"successfully" in response.data.lower() or b"Test Widget Pro" in response.data

    def test_add_product_missing_name(self, auth_client):
        response = auth_client.post(
            "/inventory/add",
            data={
                "product_name": "",
                "category": "Electronics",
                "quantity": "10",
                "price": "99.99",
                "reorder_level": "2",
                "supplier": "",
                "sku": "",
            },
            follow_redirects=True,
        )
        assert b"required" in response.data.lower()

    def test_add_product_zero_price(self, auth_client):
        response = auth_client.post(
            "/inventory/add",
            data={
                "product_name": "Zero Price Item",
                "category": "Misc",
                "quantity": "1",
                "price": "0",
                "reorder_level": "1",
                "supplier": "",
                "sku": "",
            },
            follow_redirects=True,
        )
        assert b"greater than 0" in response.data.lower()

    def test_employee_can_add_product(self, employee_client):
        response = employee_client.post(
            "/inventory/add",
            data={
                "product_name": "Employee Added Item",
                "category": "Test",
                "quantity": "10",
                "price": "49.99",
                "reorder_level": "2",
                "supplier": "Supplier X",
                "sku": "EMP-ITEM-001",
                "description": "",
                "image_url": "",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200

    def test_regular_user_cannot_add_product(self, user_client):
        response = user_client.post(
            "/inventory/add",
            data={
                "product_name": "Unauthorized Item",
                "category": "Test",
                "quantity": "1",
                "price": "9.99",
                "reorder_level": "1",
                "supplier": "",
                "sku": "",
            },
            follow_redirects=True,
        )
        assert b"permission" in response.data.lower() or response.status_code in (302, 403)
