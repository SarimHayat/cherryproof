"""Shortlist, maybe or no: what a recruiter decided about a candidate for one job."""

import uuid

import pytest
from app.models import AuditLog, CandidateDecision, MatchResult
from sqlalchemy import func, select

from .helpers import open_job, ranking, run, sign_in

pytestmark = pytest.mark.usefixtures("model")


def decide(client, headers, job, person, decision, status=204):
    response = client.put(
        f"/api/v1/jobs/{job['id']}/decisions/{person['id']}",
        headers=headers,
        json={"decision": decision},
    )
    assert response.status_code == status, response.text


def names(result):
    return [item["candidate_name"] for item in result["items"]]


def count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


def test_everyone_starts_undecided(client, ana, job, people):
    result = run(client, ana, job)
    assert result["decisions"] == {"none": 2, "shortlist": 0, "maybe": 0, "no": 0}
    assert {item["decision"] for item in result["items"]} == {None}


def test_a_decision_is_saved_changed_and_taken_back(client, db, ana, job, people):
    first = run(client, ana, job)["items"][0]
    for decision in ("shortlist", "maybe", "no"):
        decide(client, ana, job, people["priya"], decision)
        shown = ranking(client, ana, job)
        assert shown["items"][0]["decision"] == decision
        assert shown["decisions"] == {"none": 1, "shortlist": 0, "maybe": 0, "no": 0, decision: 1}
        match = client.get(f"/api/v1/matches/{first['id']}", headers=ana).json()
        assert match["decision"] == decision
    assert count(db, CandidateDecision) == 1
    decide(client, ana, job, people["priya"], None)
    decide(client, ana, job, people["priya"], None)  # nothing left to take back
    assert ranking(client, ana, job)["decisions"]["none"] == 2
    assert count(db, CandidateDecision) == 0
    assert count(db, AuditLog, AuditLog.action == "job.decision_changed") == 4


def test_deciding_the_same_twice_changes_nothing(client, db, ana, job, people):
    decide(client, ana, job, people["priya"], "maybe")
    decide(client, ana, job, people["priya"], "maybe")
    assert count(db, AuditLog, AuditLog.action == "job.decision_changed") == 1


def test_a_decision_never_changes_a_score_or_hides_a_person(client, db, ana, job, people):
    before = run(client, ana, job)
    decide(client, ana, job, people["priya"], "no")
    after = run(client, ana, job)
    assert [item["score"] for item in after["items"]] == [i["score"] for i in before["items"]]
    assert (names(after), after["to_score"]) == (names(before), 0)
    assert count(db, MatchResult) == 2


def test_the_ranking_can_show_one_list(client, ana, job, people):
    run(client, ana, job)
    decide(client, ana, job, people["priya"], "shortlist")
    for decision, expected in (
        ("shortlist", ["Priya Nair"]),
        ("none", ["Grace Okafor"]),
        ("maybe", []),
    ):
        result = ranking(client, ana, job, decision=decision)
        assert (names(result), result["total"]) == (expected, len(expected))
        assert result["decisions"]["shortlist"] == 1  # the counts are for everyone
    url = f"/api/v1/jobs/{job['id']}/matches"
    assert client.get(url, headers=ana, params={"decision": "hired"}).status_code == 422


def test_the_ranking_can_be_searched(client, ana, job, people):
    run(client, ana, job)
    assert names(ranking(client, ana, job, q="grace")) == ["Grace Okafor"]
    assert names(ranking(client, ana, job, q="senior data python")) == ["Priya Nair"]
    decide(client, ana, job, people["priya"], "maybe")
    assert names(ranking(client, ana, job, q="priya", decision="none")) == []
    assert ranking(client, ana, job, q="nobody")["total"] == 0


def test_a_decision_belongs_to_one_job(client, ana, job, people):
    other = open_job(client, ana)
    run(client, ana, other)
    decide(client, ana, job, people["priya"], "shortlist")
    assert ranking(client, ana, other)["decisions"]["shortlist"] == 0
    history = client.get(f"/api/v1/candidates/{people['priya']['id']}/matches", headers=ana).json()
    assert {item["job_id"]: item["decision"] for item in history} == {
        job["id"]: "shortlist",
        other["id"]: None,
    }


def test_deleting_a_candidate_or_job_deletes_the_decision(client, db, ana, job, people):
    decide(client, ana, job, people["priya"], "shortlist")
    decide(client, ana, job, people["grace"], "no")
    client.delete(f"/api/v1/candidates/{people['priya']['id']}", headers=ana)
    assert count(db, CandidateDecision) == 1
    client.delete(f"/api/v1/jobs/{job['id']}", headers=ana)
    assert count(db, CandidateDecision) == 0


def test_only_my_own_jobs_and_candidates(client, db, ana, job, people):
    ben = sign_in(client, "ben@example.com")
    bens_job = open_job(client, ben)
    decide(client, ben, job, people["priya"], "no", 404)
    decide(client, ben, bens_job, people["priya"], "no", 404)
    decide(client, ana, bens_job, people["priya"], "no", 404)
    decide(client, ana, job, {"id": uuid.uuid4()}, "no", 404)
    decide(client, ana, job, people["priya"], "hired", 422)
    assert count(db, CandidateDecision) == 0


def test_the_job_list_says_how_far_each_review_is(client, ana, job, people):
    other = open_job(client, ana, "Data Analyst\nRequirements\n- SQL")
    run(client, ana, job)
    run(client, ana, job)  # an older score of the same person does not count again
    decide(client, ana, job, people["priya"], "shortlist")
    items = client.get("/api/v1/jobs", headers=ana).json()["items"]
    decisions = {item["id"]: item["decisions"] for item in items}
    assert decisions[job["id"]] == {"none": 1, "shortlist": 1, "maybe": 0, "no": 0}
    assert decisions[other["id"]] == {"none": 0, "shortlist": 0, "maybe": 0, "no": 0}


# Several people at once


def decide_together(client, headers, job, people, decision, status=200):
    response = client.put(
        f"/api/v1/jobs/{job['id']}/decisions",
        headers=headers,
        json={"decision": decision, "candidate_ids": [str(person["id"]) for person in people]},
    )
    assert response.status_code == status, response.text
    return response.json()


def test_one_decision_for_several_people(client, db, ana, job, people):
    run(client, ana, job)
    both = [people["priya"], people["grace"]]
    decide(client, ana, job, people["priya"], "shortlist")
    result = decide_together(client, ana, job, both, "shortlist")
    assert result == {"changed": 1, "off_the_shortlist": 0}
    assert ranking(client, ana, job)["decisions"]["shortlist"] == 2
    result = decide_together(client, ana, job, both, "no")
    assert result == {"changed": 2, "off_the_shortlist": 2}
    decide_together(client, ana, job, both, None)
    assert count(db, CandidateDecision) == 0


def test_together_means_everyone_or_nobody(client, db, ana, job, people):
    ben = sign_in(client, "ben@example.com")
    gone = [people["priya"], {"id": uuid.uuid4()}]
    assert "Reload" in decide_together(client, ana, job, gone, "no", 404)["detail"]
    decide_together(client, ben, job, [people["priya"]], "no", 404)
    decide_together(client, ben, open_job(client, ben), [people["priya"]], "no", 404)
    decide_together(client, ana, job, [], "no", 422)
    assert count(db, CandidateDecision) == 0
