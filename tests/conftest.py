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
