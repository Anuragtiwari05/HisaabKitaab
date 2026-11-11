# conftest.py
# Job of this file: set up pytest for the pure Python tests.
# The tests need no AI, no database and no internet. We set harmless
# dummy settings BEFORE the app is imported, so the tests can never
# reach the real database or send a real WhatsApp message.

import os

os.environ["GEMINI_API_KEY"] = "test-key"
os.environ["DATABASE_URL"] = "postgresql://test:test@localhost:1/test"
os.environ["WHATSAPP_TOKEN"] = ""
os.environ["WHATSAPP_PHONE_NUMBER_ID"] = ""
os.environ["WHATSAPP_TEMPLATE_NAME"] = ""
os.environ["LANGFUSE_PUBLIC_KEY"] = ""
os.environ["LANGFUSE_SECRET_KEY"] = ""
os.environ["SESSION_SECRET"] = "test-session-secret-0123456789"
os.environ["PEXELS_API_KEY"] = ""

# The shop that the tests pretend to be. Tests never touch a real shop: all of them use fake data.
TEST_SHOP_ID = 7
TEST_SHOP = {
    "id": TEST_SHOP_ID,
    "slug": "test-kirana",
    "name": "Test Kirana",
    "owner_name": "Test Owner",
    "whatsapp_number": "919000000000",
    "address": "1 Test Road",
    "phone": "9000000001",
    "free_delivery_above": 99,
    "overdue_days": 30,
}


import pytest  # noqa: E402 - imported after the settings above on purpose


@pytest.fixture(autouse=True)
def block_real_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Safety net: any test that forgets to fake the database fails right away
    instead of trying to reach (or change) the real one.
    """
    from app import auth, database

    def refuse(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Tests must not use the real database. Fake the function you need.")

    monkeypatch.setattr(database, "get_connection", refuse)
    # Every test starts with fresh login, sign up and order counters
    auth.reset_limiters()


@pytest.fixture
def anonymous_client():
    """A test browser that is NOT logged in."""
    from fastapi.testclient import TestClient

    from app import api

    # http://localhost, because the login cookie is only "Secure" on real domains
    return TestClient(api.app, base_url="http://localhost")


@pytest.fixture
def admin_client(anonymous_client, monkeypatch: pytest.MonkeyPatch):
    """
    A test browser that is logged in as the owner of the test shop (id 7). Only the shop lookup
    is faked, so routes that read the shop (bills, settings) work without a database.
    """
    from app import auth, database

    monkeypatch.setattr(database, "get_shop", lambda shop_id: dict(TEST_SHOP) if shop_id == TEST_SHOP_ID else None)
    anonymous_client.cookies.set(auth.COOKIE_NAME, auth.make_session_token(TEST_SHOP_ID))
    return anonymous_client
