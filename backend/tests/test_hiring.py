"""Hiring stages and notes: what happens after someone is on the shortlist for a job."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from app.models import AuditLog, HiringEntry, HiringProgress
from sqlalchemy import func, select

from .helpers import open_job, ranking, run, sign_in

pytestmark = pytest.mark.usefixtures("model")
SOON = "2026-12-29T11:00:00+05:00"


def decide(client, headers, job, person, decision):
    url = f"/api/v1/jobs/{job['id']}/decisions/{person['id']}"
    assert client.put(url, headers=headers, json={"decision": decision}).status_code == 204


def board(client, headers, job):
    response = client.get(f"/api/v1/jobs/{job['id']}/hiring", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["people"]


def one(client, headers, job, person, status=200):
    response = client.get(f"/api/v1/jobs/{job['id']}/hiring/{person['id']}", headers=headers)
    assert response.status_code == status, response.text
    return response.json()


def change(client, headers, job, person, status=204, **changes):
    url = f"/api/v1/jobs/{job['id']}/hiring/{person['id']}"
    response = client.patch(url, headers=headers, json=changes)
    assert response.status_code == status, response.text


def add_note(client, headers, job, person, text, status=201):
    url = f"/api/v1/jobs/{job['id']}/hiring/{person['id']}/notes"
    response = client.post(url, headers=headers, json={"text": text})
    assert response.status_code == status, response.text
    return response.json()


def delete_note(client, headers, job, person, note_id):
    url = f"/api/v1/jobs/{job['id']}/hiring/{person['id']}/notes/{note_id}"
    return client.delete(url, headers=headers).status_code


def count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


@pytest.fixture
def priya(client, ana, job, people):
    """On the shortlist."""
    decide(client, ana, job, people["priya"], "shortlist")
    return people["priya"]


def test_the_board_has_only_the_shortlist(client, ana, job, people):
    assert board(client, ana, job) == []
    match = run(client, ana, job)["items"][0]
    decide(client, ana, job, people["grace"], "maybe")
    decide(client, ana, job, people["priya"], "shortlist")
    [person] = board(client, ana, job)
    assert (person["candidate_name"], person["stage"]) == ("Priya Nair", "shortlisted")
    assert (person["match_id"], person["score"]) == (match["id"], match["score"])
    assert person["latest_title"] == match["latest_title"]
    assert (person["interview_at"], person["latest_note"]) == (None, None)


def test_someone_without_a_score_is_on_the_board_too(client, ana, job, priya):
    [person] = board(client, ana, job)
    assert (person["match_id"], person["score"]) == (None, None)


def test_moving_someone_is_saved_and_remembered(client, db, ana, job, priya):
    for stage in ("contacted", "interview", "interview", "offer", "contacted", "hired"):
        change(client, ana, job, priya, stage=stage)
        assert board(client, ana, job)[0]["stage"] == stage
    moves = [entry["stage"] for entry in one(client, ana, job, priya)["entries"]]
    # Newest first, and staying in the same place is not a move.
    assert moves == ["hired", "contacted", "offer", "interview", "contacted"]
    assert count(db, HiringProgress) == 1
    assert count(db, AuditLog, AuditLog.action == "job.hiring_changed") == 5


def test_someone_not_selected_can_be_put_back(client, ana, job, priya):
    change(client, ana, job, priya, stage="not_selected")
    assert board(client, ana, job)[0]["stage"] == "not_selected"
    assert ranking(client, ana, job)["decisions"]["no"] == 0  # the decision stays as it was
    change(client, ana, job, priya, stage="shortlisted")
    assert board(client, ana, job)[0]["stage"] == "shortlisted"


def test_an_interview_has_a_date(client, ana, job, priya):
    change(client, ana, job, priya, stage="interview", interview_at=SOON)
    saved = board(client, ana, job)[0]["interview_at"]
    assert datetime.fromisoformat(saved) == datetime.fromisoformat(SOON)
    change(client, ana, job, priya, stage="offer")  # says nothing about the date
    assert board(client, ana, job)[0]["interview_at"] == saved
    change(client, ana, job, priya, interview_at=None)
    assert board(client, ana, job)[0]["interview_at"] is None


@pytest.mark.parametrize(
    "changes",
    [
        {"stage": "promoted"},
        {"stage": None},
        {"interview_at": "2026-12-29T11:00:00"},  # which time zone?
        {"interview_at": "0001-01-01T00:00:00+14:00"},
        {"interview_at": "9999-12-31T23:59:59-12:00"},
        {},
    ],
)
def test_impossible_changes_are_refused(client, db, ana, job, priya, changes):
    change(client, ana, job, priya, 422, **changes)
    assert count(db, HiringProgress) == 0


def test_notes_are_kept_newest_first(client, db, ana, job, priya):
    first = add_note(client, ana, job, priya, "  Strong SQL.\nAsk about Power BI. ")
    assert first["note"] == "Strong SQL.\nAsk about Power BI."
    change(client, ana, job, priya, stage="contacted")
    second = add_note(client, ana, job, priya, "Can start in March")
    person = one(client, ana, job, priya)
    shown = [entry["note"] or entry["stage"] for entry in person["entries"]]
    assert shown == ["Can start in March", "contacted", first["note"]]
    assert board(client, ana, job)[0]["latest_note"] == "Can start in March"
    assert delete_note(client, ana, job, priya, second["id"]) == 204
    assert delete_note(client, ana, job, priya, second["id"]) == 404
    assert board(client, ana, job)[0]["latest_note"] == first["note"]
    logged = db.scalars(select(AuditLog.action).where(AuditLog.action.contains("note"))).all()
    assert sorted(logged) == ["job.note_added", "job.note_added", "job.note_deleted"]


@pytest.mark.parametrize("text", ["", "   ", "a\x00b", "x" * 2001])
def test_unusable_notes_are_refused(client, ana, job, priya, text):
    add_note(client, ana, job, priya, text, 422)


def test_a_move_cannot_be_deleted_like_a_note(client, ana, job, priya):
    change(client, ana, job, priya, stage="contacted")
    [move] = one(client, ana, job, priya)["entries"]
    assert delete_note(client, ana, job, priya, move["id"]) == 404


def test_the_last_activity_is_the_newest_note_or_move(client, db, ana, job, priya):
    change(client, ana, job, priya, stage="contacted")
    old = datetime.now(UTC) - timedelta(days=9)
    db.scalar(select(HiringProgress)).since = old
    db.scalar(select(HiringEntry)).created_at = old
    db.commit()
    [person] = board(client, ana, job)
    assert datetime.fromisoformat(person["since"]) == old
    assert datetime.fromisoformat(person["last_activity"]) == old
    note = add_note(client, ana, job, priya, "Called again")
    [person] = board(client, ana, job)
    assert datetime.fromisoformat(person["since"]) == old
    assert person["last_activity"] == note["created_at"]


def test_the_board_knows_when_someone_came_on_the_shortlist(client, ana, job, priya):
    [person] = board(client, ana, job)
    assert person["shortlisted_at"] == person["since"]
    change(client, ana, job, priya, stage="hired")
    [hired] = board(client, ana, job)
    assert hired["shortlisted_at"] == person["shortlisted_at"] < hired["since"]


def test_contact_details_and_the_resume_are_at_hand(client, ana, job, priya):
    person = one(client, ana, job, priya)
    assert (person["email"], person["phone"]) == (priya["email"], priya["phone"])
    assert person["resume_id"] in {resume["id"] for resume in priya["resumes"]}
    assert person["shortlisted_at"]


def test_off_the_shortlist_and_back_keeps_stage_and_notes(client, ana, job, priya):
    change(client, ana, job, priya, stage="interview", interview_at=SOON)
    add_note(client, ana, job, priya, "Very good call")
    for decision in ("maybe", None):
        decide(client, ana, job, priya, decision)
        assert board(client, ana, job) == []
        one(client, ana, job, priya, 404)
        change(client, ana, job, priya, 409, stage="offer")
        add_note(client, ana, job, priya, "Too late", 409)
    decide(client, ana, job, priya, "shortlist")
    [person] = board(client, ana, job)
    assert (person["stage"], person["latest_note"]) == ("interview", "Very good call")
    assert person["interview_at"]


def test_hiring_never_changes_a_score(client, ana, job, people):
    before = run(client, ana, job)
    decide(client, ana, job, people["priya"], "shortlist")
    add_note(client, ana, job, people["priya"], "Python Python Python")
    change(client, ana, job, people["priya"], stage="hired")
    after = run(client, ana, job)
    assert after["to_score"] == 0
    assert [i["score"] for i in after["items"]] == [i["score"] for i in before["items"]]


def test_each_job_has_its_own_stages_and_notes(client, ana, job, priya):
    other = open_job(client, ana)
    decide(client, ana, other, priya, "shortlist")
    note = add_note(client, ana, job, priya, "Only here")
    change(client, ana, job, priya, stage="offer")
    [person] = board(client, ana, other)
    assert (person["stage"], person["latest_note"]) == ("shortlisted", None)
    assert delete_note(client, ana, other, priya, note["id"]) == 404


def test_only_my_own(client, db, ana, job, priya):
    note = add_note(client, ana, job, priya, "Private")
    ben = sign_in(client, "ben@example.com")
    bens_job = open_job(client, ben)
    url = f"/api/v1/jobs/{job['id']}/hiring"
    assert client.get(url, headers=ben).status_code == 404
    for headers, where in ((ben, job), (ben, bens_job), (ana, bens_job)):
        one(client, headers, where, priya, 404)
        change(client, headers, where, priya, 404, stage="hired")
        add_note(client, headers, where, priya, "Hello", 404)
        assert delete_note(client, headers, where, priya, note["id"]) == 404
    change(client, ana, job, {"id": uuid.uuid4()}, 404, stage="hired")
    assert (count(db, HiringEntry), count(db, HiringProgress)) == (1, 0)


def test_deleting_a_candidate_or_job_deletes_everything(client, db, ana, job, people):
    for person in people.values():
        decide(client, ana, job, person, "shortlist")
        add_note(client, ana, job, person, "Note")
        change(client, ana, job, person, stage="contacted")
    client.delete(f"/api/v1/candidates/{people['priya']['id']}", headers=ana)
    assert (count(db, HiringEntry), count(db, HiringProgress)) == (2, 1)
    client.delete(f"/api/v1/jobs/{job['id']}", headers=ana)
    assert (count(db, HiringEntry), count(db, HiringProgress)) == (0, 0)


def test_interviews_come_in_the_order_of_their_dates(client, ana, job, people):
    run(client, ana, job)
    for name, day in (("priya", 30), ("grace", 29)):
        decide(client, ana, job, people[name], "shortlist")
        when = f"2026-12-{day}T09:00:00Z"
        change(client, ana, job, people[name], stage="interview", interview_at=when)
    names = [person["candidate_name"] for person in board(client, ana, job)]
    assert names == ["Grace Okafor", "Priya Nair"]
    for name in ("priya", "grace"):
        change(client, ana, job, people[name], stage="offer")
    assert board(client, ana, job)[0]["candidate_name"] == "Priya Nair"  # the higher score


def test_the_profile_says_how_far_someone_is(client, ana, job, priya):
    def stage():
        url = f"/api/v1/candidates/{priya['id']}/matches"
        [item] = client.get(url, headers=ana).json()
        return item["stage"]

    assert stage() == "shortlisted"
    change(client, ana, job, priya, stage="interview")
    assert stage() == "interview"
    decide(client, ana, job, priya, "no")  # off the board, although the stage is kept
    assert stage() is None
