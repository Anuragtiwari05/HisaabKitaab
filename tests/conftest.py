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
# Dummy login and shop settings (config.py refuses to start without them)
os.environ["ADMIN_PASSWORD"] = "test-password"
os.environ["SESSION_SECRET"] = "test-session-secret-0123456789"
os.environ["SHOP_WHATSAPP_NUMBER"] = "919000000000"


import pytest  # noqa: E402 - imported after the settings above on purpose


@pytest.fixture(autouse=True)
def block_real_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Safety net: any test that forgets to fake the database fails right away
    instead of trying to reach (or change) the real one.
    """
    from app import database

    def refuse(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Tests must not use the real database. Fake the function you need.")

    monkeypatch.setattr(database, "get_connection", refuse)


@pytest.fixture
def anonymous_client():
    """A test browser that is NOT logged in."""
    from fastapi.testclient import TestClient

    from app import api

    # http://localhost, because the login cookie is only "Secure" on real domains
    return TestClient(api.app, base_url="http://localhost")


@pytest.fixture
def admin_client(anonymous_client):
    """A test browser that is logged in as the shopkeeper."""
    from app import auth

    auth.login_limiter.reset()
    response = anonymous_client.post("/api/admin/login", json={"password": "test-password"})
    assert response.status_code == 200
    return anonymous_client

os.environ["SHOP_NAME"] = "Sharma Kirana Store"
os.environ["PEXELS_API_KEY"] = ""
