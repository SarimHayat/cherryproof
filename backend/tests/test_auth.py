import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.core.security import create_access_token, hash_token
from app.models import AuditLog, RefreshToken, Skill, User
from app.models.base import Base
from sqlalchemy import func, select
from talentmatch_nlp import samples

from .helpers import add_candidate, open_job, run, sign_in, upload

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


# Abuse


def test_new_accounts_from_one_address_are_limited(client):
    for number in range(20):
        register(client, email=f"user{number % 2}@example.com")  # failed attempts count too
    blocked = register(client, email="one-more@example.com")
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    assert login(client, email="user0@example.com").status_code == 200


def test_registration_can_be_closed(client, monkeypatch):
    register(client)
    monkeypatch.setattr(get_settings(), "allow_registration", False)
    refused = register(client, email="ben@example.com")
    assert (refused.status_code, refused.json()["detail"]) == (
        403,
        "New accounts are not accepted here.",
    )
    assert login(client).status_code == 200


# Account settings


def post(client, headers, path, **body):
    return client.post(f"/api/v1/auth/{path}", headers=headers, json=body)


def test_changing_the_name(client, ana):
    url = "/api/v1/auth/me"
    assert (
        client.patch(url, headers=ana, json={"full_name": " Ana Reis "}).json()["full_name"]
        == "Ana Reis"
    )
    assert client.get(url, headers=ana).json()["full_name"] == "Ana Reis"
    assert client.patch(url, headers=ana, json={"full_name": " "}).status_code == 422
    assert client.patch(url, json={"full_name": "Eve"}).status_code == 401


def test_changing_the_password_ends_other_sessions(client, ana):
    client.cookies.clear()
    other = {"Authorization": f"Bearer {login(client).json()['access_token']}"}
    ben = sign_in(client, "ben@example.com")
    new = "a much better password"
    changed = post(client, ana, "password", current_password=PASSWORD, new_password=new)
    assert changed.status_code == 204
    assert client.get("/api/v1/auth/me", headers=ana).status_code == 200
    assert client.get("/api/v1/auth/me", headers=other).status_code == 401
    assert client.get("/api/v1/auth/me", headers=ben).status_code == 200
    assert login(client).status_code == 401
    assert login(client, password=new).status_code == 200


def test_the_current_password_is_needed_for_serious_changes(client, ana):
    new = {"new_password": "a much better password"}
    assert post(client, ana, "password", current_password="wrong", **new).status_code == 403
    assert post(client, ana, "delete-account", password="wrong").status_code == 403
    assert post(client, {}, "delete-account", password=PASSWORD).status_code == 401
    short = post(client, ana, "password", current_password=PASSWORD, new_password="short")
    assert short.status_code == 422
    assert login(client).status_code == 200


def test_guessing_the_current_password_is_slowed_down(client, ana):
    for _ in range(10):
        assert post(client, ana, "delete-account", password="wrong").status_code == 403
    assert post(client, ana, "delete-account", password=PASSWORD).status_code == 429
    assert login(client).status_code == 200


def test_deleting_an_account_removes_everything_it_owns(client, db, ana, model, storage_dir):
    def rows():
        shared = {"skills", "skill_aliases", "audit_logs"}
        return {
            table.name: count
            for table in Base.metadata.sorted_tables
            if table.name not in shared
            and (count := db.scalar(select(func.count()).select_from(table)))
        }

    def files():
        return [path for path in storage_dir.rglob("*") if path.is_file()]

    ben = sign_in(client, "ben@example.com")
    add_candidate(client, db, ben, samples.nurse_docx(), "cv.docx")
    before, kept = rows(), files()

    person = add_candidate(client, db, ana, samples.analyst_pdf())
    upload(client, ana, ("scan.pdf", samples.scanned_pdf()))
    job = open_job(client, ana)
    url = f"/api/v1/jobs/{job['id']}/applicants"
    client.post(url, headers=ana, json={"candidate_ids": [person["id"]]})
    weights = {"skills": 100, "semantic": 0, "experience": 0, "tfidf": 0}
    client.put("/api/v1/settings/scoring", headers=ana, json=weights)
    run(client, ana, job)
    owned = {"jobs", "embeddings", "match_results", "scoring_settings", "applications"}
    assert owned <= rows().keys()
    assert len(files()) == 3

    assert post(client, ana, "delete-account", password=PASSWORD).status_code == 204
    db.expire_all()
    assert rows() == before | {"users": 1, "refresh_tokens": 1}  # only what belongs to Ben
    assert files() == kept
    assert client.get("/api/v1/auth/me", headers=ana).status_code == 401
    assert login(client).status_code == 401
    assert client.get("/api/v1/auth/me", headers=ben).status_code == 200
    # What happened stays on record, without saying who it was.
    log = db.scalars(select(AuditLog).where(AuditLog.action == "user.deleted")).one()
    assert log.user_id is None
    assert db.scalar(select(func.count()).select_from(Skill)) > 0
