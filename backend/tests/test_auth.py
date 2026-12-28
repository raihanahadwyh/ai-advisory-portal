from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.core.security import SESSION_COOKIE
from app.services.consent import current_version

LOGIN = "/api/auth/login"
VALID = {"email": "admin@test.example", "password": "admin-test-password"}


def test_both_roles_can_sign_in(client):
    for role in ("admin", "public"):
        email = "admin@test.example" if role == "admin" else "user@test.example"
        response = client.post(LOGIN, json={"email": email.upper(), "password": f"{role}-test-password"})
        assert response.json() == {"email": email, "role": role, "notice": current_version()}
        assert client.get("/api/auth/me").json()["role"] == role


def test_cookie_is_protected(client):
    cookie = client.post(LOGIN, json=VALID).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_wrong_password_and_unknown_user_look_the_same(client):
    wrong = client.post(LOGIN, json={**VALID, "password": "nope"})
    unknown = client.post(LOGIN, json={"email": "nobody@test.example", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_repeated_failures_are_blocked(client):
    for _ in range(5):
        assert client.post(LOGIN, json={**VALID, "password": "nope"}).status_code == 401
    assert client.post(LOGIN, json=VALID).status_code == 429


def _token(secret, **claims):
    return jwt.encode({"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1), **claims}, secret, "HS256")


def test_expired_forged_and_missing_sessions_are_rejected(client):
    secret = get_settings().jwt_secret.get_secret_value()
    expired = _token(secret, exp=datetime.now(UTC) - timedelta(seconds=1))
    forged = _token("another-secret-0123456789-0123456789")
    unsigned = jwt.encode({"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}, None, "none")
    for token in (expired, forged, unsigned, "garbage", ""):
        client.cookies.clear()
        client.cookies.set(SESSION_COOKIE, token)
        assert client.get("/api/auth/me").status_code == 401


def test_logout(admin):
    assert admin.post("/api/auth/logout").status_code == 204
    assert admin.get("/api/auth/me").status_code == 401


def test_role_change_applies_to_an_existing_session(admin, db):
    assert admin.get("/api/documents").status_code == 200
    db.execute(text("UPDATE users SET role = 'public' WHERE email = 'admin@test.example'"))
    db.commit()
    assert admin.get("/api/documents").status_code == 403


def test_passwords_are_hashed(client, db):
    hashes = db.scalars(text("SELECT password_hash FROM users")).all()
    assert len(hashes) == 2 and all(h.startswith("$argon2id$") for h in hashes)


def test_validation_errors_do_not_repeat_the_password(client):
    response = client.post(LOGIN, json={"password": "my-secret-password" * 20})
    assert response.status_code == 422 and "my-secret" not in response.text


@pytest.mark.parametrize(
    "change",
    [
        {"jwt_secret": "change-me", "app_env": "production"},
        {"jwt_secret": "short"},
        {"admin_password": "change-me"},
        {"public_password": "short"},
    ],
)
def test_weak_configuration_is_refused(change):
    with pytest.raises(ValueError) as caught:
        Settings(**change)
    assert "test-password" not in str(caught.value) and "input_value" not in str(caught.value)
