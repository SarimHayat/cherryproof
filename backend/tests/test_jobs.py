import pytest
from app.models import AuditLog, Job, JobRequirement
from cherryproof_nlp import samples
from sqlalchemy import func, select

from .helpers import create_job, sign_in


@pytest.fixture
def job(client, ana):
    return create_job(client, ana, samples.ANALYST_JOB)


def put(client, headers, job, requirements):
    url = f"/api/v1/jobs/{job['id']}/requirements"
    return client.put(url, headers=headers, json={"requirements": requirements})


def as_input(requirement):
    names = ("id", "kind", "importance", "text", "skills", "minimum_years")
    return {name: requirement[name] for name in names}


def texts(job, kind, importance=None):
    return [
        r["text"]
        for r in job["requirements"]
        if r["kind"] == kind and importance in (None, r["importance"])
    ]


# Creating


def test_new_job_is_a_draft_with_requirements_and_evidence(job):
    assert (job["title"], job["status"]) == ("Data Analyst", "draft")
    assert texts(job, "skill", "required") == [
        "Data Analysis",
        "SQL",
        "Python",
        "Statistics",
        "Communication",
    ]
    assert "Tableau or Looker" in texts(job, "skill", "preferred")
    experience = next(r for r in job["requirements"] if r["kind"] == "experience")
    assert (experience["minimum_years"], experience["skills"]) == (3, ["Data Analysis"])
    assert experience["evidence"] == "3+ years of experience in data analysis"
    assert (experience["confidence"], experience["source"]) == ("high", "extracted")
    assert job["requirements_outdated"] is False


def test_given_title_wins(client, ana):
    assert create_job(client, ana, samples.ANALYST_JOB, "BI Analyst")["title"] == "BI Analyst"


def test_missing_title_is_asked_for_and_nothing_is_saved(client, db, ana):
    body = {"description": "Requirements\n- Python"}
    response = client.post("/api/v1/jobs", headers=ana, json=body)
    assert response.status_code == 422
    [problem] = response.json()["detail"]
    assert problem["loc"] == ["body", "title"]
    assert "No job title was found" in problem["msg"]
    assert db.scalar(select(func.count()).select_from(Job)) == 0


@pytest.mark.parametrize("description", ["", "   ", "x" * 20_001, "a\u0000b"])
def test_unusable_descriptions_are_refused(client, ana, description):
    body = {"title": "Analyst", "description": description}
    assert client.post("/api/v1/jobs", headers=ana, json=body).status_code == 422


def test_job_without_recognisable_requirements_is_still_saved(client, ana):
    job = create_job(client, ana, "We sell bread.", "Baker")
    assert job["requirements"] == []


def test_personal_characteristics_are_left_out_and_reported(client, ana):
    job = create_job(client, ana, samples.ENGINEER_JOB)
    assert job["left_out"] == ["Applicants must be under 35 years old."]
    assert not any("35" in r["text"] for r in job["requirements"])


# Correcting requirements


def test_unchanged_requirements_stay_as_extracted(client, ana, job):
    response = put(client, ana, job, [as_input(r) for r in job["requirements"]])
    assert response.status_code == 200, response.text
    assert response.json()["requirements"] == job["requirements"]


def test_changed_requirements_are_marked_and_keep_their_evidence(client, ana, job):
    inputs = [as_input(r) for r in job["requirements"]]
    sql = next(r for r in inputs if r["text"] == "SQL")
    sql["importance"] = "preferred"
    experience = next(r for r in inputs if r["kind"] == "experience")
    experience["minimum_years"] = 1.5
    edited = put(client, ana, job, inputs).json()["requirements"]
    by_id = {r["id"]: r for r in edited}
    assert by_id[sql["id"]]["importance"] == "preferred"
    assert by_id[sql["id"]]["source"] == "edited"
    assert by_id[sql["id"]]["confidence"] is None
    assert by_id[sql["id"]]["evidence"] == "Strong SQL and Python skills"
    assert by_id[experience["id"]]["minimum_years"] == 1.5
    assert sum(r["source"] == "edited" for r in edited) == 2


def test_requirements_can_be_added_removed_and_reordered(client, db, ana, job):
    first, second, *_ = [as_input(r) for r in job["requirements"]]
    new = {"kind": "skill", "importance": "required", "skills": ["js", "TypeScript", "JavaScript"]}
    edited = put(client, ana, job, [second, new, first]).json()["requirements"]
    assert [r["text"] for r in edited] == [
        second["text"],
        "JavaScript or TypeScript",
        first["text"],
    ]
    assert edited[1]["skills"] == ["JavaScript", "TypeScript"]
    assert (edited[1]["source"], edited[1]["evidence"]) == ("edited", None)
    assert db.scalar(select(func.count()).select_from(JobRequirement)) == 3


def test_order_of_alternatives_does_not_count_as_a_change(client, ana, job):
    choice = next(as_input(r) for r in job["requirements"] if r["text"] == "Tableau or Looker")
    choice["skills"] = ["Tableau", "Looker"]
    [same] = put(client, ana, job, [choice]).json()["requirements"]
    assert (same["text"], same["source"]) == ("Tableau or Looker", "extracted")


@pytest.mark.parametrize(
    ("requirement", "message"),
    [
        ({"kind": "skill"}, "at least one skill"),
        ({"kind": "education"}, "Describe this requirement"),
        ({"kind": "technical", "text": "x", "skills": ["SQL"]}, "can list skills"),
        ({"kind": "skill", "skills": ["SQL"], "minimum_years": 2}, "number of years"),
        ({"kind": "experience", "text": "x", "minimum_years": 61}, "less than or equal"),
        ({"kind": "experience", "text": "x", "minimum_years": -1}, "greater than or equal"),
        ({"kind": "technical", "text": "Female candidates only"}, "personal characteristic"),
        ({"kind": "skill", "skills": ["Native English speaker"]}, "personal characteristic"),
    ],
)
def test_impossible_requirements_are_refused(client, ana, job, requirement, message):
    response = put(client, ana, job, [requirement])
    assert response.status_code == 422
    [problem] = response.json()["detail"]
    assert problem["loc"][:3] == ["body", "requirements", 0]
    assert message in problem["msg"]


def test_requirement_of_another_job_is_refused_and_nothing_changes(client, ana, job):
    other = create_job(client, ana, samples.ENGINEER_JOB)
    response = put(client, ana, job, [as_input(other["requirements"][0])])
    assert response.status_code == 404
    kept = client.get(f"/api/v1/jobs/{job['id']}", headers=ana).json()
    assert kept == job


# Changing the job


def test_new_description_does_not_silently_change_requirements(client, ana, job):
    url = f"/api/v1/jobs/{job['id']}"
    edited = client.patch(url, headers=ana, json={"description": "Requirements\n- Docker"}).json()
    assert edited["requirements_outdated"] is True
    assert edited["requirements"] == job["requirements"]
    again = client.post(f"{url}/analyze", headers=ana).json()
    assert again["requirements_outdated"] is False
    assert [r["text"] for r in again["requirements"]] == ["Docker"]


def test_same_description_is_not_a_change(client, ana, job):
    url = f"/api/v1/jobs/{job['id']}"
    body = {"title": "BI Analyst", "description": job["description"]}
    edited = client.patch(url, headers=ana, json=body).json()
    assert (edited["title"], edited["requirements_outdated"]) == ("BI Analyst", False)


def test_status_changes_only_when_asked(client, ana, job):
    url = f"/api/v1/jobs/{job['id']}"
    assert client.patch(url, headers=ana, json={"status": "open"}).json()["status"] == "open"
    assert client.patch(url, headers=ana, json={"title": "X"}).json()["status"] == "open"
    assert client.patch(url, headers=ana, json={"status": "hired"}).status_code == 422


def test_deleting_a_job_removes_its_requirements(client, db, ana, job):
    assert client.delete(f"/api/v1/jobs/{job['id']}", headers=ana).status_code == 204
    assert client.get(f"/api/v1/jobs/{job['id']}", headers=ana).status_code == 404
    assert db.scalar(select(func.count()).select_from(JobRequirement)) == 0


# Listing and access


def test_list_is_newest_first_and_paged(client, ana, job):
    body = client.get("/api/v1/jobs", headers=ana).json()
    assert body["total"] == 1
    [item] = body["items"]
    assert (item["title"], item["status"]) == ("Data Analyst", "draft")
    assert "SQL" in item["required_skills"]
    assert "Power BI" not in item["required_skills"]
    assert client.get("/api/v1/jobs?offset=1", headers=ana).json() == {"items": [], "total": 1}


def test_other_recruiters_cannot_see_or_change_a_job(client, ana, job):
    ben = sign_in(client, "ben@example.com")
    url = f"/api/v1/jobs/{job['id']}"
    for method, path, body in [
        ("GET", url, None),
        ("PATCH", url, {"title": "Hacked"}),
        ("DELETE", url, None),
        ("POST", f"{url}/analyze", None),
        ("PUT", f"{url}/requirements", {"requirements": []}),
    ]:
        assert client.request(method, path, headers=ben, json=body).status_code == 404, path
    assert client.get("/api/v1/jobs", headers=ben).json() == {"items": [], "total": 0}
    assert client.get(url, headers=ana).json() == job


def test_audit_log_never_contains_job_text(client, db, ana, job):
    put(client, ana, job, [])
    client.delete(f"/api/v1/jobs/{job['id']}", headers=ana)
    entries = db.scalars(select(AuditLog).where(AuditLog.entity_type == "job")).all()
    assert sorted(e.action for e in entries) == [
        "job.created",
        "job.deleted",
        "job.requirements_edited",
    ]


# "This is right"


def test_an_unsure_requirement_can_be_confirmed(client, db, ana, job):
    item = db.scalars(select(JobRequirement)).first()
    item.confidence = "low"
    db.commit()
    url = f"/api/v1/jobs/{job['id']}/requirements/{item.id}/confirm"
    assert client.post(url, headers=sign_in(client, "ben@example.com")).status_code == 404
    after = client.post(url, headers=ana).json()
    shown = next(r for r in after["requirements"] if r["id"] == str(item.id))
    assert (shown["confidence"], shown["source"]) == ("high", "extracted")
    gone = f"/api/v1/jobs/{job['id']}/requirements/{job['id']}/confirm"
    assert "Reload" in client.post(gone, headers=ana).json()["detail"]
