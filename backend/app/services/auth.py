"""Accounts and sessions. Knows nothing about HTTP."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    AccessClaims,
    hash_password,
    hash_token,
    new_session_token,
    verify_password,
)
from app.models import AuditLog, RefreshToken, User


class EmailTakenError(Exception):
    pass


def _audit(db: Session, user: User, action: str) -> None:
    db.add(AuditLog(user_id=user.id, action=action, entity_type="user", entity_id=user.id))


def register(db: Session, email: str, password: str, full_name: str) -> User:
    user = User(email=email, password_hash=hash_password(password), full_name=full_name)
    db.add(user)
    try:
        # The database decides, so two simultaneous requests cannot both succeed.
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise EmailTakenError from error
    _audit(db, user, "user.registered")
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(password, user.password_hash if user else None):
        return None
    _audit(db, user, "user.logged_in")
    return user


def open_session(db: Session, user: User) -> tuple[RefreshToken, str]:
    """Start a session. The returned token is shown once and only its hash is kept."""
    now = datetime.now(UTC)
    db.execute(
        delete(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.expires_at <= now)
    )
    token = new_session_token()
    session = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=now + timedelta(days=get_settings().session_days),
    )
    db.add(session)
    db.commit()
    return session, token


def _active():
    return (RefreshToken.revoked_at.is_(None), RefreshToken.expires_at > datetime.now(UTC))


def find_session(db: Session, token: str) -> tuple[RefreshToken, User] | None:
    row = db.execute(
        select(RefreshToken, User)
        .join(User, User.id == RefreshToken.user_id)
        .where(RefreshToken.token_hash == hash_token(token), *_active())
    ).one_or_none()
    return row and (row[0], row[1])


def find_user(db: Session, claims: AccessClaims) -> User | None:
    """The user behind an access token, if that session has not ended since it was issued."""
    return db.scalar(
        select(User)
        .join(RefreshToken, RefreshToken.user_id == User.id)
        .where(User.id == claims.user_id, RefreshToken.id == claims.session_id, *_active())
    )


def close_session(db: Session, token: str) -> None:
    if found := find_session(db, token):
        session, user = found
        session.revoked_at = datetime.now(UTC)
        _audit(db, user, "user.logged_out")
        db.commit()
