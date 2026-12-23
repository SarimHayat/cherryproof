import pytest
from app.core.config import get_settings
from app.core.database import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def test_health_is_ok_when_the_database_answers(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_reports_503_without_leaking_details(caplog):
    # Port 1 has no database, so this is a real connection failure.
    engine = create_engine(
        "postgresql+psycopg://user:s3cret@127.0.0.1:1/x", connect_args={"connect_timeout": 2}
    )
    app = create_app()
    app.dependency_overrides[get_db] = lambda: Session(engine)
    response = TestClient(app).get("/api/v1/health")
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}
    assert "s3cret" not in response.text + caplog.text


def test_answers_are_not_kept_by_the_browser(client):
    for path in ("/api/v1/health", "/api/v1/candidates", "/nothing-here"):
        headers = client.get(path).headers
        assert headers["Cache-Control"] == "no-store"
        assert headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize(("environment", "status"), [("development", 200), ("production", 404)])
def test_pages_with_outside_scripts_are_off_in_production(monkeypatch, environment, status):
    monkeypatch.setattr(get_settings(), "environment", environment)
    client = TestClient(create_app())  # not started, so no background worker runs
    assert client.get("/docs").status_code == client.get("/redoc").status_code == status
    assert client.get("/openapi.json").status_code == 200
