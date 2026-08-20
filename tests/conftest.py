"""
LeadPilot Nexus - shared pytest fixtures.

Tests never require real AI API keys: the DATABASE_URL is pointed at a
temporary SQLite file before any application module is imported, and AI
provider calls are exercised through monkeypatching in test_ai.py /
test_workflows.py rather than hitting real vendor APIs.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# --- Ensure the project root is importable and env vars are set BEFORE
# --- any application module (config.py etc.) is imported for the first
# --- time, since Settings values are captured at import time.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

_tmp_dir = tempfile.mkdtemp(prefix="leadpilot_test_")
_tmp_db_path = os.path.join(_tmp_dir, "test_leadpilot.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db_path}"
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("ANTHROPIC_API_KEY", "")
os.environ.setdefault("GEMINI_API_KEY", "")
os.environ.setdefault("GROQ_API_KEY", "")
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from database import Base, engine, SessionLocal  # noqa: E402
import app as app_module  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _init_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    with TestClient(app_module.app) as c:
        yield c


@pytest.fixture()
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
