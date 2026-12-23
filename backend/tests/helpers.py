import hashlib
from pathlib import Path

import numpy as np
from app.services import resumes
from app.worker.reader import read_document
from fastapi.testclient import TestClient
from talentmatch_nlp import samples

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


def create_job(client, headers, description, title=None):
    body = {"description": description} | ({"title": title} if title else {})
    response = client.post("/api/v1/jobs", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def open_job(client, headers, description=samples.ANALYST_JOB) -> dict:
    job = create_job(client, headers, description)
    client.patch(f"/api/v1/jobs/{job['id']}", headers=headers, json={"status": "open"})
    return job


def run(client, headers, job, status=200) -> dict:
    """Score everyone against a job."""
    response = client.post(f"/api/v1/jobs/{job['id']}/matches", headers=headers)
    assert response.status_code == status, response.text
    return response.json()


def ranking(client, headers, job, **params) -> dict:
    url = f"/api/v1/jobs/{job['id']}/matches"
    return client.get(url, headers=headers, params=params).json()


class FakeModel:
    """Gives every text its own fixed vector, and remembers what it was asked for."""

    def __init__(self):
        self.texts = []

    def load(self):
        pass

    def encode(self, texts):
        self.texts += texts
        vectors = []
        for text in texts:
            seed = int.from_bytes(hashlib.sha256(text.encode()).digest()[:4])
            vector = np.random.default_rng(seed).normal(size=64).astype(np.float32)
            vectors.append(vector / np.linalg.norm(vector))
        return vectors
