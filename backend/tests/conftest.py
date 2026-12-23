"""Shared fixtures. Tests run on real PostgreSQL, in a database used for nothing else."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import REPO_ROOT, get_settings
from app.core.database import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session


def require_test_database(url: str | None) -> str:
    """Tests erase their database, so refuse any that is not clearly a test one."""
    if not url or not (make_url(url).database or "").endswith("_test"):
        raise RuntimeError("TALENTMATCH_TEST_DATABASE_URL must name a database ending in _test")
    return url


def alembic_config(connection) -> Config:
    config = Config(REPO_ROOT / "backend" / "alembic.ini")
    config.attributes["connection"] = connection
    return config


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    engine = create_engine(require_test_database(get_settings().test_database_url))
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        command.upgrade(alembic_config(connection), "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """A session whose changes are undone after each test."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        yield client
