"""Shared fixtures. Tests run on real PostgreSQL, in a database used for nothing else."""

import os
from collections.abc import Iterator

# Set before the app loads, so tests never start the background worker on real data.
os.environ["TALENTMATCH_ENVIRONMENT"] = "test"

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import REPO_ROOT, get_settings
from app.core.database import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session
from talentmatch_nlp import samples

from .helpers import FakeModel, add_candidate, open_job, sign_in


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


@pytest.fixture(autouse=True)
def storage_dir(tmp_path, monkeypatch):
    """Keep uploaded files in a folder that belongs to one test."""
    monkeypatch.setattr(get_settings(), "storage_dir", tmp_path / "storage")
    return tmp_path / "storage"


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.state.question_model = None  # even when .env names one
    with TestClient(app) as client:
        yield client


@pytest.fixture
def ana(client) -> dict[str, str]:
    """A signed-in recruiter."""
    return sign_in(client)


@pytest.fixture
def model(client) -> FakeModel:
    """Replaces the language model, so that most tests are fast and always give the same score."""
    client.app.state.language_model = FakeModel()
    return client.app.state.language_model


@pytest.fixture
def job(client, ana):
    return open_job(client, ana)


@pytest.fixture
def people(client, db, ana):
    return {
        "priya": add_candidate(client, db, ana, samples.analyst_pdf()),
        "grace": add_candidate(client, db, ana, samples.nurse_docx(), "cv.docx"),
    }
