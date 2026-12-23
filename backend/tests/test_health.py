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
