"""Password hashing and tokens."""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

ALGORITHM = "HS256"
_hasher = PasswordHash.recommended()  # Argon2id


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID


def hash_password(password: str) -> str:
    return _hasher.hash(password)


@lru_cache
def _unused_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe())


def verify_password(password: str, password_hash: str | None) -> bool:
    """Check a password. Pass None when the account does not exist.

    The same slow work happens either way, so response time does not reveal who has an account.
    """
    matches = _hasher.verify(password, password_hash or _unused_hash())
    return matches and password_hash is not None


def create_access_token(
    user_id: uuid.UUID, session_id: uuid.UUID, lifetime: timedelta | None = None
) -> str:
    settings = get_settings()
    if lifetime is None:
        lifetime = timedelta(minutes=settings.access_token_minutes)
    claims = {"sub": str(user_id), "sid": str(session_id), "exp": datetime.now(UTC) + lifetime}
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), ALGORITHM)


def read_access_token(token: str) -> AccessClaims | None:
    """Return who the token belongs to, or None if it is expired, altered or incomplete."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],  # never trust the algorithm named inside the token
            options={"require": ["exp", "sub", "sid"]},
        )
        return AccessClaims(uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"]))
    except (jwt.InvalidTokenError, ValueError, AttributeError):
        return None


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 is enough here: unlike a password, a random token cannot be guessed."""
    return hashlib.sha256(token.encode()).hexdigest()
