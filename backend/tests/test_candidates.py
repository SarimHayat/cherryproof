import pytest
from app.models import Candidate, CandidateSkill, Education, Resume, Skill, WorkExperience
from app.schemas.dates import precision_of, to_date, to_partial
from cherryproof_nlp import samples
from sqlalchemy import func, select

from .helpers import add_candidate, sign_in


@pytest.fixture
def candidate(client, db, ana):
    return add_candidate(client, db, ana, samples.analyst_pdf())


def edit(client, headers, candidate, **changes):
    return client.patch(f"/api/v1/candidates/{candidate['id']}", headers=headers, json=changes)


def as_input(item, *names):
    return {name: item[name] for name in ("id", "start", "end", *names)}


def job_input(job, **changes):
    return as_input(job, "title", "company", "is_current", "description") | changes


# Reading


def test_profile_shows_where_each_detail_came_from(candidate):
    assert candidate["field_evidence"]["location"] == {
        "evidence": "Leeds, United Kingdom | priya.nair@example.com | +44 7700 900123",
        "confidence": "medium",
        "source": "extracted",
    }
    python = next(item for item in candidate["skills"] if item["name"] == "Python")
    assert python["evidence"].startswith("Built Python and pandas pipelines")


def test_jobs_are_newest_first_with_durations(candidate):
    current, earlier = candidate["work_experience"]
    assert (current["title"], current["start"], current["end"]) == (
        "Senior Data Analyst",
        "2021-03",
        None,
    )
    assert (earlier["start"], earlier["end"], earlier["months"]) == ("2018-06", "2021-02", 33)
    # The two jobs follow each other without a gap or an overlap.
    assert candidate["total_months"] == current["months"] + 33
    assert candidate["total_is_approximate"] is False


def test_year_only_dates_are_marked_approximate(client, db, ana):
    engineer = add_candidate(client, db, ana, samples.engineer_pdf())
    assert engineer["total_is_approximate"] is True
    assert engineer["total_months"] == 84
    assert engineer["work_experience"][0]["start"] == "2019"
    [listed] = client.get("/api/v1/candidates", headers=ana).json()["items"]
    assert (listed["total_months"], listed["total_is_approximate"]) == (84, True)


def test_list_shows_a_summary(client, ana, candidate):
    body = client.get("/api/v1/candidates", headers=ana).json()
    assert body["total"] == 1
    [item] = body["items"]
    assert (item["full_name"], item["latest_title"]) == ("Priya Nair", "Senior Data Analyst")
    page = client.get("/api/v1/candidates?offset=1", headers=ana).json()
    assert (page["items"], page["total"]) == ([], 1)


def test_second_resume_of_the_same_person_is_pointed_out(client, db, ana, candidate):
    # A trailing comment makes the file different without changing its text.
    other = add_candidate(client, db, ana, samples.analyst_pdf() + b"\n% v2")
    assert [item["id"] for item in other["same_email"]] == [candidate["id"]]


# Editing


def test_correcting_a_detail_keeps_the_original_evidence(client, ana, candidate):
    body = edit(client, ana, candidate, full_name=" Priya K. Nair ").json()
    assert body["full_name"] == "Priya K. Nair"
    assert body["field_evidence"]["full_name"] == {
        "evidence": "Priya Nair",
        "confidence": None,
        "source": "edited",
    }
    # Nothing else was sent, so nothing else changed.
    assert body["skills"] == candidate["skills"]
    assert body["field_evidence"]["email"]["source"] == "extracted"


def test_a_detail_can_be_cleared(client, ana, candidate):
    assert edit(client, ana, candidate, phone=None).json()["phone"] is None


def test_saving_without_changes_marks_nothing_as_edited(client, ana, candidate):
    body = edit(
        client,
        ana,
        candidate,
        full_name=candidate["full_name"],
        skills=[item["name"] for item in candidate["skills"]],
        education=[
            as_input(item, "institution", "degree", "field_of_study")
            for item in candidate["education"]
        ],
        work_experience=[job_input(job) for job in candidate["work_experience"]],
    ).json()
    assert body == candidate


def test_skills_are_added_removed_and_unified(client, db, ana, candidate):
    body = edit(client, ana, candidate, skills=["python", "JS", "javascript", "Falconry"]).json()
    skills = {item["name"]: item for item in body["skills"]}
    assert set(skills) == {"Python", "JavaScript", "Falconry"}
    assert skills["Python"]["source"] == "extracted"
    assert skills["JavaScript"]["source"] == skills["Falconry"]["source"] == "edited"
    edit(client, ana, candidate, skills=["falconry"])
    rows = select(func.count()).select_from(Skill).where(func.lower(Skill.name) == "falconry")
    assert db.scalar(rows) == 1


def test_jobs_can_be_changed_added_and_removed(client, ana, candidate):
    current, _ = candidate["work_experience"]
    new = {"title": "Tutor", "start": "2015", "end": "2016-05"}
    body = edit(
        client,
        ana,
        candidate,
        work_experience=[job_input(current, company="Northwind Ltd"), new],
    ).json()
    changed, added = body["work_experience"]
    assert (changed["company"], changed["source"]) == ("Northwind Ltd", "edited")
    assert changed["evidence"] == current["evidence"]
    assert (added["title"], added["start"], added["end"]) == ("Tutor", "2015", "2016-05")


@pytest.mark.parametrize(
    "changes",
    [
        {"full_name": "  "},
        {"full_name": "A\u0000B"},
        {"email": "nope"},
        {"skills": [""]},
        {"work_experience": [{"title": None, "company": None}]},
        {"work_experience": [{"title": "X", "start": "2020-13"}]},
        {"work_experience": [{"title": "X", "start": "20"}]},
        {"work_experience": [{"title": "X", "start": "2021", "end": "2020"}]},
        {"work_experience": [{"title": "X", "is_current": True, "end": "2020"}]},
        {"education": [{"field_of_study": "Maths"}]},
    ],
)
def test_invalid_edits_are_refused_and_change_nothing(client, ana, candidate, changes):
    assert edit(client, ana, candidate, **changes).status_code == 422
    after = client.get(f"/api/v1/candidates/{candidate['id']}", headers=ana).json()
    assert after == candidate


def test_an_entry_of_another_candidate_cannot_be_edited(client, db, ana, candidate):
    other = add_candidate(client, db, ana, samples.nurse_docx(), "cv.docx")
    stolen = job_input(other["work_experience"][0], title="Changed")
    response = edit(client, ana, candidate, full_name="Changed", work_experience=[stolen])
    assert response.status_code == 404
    for item in (candidate, other):
        assert client.get(f"/api/v1/candidates/{item['id']}", headers=ana).json() == item


@pytest.mark.parametrize("text", ["2021", "2021-01", "2021-03"])
def test_partial_dates_survive_storage(text):
    assert to_partial(to_date(text), precision_of(text)) == text


# Deleting


def test_deleting_a_candidate_removes_rows_and_files(client, db, ana, candidate, storage_dir):
    url = f"/api/v1/candidates/{candidate['id']}"
    assert client.delete(url, headers=ana).status_code == 204
    assert client.get(url, headers=ana).status_code == 404
    for model in (Candidate, Resume, CandidateSkill, Education, WorkExperience):
        assert db.scalar(select(func.count()).select_from(model)) == 0
    assert not [path for path in storage_dir.rglob("*") if path.is_file()]


# "This is right"


def confirm(client, headers, candidate, entry, status=200):
    url = f"/api/v1/candidates/{candidate['id']}/confirm"
    response = client.post(url, headers=headers, json={"entry": entry})
    assert response.status_code == status, response.text
    return response.json()


def test_an_unsure_detail_can_be_confirmed(client, db, ana, candidate):
    skill = db.scalars(select(CandidateSkill)).first()
    skill.confidence = "low"
    person = db.scalar(select(Candidate))
    location = person.field_evidence["location"]
    person.field_evidence = person.field_evidence | {"location": location | {"confidence": "low"}}
    db.commit()
    confirm(client, ana, candidate, str(skill.id))
    after = confirm(client, ana, candidate, "location")
    shown = next(item for item in after["skills"] if item["id"] == str(skill.id))
    # It still comes from the resume, so its line stays.
    assert (shown["confidence"], shown["source"]) == ("high", "extracted")
    assert shown["evidence"]
    assert after["field_evidence"]["location"] == location | {"confidence": "high"}


def test_only_details_of_this_profile_can_be_confirmed(client, ana, candidate):
    other = sign_in(client, "ben@example.com")
    skill = candidate["skills"][0]["id"]
    confirm(client, other, candidate, skill, 404)
    confirm(client, ana, candidate, candidate["id"], 404)
    confirm(client, ana, candidate, "summary", 422)
