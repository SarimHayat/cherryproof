"""What needs attention today, from the boards of all jobs."""

from datetime import UTC, datetime, timedelta

import pytest
from app.models import CandidateDecision, HiringEntry, HiringProgress
from sqlalchemy import update

from .helpers import open_job, run, sign_in

pytestmark = pytest.mark.usefixtures("model")


def agenda(client, headers):
    response = client.get("/api/v1/agenda", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["people"]


def names(client, headers):
    return sorted(person["candidate_name"] for person in agenda(client, headers))


def shortlist(client, headers, job, person):
    url = f"/api/v1/jobs/{job['id']}/decisions/{person['id']}"
    assert client.put(url, headers=headers, json={"decision": "shortlist"}).status_code == 204


def change(client, headers, job, person, **changes):
    url = f"/api/v1/jobs/{job['id']}/hiring/{person['id']}"
    assert client.patch(url, headers=headers, json=changes).status_code == 204


def note(client, headers, job, person, text):
    url = f"/api/v1/jobs/{job['id']}/hiring/{person['id']}/notes"
    assert client.post(url, headers=headers, json={"text": text}).status_code == 201


def in_days(days):
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


def make_older(db, days):
    """As if everything so far happened that long ago."""
    when = datetime.now(UTC) - timedelta(days=days)
    db.execute(update(CandidateDecision).values(updated_at=when))
    db.execute(update(HiringProgress).values(since=when))
    db.execute(update(HiringEntry).values(created_at=when))
    db.commit()


@pytest.fixture
def priya(client, ana, job, people):
    shortlist(client, ana, job, people["priya"])
    return people["priya"]


def test_nobody_is_on_it_without_a_reason(client, ana, job, priya):
    assert agenda(client, ana) == []


def test_people_wait_when_nothing_happened_for_days(client, db, ana, job, people, priya):
    make_older(db, 6)
    [person] = agenda(client, ana)
    assert (person["candidate_name"], person["stage"]) == ("Priya Nair", "shortlisted")
    assert (person["job_id"], person["job_title"]) == (job["id"], job["title"])
    assert person["latest_note"] is None
    note(client, ana, job, priya, "Called")  # so nobody is waiting any more
    assert agenda(client, ana) == []
    make_older(db, 6)
    [person] = agenda(client, ana)
    assert person["latest_note"] == "Called"
    change(client, ana, job, priya, stage="contacted")
    assert agenda(client, ana) == []


def test_only_the_newest_note_counts_and_people_are_listed_once(client, db, ana, job, priya):
    for text in ("First", "Second", "Third"):
        note(client, ana, job, priya, text)
    make_older(db, 9)
    note(client, ana, job, priya, "Newest")
    db.execute(
        update(HiringEntry)
        .where(HiringEntry.note == "Newest")
        .values(created_at=datetime.now(UTC) - timedelta(days=7))
    )
    db.commit()
    [person] = agenda(client, ana)
    assert person["latest_note"] == "Newest"


@pytest.mark.parametrize(("days", "listed"), [(-3, True), (0.1, True), (7, True), (9, False)])
def test_interviews_that_are_near_or_over(client, db, ana, job, priya, days, listed):
    change(client, ana, job, priya, stage="interview", interview_at=in_days(days))
    make_older(db, 20)  # someone with a date is not waiting
    assert len(agenda(client, ana)) == listed


def test_an_old_interview_date_does_not_matter_at_a_later_stage(client, ana, job, priya):
    change(client, ana, job, priya, stage="interview", interview_at=in_days(1))
    change(client, ana, job, priya, stage="offer")
    assert agenda(client, ana) == []


def test_people_who_are_done_are_not_waiting(client, db, ana, job, priya):
    for stage in ("hired", "not_selected"):
        change(client, ana, job, priya, stage=stage)
        make_older(db, 30)
        assert agenda(client, ana) == []


def test_a_closed_job_only_counts_for_interviews_to_come(client, db, ana, job, people, priya):
    shortlist(client, ana, job, people["grace"])
    change(client, ana, job, priya, stage="interview", interview_at=in_days(2))
    make_older(db, 9)
    assert names(client, ana) == ["Grace Okafor", "Priya Nair"]
    client.patch(f"/api/v1/jobs/{job['id']}", headers=ana, json={"status": "closed"})
    assert names(client, ana) == ["Priya Nair"]
    change(client, ana, job, priya, interview_at=in_days(-2))
    assert names(client, ana) == []


def test_it_covers_every_job_and_nobody_elses(client, db, ana, job, people, priya):
    other = open_job(client, ana)
    run(client, ana, other)
    shortlist(client, ana, other, priya)
    note(client, ana, job, priya, "About the first job")
    make_older(db, 9)
    found = {person["job_id"]: person for person in agenda(client, ana)}
    assert set(found) == {job["id"], other["id"]}
    assert found[job["id"]]["latest_note"] == "About the first job"
    assert found[other["id"]]["latest_note"] is None
    assert (found[job["id"]]["score"], found[other["id"]]["score"] is None) == (None, False)
    assert agenda(client, sign_in(client, "ben@example.com")) == []
