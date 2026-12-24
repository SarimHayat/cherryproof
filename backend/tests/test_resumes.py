import uuid

import pytest
from app.core.config import get_settings
from app.models import AuditLog, Candidate, Resume, ResumeStatus
from app.services import resumes
from app.worker import reader
from app.worker.reader import DocumentReader, read_document
from cherryproof_nlp import samples
from cherryproof_nlp.extraction.tagging import Span
from sqlalchemy import func, select

from .helpers import add_candidate, process_all, sign_in, upload


def get(client, headers, resume_id):
    return client.get(f"/api/v1/resumes/{resume_id}", headers=headers).json()


# Uploading


def test_upload_is_stored_and_queued(client, db, ana, storage_dir):
    data = samples.analyst_pdf()
    [result] = upload(client, ana, ("Priya CV.pdf", data))
    assert result["problem"] is None
    assert result["resume"]["status"] == "uploaded"
    assert result["resume"]["original_filename"] == "Priya CV.pdf"
    [stored] = [path for path in storage_dir.rglob("*") if path.is_file()]
    assert stored.read_bytes() == data
    assert "Priya" not in str(stored.relative_to(storage_dir))


def test_one_bad_file_does_not_stop_the_others(client, ana):
    results = upload(
        client,
        ana,
        ("empty.pdf", b""),
        ("notes.pdf", b"plain text pretending to be a pdf"),
        ("good.docx", samples.nurse_docx()),
    )
    assert [r["problem"] and r["problem"]["code"] for r in results] == [
        "empty_file",
        "unsupported_format",
        None,
    ]


def test_one_account_cannot_fill_the_disk(client, ana, monkeypatch, storage_dir):
    monkeypatch.setattr(get_settings(), "max_storage_mb_per_account", 1)
    big = samples.analyst_pdf() + b"\0" * 700_000
    [first] = upload(client, ana, ("a.pdf", big))
    [second] = upload(client, ana, ("b.pdf", big + b"\0"))
    assert first["problem"] is None
    assert second["problem"]["code"] == "storage_full"
    assert len([path for path in storage_dir.rglob("*") if path.is_file()]) == 1
    [other] = upload(client, sign_in(client, "ben@example.com"), ("a.pdf", big))
    assert other["problem"] is None


def test_same_file_again_points_to_the_first_one(client, ana):
    data = samples.analyst_pdf()
    first, second = upload(client, ana, ("a.pdf", data), ("renamed.pdf", data))
    assert second["problem"]["code"] == "duplicate"
    assert second["problem"]["existing_resume_id"] == first["resume"]["id"]


def test_another_recruiter_can_upload_the_same_file(client, ana):
    data = samples.analyst_pdf()
    upload(client, ana, ("a.pdf", data))
    [result] = upload(client, sign_in(client, "ben@example.com"), ("a.pdf", data))
    assert result["problem"] is None


def test_file_size_limit(client, ana, monkeypatch, storage_dir):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    [result] = upload(client, ana, ("big.pdf", b"%PDF-" + b"0" * 1024 * 1024))
    assert result["problem"] == {
        "code": "too_large",
        "message": "This file is larger than 1 MB.",
        "existing_resume_id": None,
    }
    assert not storage_dir.exists()


def test_too_many_files_are_refused(client, ana):
    files = [("files", (f"{n}.pdf", b"x")) for n in range(21)]
    response = client.post("/api/v1/resumes", headers=ana, files=files)
    assert response.status_code == 400
    assert response.json()["detail"] == "Upload at most 20 files at a time."


def test_oversized_request_is_refused_before_sign_in_is_checked(client):
    huge = {"Content-Length": str(300 * 1024 * 1024)}
    assert client.post("/api/v1/resumes", headers=huge, content=b"x").status_code == 413

    def chunks():
        yield b"x"

    assert client.post("/api/v1/resumes", content=chunks()).status_code == 411


@pytest.mark.parametrize(
    ("name", "cleaned"),
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\me\\cv.pdf", "cv.pdf"),
        ("cv\u202efdp.exe\n.pdf", "cvfdp.exe.pdf"),
        ("", "resume"),
        (None, "resume"),
        ("李小龙.pdf", "李小龙.pdf"),
    ],
)
def test_filenames_are_cleaned(name, cleaned):
    assert resumes.clean_filename(name) == cleaned


# Processing


@pytest.mark.parametrize(
    ("build", "name", "jobs", "skill"),
    [
        (samples.analyst_pdf, "Priya Nair", 2, "Power BI"),
        (samples.engineer_pdf, "Tomas Herrera", 2, "TypeScript"),
        (samples.nurse_docx, "Grace Okafor", 2, "Patient Care"),
    ],
)
def test_resume_becomes_a_candidate(client, db, ana, build, name, jobs, skill):
    candidate = add_candidate(client, db, ana, build())
    assert candidate["full_name"] == name
    assert len(candidate["work_experience"]) == jobs
    assert skill in [item["name"] for item in candidate["skills"]]


@pytest.mark.parametrize(
    ("data", "status", "code"),
    [
        (b"%PDF-1.7 broken", "failed", "corrupted"),
        (samples.scanned_pdf(), "needs_ocr", "needs_ocr"),
    ],
)
def test_unreadable_resume_creates_no_candidate(client, db, ana, data, status, code):
    [result] = upload(client, ana, ("cv.pdf", data))
    process_all(db)
    resume = get(client, ana, result["resume"]["id"])
    assert (resume["status"], resume["error_code"]) == (status, code)
    assert resume["error_message"]
    assert db.scalar(select(func.count()).select_from(Candidate)) == 0


def test_failed_resume_can_be_tried_again(client, db, ana):
    [result] = upload(client, ana, ("cv.pdf", samples.analyst_pdf()))
    url = f"/api/v1/resumes/{result['resume']['id']}"

    def broken(data):
        raise RuntimeError("unexpected")

    process_all(db, broken)
    assert get(client, ana, result["resume"]["id"])["error_code"] == "internal_error"
    assert client.post(f"{url}/reprocess", headers=ana).json()["status"] == "uploaded"
    process_all(db)
    assert client.get(url, headers=ana).json()["status"] == "processed"
    # Reading it again would overwrite the recruiter's corrections.
    assert client.post(f"{url}/reprocess", headers=ana).status_code == 409


def test_missing_stored_file_is_reported(client, db, ana, storage_dir):
    [result] = upload(client, ana, ("cv.pdf", samples.analyst_pdf()))
    for path in storage_dir.rglob("*"):
        if path.is_file():
            path.unlink()
    process_all(db)
    assert get(client, ana, result["resume"]["id"])["error_code"] == "file_missing"
    response = client.get(f"/api/v1/resumes/{result['resume']['id']}/file", headers=ana)
    assert response.status_code == 404


def test_resume_deleted_while_being_read_leaves_no_candidate(client, db, ana):
    [result] = upload(client, ana, ("cv.pdf", samples.analyst_pdf()))

    def delete_then_read(data):
        url = f"/api/v1/resumes/{result['resume']['id']}"
        assert client.delete(url, headers=ana).status_code == 204
        return read_document(data, get_settings().tessdata_dir)

    process_all(db, delete_then_read)
    assert db.scalar(select(func.count()).select_from(Candidate)) == 0


def test_interrupted_work_resumes_but_not_forever(client, db, ana):
    upload(client, ana, ("cv.pdf", samples.analyst_pdf()))
    for _ in range(resumes.MAX_ATTEMPTS):
        assert resumes.claim_next(db)  # the program stops here each time
        resumes.recover_interrupted(db)
    resume = db.scalar(select(Resume).execution_options(populate_existing=True))
    assert (resume.status, resume.error_code) == (ResumeStatus.FAILED, "crashed")
    assert resumes.claim_next(db) is None


def test_resumes_are_read_with_the_rules_when_our_model_is_missing(tmp_path):
    data = samples.analyst_pdf()
    assert read_document(data, tmp_path, tmp_path / "no-model") == read_document(data, tmp_path)


def test_resumes_are_read_with_our_model_when_it_is_there(tmp_path, monkeypatch):
    class Tagger:
        def __init__(self, folder):
            assert folder == tmp_path

        def tag(self, texts):
            return [[Span(0, 6, "degree")] for _ in texts]

    (tmp_path / "model.safetensors").touch()
    monkeypatch.setattr(reader, "NeuralTagger", Tagger)
    reader._tagger.cache_clear()
    _, profile = read_document(samples.analyst_pdf(), tmp_path, tmp_path)
    reader._tagger.cache_clear()
    assert profile.education[0].degree == "BSc in"


def test_reader_survives_documents_that_hang_or_crash():
    # eval(source, names) has the same shape as read_document(data, folder).
    reader = DocumentReader({}, timeout_seconds=20, task=eval)
    try:
        assert reader("1 + 1") == 2
        reader._timeout = 1
        for hostile in ("__import__('time').sleep(60)", "__import__('os')._exit(1)"):
            with pytest.raises(resumes.ReadTimeoutError):
                reader(hostile)
        reader._timeout = 20
        assert reader("2 + 2") == 4
    finally:
        reader.close()


def test_reader_leaves_ctrl_c_to_the_server():
    # Ctrl+C reaches every process in the terminal. A helper that dies from it can keep a lock
    # the server then waits for.
    reader = DocumentReader({}, timeout_seconds=20, task=eval)
    ignored = "__import__('signal').getsignal(getattr(__import__('signal'), {!r}, 2)).name"
    try:
        for name in ("SIGINT", "SIGBREAK"):
            assert reader(ignored.format(name)) == "SIG_IGN"
    finally:
        reader.close()


# Files and access


def test_original_file_can_be_downloaded(client, ana):
    data = samples.analyst_pdf()
    [result] = upload(client, ana, ("Priya CV.pdf", data))
    response = client.get(f"/api/v1/resumes/{result['resume']['id']}/file", headers=ana)
    assert response.content == data
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("attachment")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in response.headers["cache-control"]


def test_preview_shows_the_text_and_a_picture_of_each_page(client, db, ana):
    resume_id = add_candidate(client, db, ana, samples.analyst_pdf())["resumes"][0]["id"]
    assert "Senior Data Analyst" in get(client, ana, resume_id)["extracted_text"]
    page = client.get(f"/api/v1/resumes/{resume_id}/pages/1", headers=ana)
    assert page.headers["content-type"] == "image/png"
    assert "no-store" in page.headers["cache-control"]
    assert page.content.startswith(b"\x89PNG")
    for number, status in ((2, 404), (0, 422)):
        response = client.get(f"/api/v1/resumes/{resume_id}/pages/{number}", headers=ana)
        assert response.status_code == status


def test_preview_problems_are_explained(client, db, ana):
    word = add_candidate(client, db, ana, samples.nurse_docx(), "cv.docx")["resumes"][0]["id"]
    broken = upload(client, ana, ("cv.pdf", b"%PDF-1.7 not really"))[0]["resume"]["id"]
    for resume_id, problem in ((word, "Only PDF files"), (broken, "damaged")):
        response = client.get(f"/api/v1/resumes/{resume_id}/pages/1", headers=ana)
        assert response.status_code == 404
        assert problem in response.json()["detail"]

    class Stuck:
        def run(self, *_):
            raise resumes.ReadTimeoutError

        def close(self):
            pass

    client.app.state.page_drawer = Stuck()
    pdf = upload(client, ana, ("ok.pdf", samples.analyst_pdf()))[0]["resume"]["id"]
    assert client.get(f"/api/v1/resumes/{pdf}/pages/1", headers=ana).status_code == 503


def test_other_recruiters_cannot_see_or_change_anything(client, db, ana):
    candidate = add_candidate(client, db, ana, samples.analyst_pdf())
    resume_id = candidate["resumes"][0]["id"]
    ben = sign_in(client, "ben@example.com")
    for method, path in [
        ("GET", f"/resumes/{resume_id}"),
        ("GET", f"/resumes/{resume_id}/file"),
        ("GET", f"/resumes/{resume_id}/pages/1"),
        ("POST", f"/resumes/{resume_id}/reprocess"),
        ("DELETE", f"/resumes/{resume_id}"),
        ("GET", f"/candidates/{candidate['id']}"),
        ("PATCH", f"/candidates/{candidate['id']}"),
        ("DELETE", f"/candidates/{candidate['id']}"),
    ]:
        body = {"full_name": "Hacked"} if method == "PATCH" else None
        response = client.request(method, f"/api/v1{path}", headers=ben, json=body)
        assert response.status_code == 404, f"{method} {path}"
        unknown = path.replace(resume_id, str(uuid.uuid4())).replace(
            candidate["id"], str(uuid.uuid4())
        )
        same = client.request(method, f"/api/v1{unknown}", headers=ben, json=body)
        assert same.json() == response.json()
    for path in ("/resumes", "/candidates"):
        assert client.get(f"/api/v1{path}", headers=ben).json()["total"] == 0
    kept = client.get(f"/api/v1/candidates/{candidate['id']}", headers=ana).json()
    assert kept["full_name"] == "Priya Nair"


def test_resume_of_a_candidate_cannot_be_deleted_alone(client, db, ana):
    candidate = add_candidate(client, db, ana, samples.analyst_pdf())
    url = f"/api/v1/resumes/{candidate['resumes'][0]['id']}"
    assert client.delete(url, headers=ana).status_code == 409


def test_failed_upload_can_be_deleted_and_uploaded_again(client, db, ana, storage_dir):
    [result] = upload(client, ana, ("cv.pdf", b"%PDF-1.7 broken"))
    process_all(db)
    url = f"/api/v1/resumes/{result['resume']['id']}"
    assert client.delete(url, headers=ana).status_code == 204
    assert not [path for path in storage_dir.rglob("*") if path.is_file()]
    [again] = upload(client, ana, ("cv.pdf", b"%PDF-1.7 broken"))
    assert again["problem"] is None


def test_audit_log_holds_no_personal_details(client, db, ana):
    add_candidate(client, db, ana, samples.analyst_pdf(), "Priya Nair CV.pdf")
    rows = db.scalars(select(AuditLog)).all()
    assert "resume.uploaded" in {row.action for row in rows}
    assert "Priya" not in str([vars(row) for row in rows])
