"""
Tests for payment routes and helper functions.
"""
import pytest
import re


class TestGenerateTxnId:
    def test_uses_secrets_not_random(self):
        """Verify generate_txn_id uses secrets module (not random)."""
        import ast
        import inspect
        import sys
        sys.path.insert(0, "..")
        from routes.payment_routes import generate_txn_id

        source = inspect.getsource(generate_txn_id)
        # Must NOT use random module
        assert "random" not in source, "generate_txn_id must not use random — use secrets"
        # Must use secrets
        assert "secrets" in source

    def test_txn_id_format(self):
        from routes.payment_routes import generate_txn_id
        txn = generate_txn_id()
        assert txn.startswith("TXN"), f"Expected TXN prefix, got: {txn}"
        # Should be reasonably long
        assert len(txn) >= 10

    def test_txn_ids_are_unique(self):
        from routes.payment_routes import generate_txn_id
        ids = {generate_txn_id() for _ in range(100)}
        assert len(ids) == 100, "Transaction IDs must be unique"


class TestSimulatePayment:
    def test_valid_card_payment(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment(
            "card",
            {
                "card_number": "4111111111111111",
                "card_expiry": "12/26",
                "card_cvv": "123",
                "card_name": "Test User",
            },
            1000,
        )
        assert ok is True

    def test_declined_test_card(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment(
            "card",
            {
                "card_number": "4000000000000002",
                "card_expiry": "12/26",
                "card_cvv": "123",
                "card_name": "Test User",
            },
            500,
        )
        assert ok is False
        assert "declined" in msg.lower()

    def test_missing_card_fields(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment("card", {}, 100)
        assert ok is False

    def test_valid_upi_payment(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment("upi", {"upi_id": "test@upi"}, 500)
        assert ok is True

    def test_invalid_upi_id(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment("upi", {"upi_id": "notaupiid"}, 500)
        assert ok is False

    def test_cod_above_limit(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment("cod", {}, 15000)
        assert ok is False

    def test_cod_within_limit(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment("cod", {}, 500)
        assert ok is True

    def test_valid_netbanking(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment("netbanking", {"bank": "SBI"}, 1000)
        assert ok is True

    def test_invalid_payment_method(self):
        from routes.payment_routes import _simulate_payment
        ok, msg = _simulate_payment("unknown_method", {}, 100)
        assert ok is False


class TestCheckoutRoute:
    def test_checkout_requires_login(self, client):
        response = client.get("/payments/checkout/1", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_cannot_access_another_users_checkout(self, user_client):
        """User should not be able to checkout an order that isn't theirs."""
        # Order ID 2 belongs to user2, not user
        response = user_client.get("/payments/checkout/2", follow_redirects=True)
        assert b"not found" in response.data.lower() or b"access denied" in response.data.lower()


class TestPaymentHistory:
    def test_payment_history_requires_login(self, client):
        response = client.get("/payments/history", follow_redirects=True)
        assert b"log in" in response.data.lower()

    def test_admin_sees_payment_history(self, auth_client):
        response = auth_client.get("/payments/history")
        assert response.status_code == 200

    def test_user_sees_own_payment_history(self, user_client):
        response = user_client.get("/payments/history")
        assert response.status_code == 200
