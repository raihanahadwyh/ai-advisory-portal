"""The notice after the first login, and the ready-made accounts."""

import pytest
from sqlalchemy import select

from app.core.config import REPO_ROOT, SAMPLES, Settings, get_settings
from app.database.models import QueryLog, User
from app.services import consent
from app.services.users import authenticate, seed_accounts
from tests.conftest import sign_in

NEED = {"need": "Deliver medicine in a hospital"}
AI_ROUTES = [
    ("/api/questions", {"question": "What is AI?"}),
    ("/api/recommendations", NEED),
    (f"/api/recommendations/{'0' * 32}/requirements", {"needs": {"tags": ["medicine_delivery"]}}),
]


@pytest.mark.parametrize("role", ["PUBLIC", "ADMIN"])
@pytest.mark.parametrize(("path", "body"), AI_ROUTES)
def test_ai_routes_are_closed_until_the_user_agrees(client, db, role, path, body):
    user = sign_in(client, role, consent=False)
    response = user.post(path, json=body)
    assert response.status_code == 403 and response.json()["error"]["code"] == "consent_needed"
    assert db.query(QueryLog).count() == 0


def test_agreeing_is_saved_once_with_the_version_and_the_time(client, db):
    user = sign_in(client, "PUBLIC", consent=False)
    notice = user.get("/api/auth/me").json()["notice"]
    assert notice == consent.current_version() and notice.endswith("/90d")
    assert user.post("/api/auth/consent", json={"version": notice}).json()["notice"] is None
    saved = db.scalars(select(User).where(User.role == "public")).one()
    assert saved.consent_version == notice and saved.consent_at is not None
    # Not asked at the next login, and the other account is still asked.
    assert sign_in(client, "PUBLIC", consent=False).get("/api/auth/me").json()["notice"] is None
    assert sign_in(client, "ADMIN", consent=False).get("/api/auth/me").json()["notice"] == notice


@pytest.mark.parametrize("change", ["wording", "days"])
def test_a_changed_notice_is_shown_again(client, monkeypatch, change):
    user = sign_in(client, "PUBLIC")
    if change == "wording":
        monkeypatch.setattr(consent, "NOTICE", "2027-01-01")
    else:
        monkeypatch.setattr(get_settings(), "log_retention_days", 30)
    assert user.get("/api/auth/me").json()["notice"] == consent.current_version()
    assert user.post(*AI_ROUTES[0][:1], json=AI_ROUTES[0][1]).status_code == 403


def test_nobody_agrees_to_a_notice_they_have_not_seen(client):
    user = sign_in(client, "PUBLIC", consent=False)
    assert user.post("/api/auth/consent", json={"version": "older"}).status_code == 409
    client.cookies.clear()
    assert client.post("/api/auth/consent", json={"version": consent.current_version()}).status_code == 401


# The accounts in .env.example


def example() -> dict[str, str]:
    lines = (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    pairs = (line.split("#")[0].split("=", 1) for line in lines if line and not line.startswith("#"))
    return {name.strip().lower(): value.strip() for name, value in pairs}


def test_the_example_file_works_as_it_is_and_both_accounts_can_log_in(db):
    settings = Settings(_env_file=None, **example())
    assert settings.gemini_api_key is None  # the only thing to add
    seed_accounts(db, settings)
    admin = authenticate(db, settings.admin_email, settings.admin_password.get_secret_value())
    public = authenticate(db, settings.public_email, settings.public_password.get_secret_value())
    assert (admin.role, public.role) == ("admin", "public")
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for value in (settings.admin_email, settings.public_email, "ata-admin-2026", "ata-public-2026"):
        assert value in readme


def test_the_login_secret_is_new_at_each_start_unless_it_is_set(monkeypatch):
    monkeypatch.delenv("JWT_SECRET")
    first, second = (Settings(_env_file=None, **example()).jwt_secret.get_secret_value() for _ in range(2))
    assert first != second and len(first) == 64


@pytest.mark.parametrize("field", ["postgres_password", "admin_password", "public_password", "jwt_secret"])
def test_production_refuses_the_samples(field, monkeypatch):
    for name in ("APP_ENV", "JWT_SECRET", "POSTGRES_PASSWORD", "ADMIN_PASSWORD", "PUBLIC_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    own = dict.fromkeys(("postgres_password", "admin_password", "public_password", "jwt_secret"), "x" * 40)
    values = {**example(), **own, "app_env": "production"}
    assert Settings(_env_file=None, **values)
    with pytest.raises(ValueError, match=field.upper()):
        Settings(_env_file=None, **{**values, field: example()[field]})
    assert example()["admin_password"] in SAMPLES
