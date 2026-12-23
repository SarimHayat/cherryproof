from pathlib import Path

from app.services import resumes
from app.worker.reader import read_document
from fastapi.testclient import TestClient

NO_OCR = Path("no-tesseract-here")


def sign_in(client: TestClient, email: str = "ana@example.com") -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct horse battery", "full_name": "Ana"},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def upload(client, headers, *files: tuple[str, bytes]) -> list[dict]:
    response = client.post(
        "/api/v1/resumes",
        headers=headers,
        files=[("files", (name, data, "application/octet-stream")) for name, data in files],
    )
    assert response.status_code == 202, response.text
    return response.json()


def process_all(db, read=lambda data: read_document(data, NO_OCR)) -> None:
    """Do what the background worker does, right now."""
    while resume_id := resumes.claim_next(db):
        resumes.process(db, resume_id, read)


def add_candidate(client, db, headers, data: bytes, name: str = "cv.pdf") -> dict:
    [result] = upload(client, headers, (name, data))
    process_all(db)
    resume = client.get(f"/api/v1/resumes/{result['resume']['id']}", headers=headers).json()
    assert resume["status"] == "processed", resume
    return client.get(f"/api/v1/candidates/{resume['candidate_id']}", headers=headers).json()
