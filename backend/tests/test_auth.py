import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.core.security import create_access_token, hash_token
from app.models import AuditLog, RefreshToken, User
from sqlalchemy import func, select

EMAIL, PASSWORD = "ana@example.com", "correct horse battery"
COOKIE = "talentmatch_session"


def register(client, email=EMAIL, password=PASSWORD, full_name="Ana Silva"):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def me(client, token):
    return client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})


# Registration


def test_register_signs_the_user_in(client):
    response = register(client, email="  Ana@Example.COM ", full_name="  Ana Silva ")
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == EMAIL
    assert body["user"]["full_name"] == "Ana Silva"
    assert me(client, body["access_token"]).json() == body["user"]


def test_password_is_stored_only_as_an_argon2_hash(client, db):
    response = register(client)
    stored = db.scalar(select(User)).password_hash
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored
    assert "password" not in response.text


def test_same_email_in_another_case_is_a_conflict(client):
    register(client)
    response = register(client, email="ANA@example.com")
    assert response.status_code == 409
    assert response.json() == {"detail": "An account with this email already exists."}


@pytest.mark.parametrize(
    "values",
    [
        {"email": "not-an-email"},
        {"password": "elevenchars"},
        {"password": "x" * 129},
        {"full_name": "   "},
        {"full_name": "x" * 201},
        {"full_name": "Ana\u0000"},
    ],
)
def test_invalid_registration_is_rejected(client, db, values):
    assert register(client, **values).status_code == 422
    assert db.scalar(select(func.count()).select_from(User)) == 0


def test_validation_errors_never_repeat_the_password(client):
    response = register(client, password="hunter2")
    assert response.status_code == 422
    assert "hunter2" not in response.text
    assert response.json()["detail"][0]["loc"] == ["body", "password"]


@pytest.mark.parametrize("name", ["李小龙", "O'Brien-Łukasz", "José"])
def test_real_world_names_are_accepted(client, name):
    assert register(client, full_name=name).json()["user"]["full_name"] == name


# Login


def test_login_ignores_email_case(client):
    register(client)
    assert login(client, email="ANA@EXAMPLE.COM").status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(client):
    register(client)
    wrong, unknown = login(client, password="wrong"), login(client, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Incorrect email or password."}


def test_repeated_failures_are_slowed_down(client):
    register(client)
    for _ in range(10):
        assert login(client, password="wrong").status_code == 401
    blocked = login(client)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    # Someone else signing in from the same office is unaffected.
    register(client, email="ben@example.com")
    assert login(client, email="ben@example.com").status_code == 200


def test_successful_login_clears_earlier_failures(client):
    register(client)
    for _ in range(3):
        for _ in range(9):
            login(client, password="wrong")
        assert login(client).status_code == 200


def test_rate_limiter_forgets_after_the_window():
    now = [0.0]
    limiter = RateLimiter(window_seconds=60, clock=lambda: now[0])
    limiter.record("k")
    limiter.record("k")
    assert limiter.retry_after("k", limit=2) == 60
    assert limiter.retry_after("k", limit=3) == 0
    now[0] = 61
    assert limiter.retry_after("k", limit=2) == 0


# Access tokens


def test_missing_or_broken_tokens_are_rejected(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    response = me(client, "garbage")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_expired_token_is_rejected(client, db):
    register(client)
    session = db.scalar(select(RefreshToken))
    token = create_access_token(session.user_id, session.id, timedelta(seconds=-1))
    assert me(client, token).status_code == 401


@pytest.mark.parametrize("algorithm", ["none", "HS256"])
def test_forged_token_is_rejected(client, db, algorithm):
    register(client)
    session = db.scalar(select(RefreshToken))
    claims = {
        "sub": str(session.user_id),
        "sid": str(session.id),
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    key = "" if algorithm == "none" else "a-different-secret-of-sufficient-length"
    assert me(client, jwt.encode(claims, key, algorithm)).status_code == 401


@pytest.mark.parametrize("missing", ["sub", "sid", "exp"])
def test_correctly_signed_but_incomplete_token_is_rejected(client, db, missing):
    register(client)
    session = db.scalar(select(RefreshToken))
    claims = {
        "sub": str(session.user_id),
        "sid": str(session.id),
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    del claims[missing]
    secret = get_settings().jwt_secret.get_secret_value()
    assert me(client, jwt.encode(claims, secret, "HS256")).status_code == 401


def test_token_cannot_be_used_with_another_users_session(client, db):
    register(client)
    session = db.scalar(select(RefreshToken))
    assert me(client, create_access_token(uuid.uuid4(), session.id)).status_code == 401


# Sessions


def test_session_cookie_is_hidden_from_javascript_and_other_sites(client):
    cookie = register(client).headers["set-cookie"].lower()
    for flag in ("httponly", "samesite=strict", "path=/api/v1/auth"):
        assert flag in cookie


def test_cookie_is_https_only_in_production(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert "secure" in register(client).headers["set-cookie"].lower()


def test_only_a_hash_of_the_session_token_is_stored(client, db):
    register(client)
    token = client.cookies[COOKIE]
    assert db.scalar(select(RefreshToken)).token_hash == hash_token(token) != token


def test_refresh_gives_a_new_working_access_token(client):
    register(client)
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert me(client, response.json()["access_token"]).status_code == 200


def test_refresh_without_a_valid_session_is_rejected(client, db):
    assert client.post("/api/v1/auth/refresh").status_code == 401
    register(client)
    db.scalar(select(RefreshToken)).expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.flush()
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_logout_ends_the_session_immediately(client):
    token = register(client).json()["access_token"]
    stolen_cookie = client.cookies[COOKIE]
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert COOKIE not in client.cookies
    # Neither the old access token nor a copied cookie works any more.
    assert me(client, token).status_code == 401
    client.cookies.set(COOKIE, stolen_cookie)
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_logout_leaves_other_devices_signed_in(client):
    register(client)
    client.cookies.clear()
    other_device = login(client).json()["access_token"]
    client.cookies.clear()
    login(client)
    client.post("/api/v1/auth/logout")
    assert me(client, other_device).status_code == 200


def test_logout_without_a_session_is_harmless(client):
    assert client.post("/api/v1/auth/logout").status_code == 204


def test_account_events_are_audited(client, db):
    register(client)
    client.post("/api/v1/auth/logout")
    login(client)
    assert set(db.scalars(select(AuditLog.action))) == {
        "user.registered",
        "user.logged_out",
        "user.logged_in",
    }
