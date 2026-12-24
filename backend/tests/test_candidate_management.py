"""Finding candidates, recording who applied, and comparing them."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from app.models import Application, Candidate, WorkExperience
from cherryproof_nlp import samples
from sqlalchemy import func, select

from .helpers import add_candidate, open_job, ranking, run, sign_in

pytestmark = pytest.mark.usefixtures("model")


def find(client, headers, **params):
    response = client.get("/api/v1/candidates", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def names(result):
    return {item["full_name"] for item in result["items"]}


def apply(client, headers, job, *candidates, **extra):
    ids = [candidate["id"] for candidate in candidates]
    return client.post(
        f"/api/v1/jobs/{job['id']}/applicants",
        headers=headers,
        json={"candidate_ids": ids} | extra,
    )


def history(client, headers, candidate):
    return client.get(f"/api/v1/candidates/{candidate['id']}/matches", headers=headers).json()


def compare(client, headers, job, *candidates):
    return client.get(
        f"/api/v1/jobs/{job['id']}/comparison",
        headers=headers,
        params={"candidate": [candidate["id"] for candidate in candidates]},
    )


# Searching and filtering


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("priya", {"Priya Nair"}),
        ("  NAIR leeds ", {"Priya Nair"}),  # every word must appear, in any detail
        ("senior data analyst", {"Priya Nair"}),
        ("python", {"Priya Nair"}),
        ("priya nurse", set()),
        ("%", set()),  # searched for as it is, not as "anything"
        ("_", set()),
        ("a\x00b", set()),
    ],
)
def test_search_looks_in_names_jobs_places_and_skills(client, ana, people, text, expected):
    assert names(find(client, ana, q=text)) == expected


def test_skill_filter_needs_every_skill_and_knows_other_spellings(client, ana, people):
    assert names(find(client, ana, skill=["python", "SQL"])) == {"Priya Nair"}
    assert find(client, ana, skill=["Python", "Triage"])["total"] == 0
    # A whole skill, not a part of its name.
    assert find(client, ana, skill=["Pyth"])["total"] == 0


def test_skill_list_counts_only_my_candidates(client, db, ana, people):
    ben = sign_in(client, "ben@example.com")
    assert client.get("/api/v1/candidates/skills", headers=ben).json() == []
    add_candidate(client, db, ana, samples.analyst_pdf() + b"\n% v2")
    skills = client.get("/api/v1/candidates/skills", headers=ana).json()
    assert {"name": "Python", "candidates": 2} in skills
    assert [item["name"].lower() for item in skills] == sorted(i["name"].lower() for i in skills)


def test_experience_filter_reports_people_it_cannot_judge(client, db, ana, people):
    months = people["priya"]["total_months"]
    assert names(find(client, ana, min_years=months / 12, q="priya")) == {"Priya Nair"}
    assert find(client, ana, under_years=months / 12, q="priya")["total"] == 0
    for item in db.scalars(select(WorkExperience)):
        if str(item.candidate_id) == people["grace"]["id"]:
            item.start_date = item.end_date = item.date_precision = None
    db.commit()
    result = find(client, ana, under_years=100)
    assert (names(result), result["total"], result["unknown_experience"]) == ({"Priya Nair"}, 1, 1)
    assert find(client, ana)["unknown_experience"] == 0


def test_filtered_pages_do_not_overlap(client, db, ana, people):
    pages = [find(client, ana, min_years=0.5, limit=1, offset=n) for n in range(3)]
    assert [page["total"] for page in pages] == [2, 2, 2]
    assert names(pages[0]) | names(pages[1]) == {p["full_name"] for p in people.values()}
    assert pages[2]["items"] == []


# Applications


def test_applicants_are_added_once_and_can_be_removed(client, db, ana, job, people):
    priya, grace = people["priya"], people["grace"]
    assert apply(client, ana, job, priya, applied_on="2026-11-02").json() == {
        "added": 1,
        "already_there": 0,
    }
    # Adding again keeps the first date.
    assert apply(client, ana, job, priya, priya, grace, applied_on="2026-12-01").json() == {
        "added": 1,
        "already_there": 1,
    }
    dates = {
        str(row.candidate_id): row.applied_at.date() for row in db.scalars(select(Application))
    }
    assert dates == {priya["id"]: date(2026, 11, 2), grace["id"]: date(2026, 12, 1)}
    assert names(find(client, ana, job_id=job["id"])) == {"Priya Nair", grace["full_name"]}
    assert client.get(f"/api/v1/jobs/{job['id']}", headers=ana).json()["applicants"] == 2

    url = f"/api/v1/jobs/{job['id']}/applicants/{grace['id']}"
    assert client.delete(url, headers=ana).status_code == 204
    assert client.delete(url, headers=ana).status_code == 404
    assert names(find(client, ana, job_id=job["id"])) == {"Priya Nair"}


def test_impossible_applications_add_nobody(client, db, ana, job, people):
    later = (datetime.now(UTC) + timedelta(days=3)).date().isoformat()
    assert apply(client, ana, job, people["priya"], applied_on=later).status_code == 422
    assert apply(client, ana, job, people["priya"], applied_on="0202-01-01").status_code == 422
    assert apply(client, ana, job).status_code == 422
    assert apply(client, ana, job, people["priya"], {"id": str(uuid.uuid4())}).status_code == 404
    assert db.scalar(select(func.count()).select_from(Application)) == 0


def test_ranking_can_show_only_applicants(client, ana, job, people):
    apply(client, ana, job, people["grace"])
    everyone = run(client, ana, job)
    assert {item["candidate_name"]: item["applied"] for item in everyone["items"]} == {
        "Priya Nair": False,
        people["grace"]["full_name"]: True,
    }
    some = ranking(client, ana, job, applicants_only=True)
    assert [item["candidate_id"] for item in some["items"]] == [people["grace"]["id"]]
    assert (some["total"], some["applicants"], some["candidates"]) == (1, 1, 2)


# History


def test_history_shows_every_job_and_score(client, ana, job, people):
    priya = people["priya"]
    assert history(client, ana, priya) == []
    other = open_job(client, ana, samples.ENGINEER_JOB)
    apply(client, ana, other, priya, applied_on="2026-11-02")
    first = run(client, ana, job)["items"]
    client.patch(f"/api/v1/candidates/{priya['id']}", headers=ana, json={"skills": ["SQL"]})
    entries = {item["job_id"]: item for item in history(client, ana, priya)}
    assert entries[other["id"]]["applied_on"] == "2026-11-02"
    assert entries[other["id"]]["scores"] == []
    assert entries[other["id"]]["is_outdated"] is False
    assert entries[job["id"]]["applied_on"] is None
    assert entries[job["id"]]["is_outdated"] is True

    second = run(client, ana, job)["items"]
    [entry] = [item for item in history(client, ana, priya) if item["job_id"] == job["id"]]
    assert entry["is_outdated"] is False
    ids = [
        next(item["id"] for item in result if item["candidate_id"] == priya["id"])
        for result in (second, first)
    ]
    assert [score["id"] for score in entry["scores"]] == ids
    # The old explanation can still be opened.
    old = client.get(f"/api/v1/matches/{ids[1]}", headers=ana).json()
    assert (old["is_newest"], old["is_outdated"]) == (False, True)
    assert old["score"] == entry["scores"][1]["score"] != entry["scores"][0]["score"]


# Comparing


def test_comparison_uses_the_same_criteria_for_everyone(client, ana, job, people):
    run(client, ana, job)
    body = compare(client, ana, job, people["grace"], people["priya"]).json()
    assert body["job_title"] == job["title"]
    grace, priya = body["candidates"]
    assert [grace["id"], priya["id"]] == [people["grace"]["id"], people["priya"]["id"]]
    assert priya["match"]["score"] > grace["match"]["score"]
    for part, detail in (("checks", "skills"), ("pairs", "semantic"), ("checks", "experience")):
        asked = [
            [item["requirement"] for item in person["match"][detail][part]]
            for person in (grace, priya)
        ]
        assert asked[0] == asked[1] and asked[0]
    assert priya["degrees"]
    # Schools are not used for matching, so they are not used for comparing either.
    school = people["priya"]["education"][0]["institution"]
    assert school and school not in str(body)


def test_outdated_scores_are_not_compared(client, ana, job, people):
    both = people["priya"], people["grace"]
    assert [p["match"] for p in compare(client, ana, job, *both).json()["candidates"]] == [None] * 2
    run(client, ana, job)
    client.patch(
        f"/api/v1/candidates/{people['grace']['id']}", headers=ana, json={"skills": ["SQL"]}
    )
    priya, grace = compare(client, ana, job, *both).json()["candidates"]
    assert priya["match"] and grace["match"] is None


def test_comparison_needs_two_to_four_different_candidates(client, ana, job, people):
    priya, grace = people["priya"], people["grace"]
    for group in ([], [priya], [priya, priya], [priya] * 5):
        assert compare(client, ana, job, *group).status_code == 422
    assert compare(client, ana, job, priya, {"id": str(uuid.uuid4())}).status_code == 404
    assert compare(client, ana, job, priya, grace, priya).status_code == 200


# Privacy between recruiters


def test_recruiters_cannot_reach_each_other(client, db, ana, job, people):
    apply(client, ana, job, people["grace"])
    ben = sign_in(client, "ben@example.com")
    own_job, own = open_job(client, ben), add_candidate(client, db, ben, samples.engineer_pdf())
    refused = [
        apply(client, ben, job, own),
        apply(client, ben, own_job, people["priya"]),
        apply(client, ben, own_job, own, people["priya"]),
        client.delete(f"/api/v1/jobs/{job['id']}/applicants/{people['grace']['id']}", headers=ben),
        client.get(f"/api/v1/candidates/{people['priya']['id']}/matches", headers=ben),
        compare(client, ben, job, own, people["priya"]),
        compare(client, ben, own_job, own, people["priya"]),
    ]
    assert [response.status_code for response in refused] == [404] * len(refused)
    assert find(client, ben, job_id=job["id"])["total"] == 0
    assert db.scalar(select(func.count()).select_from(Application)) == 1


def test_deleting_a_candidate_or_job_removes_applications(client, db, ana, job, people):
    apply(client, ana, job, *people.values())
    client.delete(f"/api/v1/candidates/{people['grace']['id']}", headers=ana)
    assert db.scalar(select(func.count()).select_from(Application)) == 1
    client.delete(f"/api/v1/jobs/{job['id']}", headers=ana)
    assert db.scalar(select(func.count()).select_from(Application)) == 0
    assert db.scalar(select(func.count()).select_from(Candidate)) == 1
