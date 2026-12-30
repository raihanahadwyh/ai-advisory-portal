"""Tests use a real PostgreSQL database named portal_test, which they empty before each test."""

import os
import tempfile
from pathlib import Path

os.environ.update(
    APP_ENV="test",
    POSTGRES_DB="portal_test",
    JWT_SECRET="test-secret-0123456789-0123456789-01",
    ADMIN_EMAIL="admin@test.example",
    ADMIN_PASSWORD="admin-test-password",
    PUBLIC_EMAIL="user@test.example",
    PUBLIC_PASSWORD="public-test-password",
    STORAGE_DIR=tempfile.mkdtemp(),
    MAX_UPLOAD_MB="1",
    EMBEDDING_TOKENS_PER_MINUTE="0",
    GEMINI_API_KEY="",  # tests never call the real service
    CLAMAV_HOST="",
    QUARANTINE_RETRY_SECONDS="0",
    CONTACT_EMAIL="",
    CONTACT_PHONE="",
)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.ai import gemini  # noqa: E402
from app.ai.recommender import purposes  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.security import failed_logins  # noqa: E402
from app.database.session import get_engine, new_session  # noqa: E402
from app.main import app  # noqa: E402
from app.services import inspection, query_log  # noqa: E402
from tests.fakes import FakeScanner  # noqa: E402

BACKEND = Path(__file__).parents[1]


@pytest.fixture(scope="session", autouse=True)
def schema():
    command.upgrade(Config(BACKEND / "alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean():
    with get_engine().begin() as connection:
        connection.execute(
            text(
                "TRUNCATE users, documents, document_pages, query_logs, audit_events, products, catalogue_imports, catalogue_drafts RESTART IDENTITY CASCADE"
            )
        )
    for path in get_settings().storage_dir.glob("*"):
        path.unlink()
    failed_logins._events.clear()
    gemini._resting.clear()
    purposes.use(None)
    purposes.supplied.cache_clear()
    for limiter in ("ai_requests", "recalculations"):
        getattr(query_log, limiter)._events.clear()


@pytest.fixture(autouse=True)
def scanner(monkeypatch):
    """Finds nothing, unless a test changes it."""
    fake = FakeScanner()
    monkeypatch.setattr(inspection, "get_scanner", lambda: fake)
    return fake


@pytest.fixture
def db():
    with new_session() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def sign_in(client, role, consent=True):
    client.cookies.clear()
    response = client.post(
        "/api/auth/login",
        json={"email": os.environ[f"{role}_EMAIL"], "password": os.environ[f"{role}_PASSWORD"]},
    )
    assert response.status_code == 200
    if consent and (notice := response.json()["notice"]):
        assert client.post("/api/auth/consent", json={"version": notice}).status_code == 200
    return client


@pytest.fixture
def admin(client):
    return sign_in(client, "ADMIN")


@pytest.fixture
def public(client):
    return sign_in(client, "PUBLIC")
