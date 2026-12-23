"""Accounts and sessions. Knows nothing about HTTP."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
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
from app.models import RefreshToken, Resume, User
from app.services import audit, storage


class EmailTakenError(Exception):
    pass


def register(db: Session, email: str, password: str, full_name: str) -> User:
    user = User(email=email, password_hash=hash_password(password), full_name=full_name)
    db.add(user)
    try:
        # The database decides, so two simultaneous requests cannot both succeed.
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise EmailTakenError from error
    audit.record(db, user.id, "user.registered", user.id)
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(password, user.password_hash if user else None):
        return None
    audit.record(db, user.id, "user.logged_in", user.id)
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
        audit.record(db, user.id, "user.logged_out", user.id)
        db.commit()


def rename(db: Session, user: User, full_name: str) -> None:
    user.full_name = full_name
    audit.record(db, user.id, "user.renamed", user.id)
    db.commit()


def change_password(db: Session, user: User, password: str, session_id: uuid.UUID) -> None:
    """Also ends every other session, in case someone else knew the old password."""
    user.password_hash = hash_password(password)
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.id != session_id, *_active())
        .values(revoked_at=datetime.now(UTC))
    )
    audit.record(db, user.id, "user.password_changed", user.id)
    db.commit()


def delete_account(db: Session, user: User) -> None:
    """Remove the account with all its jobs, candidates, scores and files. There is no way back."""
    user_id = user.id
    # Uploads that arrive at this moment wait here and then fail, so no file is left behind.
    db.execute(select(User.id).where(User.id == user_id).with_for_update())
    keys = db.scalars(select(Resume.storage_key).where(Resume.owner_id == user_id)).all()
    audit.record(db, user_id, "user.deleted", user_id)
    db.flush()
    db.execute(delete(User).where(User.id == user_id))  # the database removes everything it owns
    db.commit()
    for key in keys:
        storage.delete(key)
