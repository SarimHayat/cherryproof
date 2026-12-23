"""Database connection and per-request sessions."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # pool_pre_ping replaces connections that died, for example after a database restart.
    return create_engine(
        get_settings().database_url, pool_pre_ping=True, connect_args={"connect_timeout": 5}
    )


def get_db() -> Iterator[Session]:
    """Give each request its own session and always close it."""
    with sessionmaker(get_engine())() as session:
        yield session
