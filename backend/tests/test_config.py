import pytest
from app.core.config import Settings
from pydantic import ValidationError

from .conftest import require_test_database

URL = "postgresql+psycopg://user:s3cret@localhost/cherryproof"


def test_password_is_not_shown_when_settings_are_printed():
    settings = Settings(
        _env_file=None, database_url=URL, test_database_url=URL, jwt_secret="s3cret" * 6
    )
    assert "s3cret" not in repr(settings)


def test_database_url_is_required(monkeypatch):
    monkeypatch.delenv("CHERRYPROOF_DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("url", [None, "", URL])
def test_tests_refuse_a_database_that_is_not_a_test_one(url):
    with pytest.raises(RuntimeError):
        require_test_database(url)


@pytest.mark.parametrize("secret", ["", "too-short"])
def test_weak_signing_secret_is_refused(secret):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=URL, jwt_secret=secret)
