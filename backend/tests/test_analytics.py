"""Every number on the analytics page must come from real rows."""

from collections import Counter
from datetime import date

import pytest
from app.models import Application, MatchResult, WorkExperience
from app.services import candidates
from app.services.analytics import _trend
from sqlalchemy import select
from talentmatch_nlp import samples

from .helpers import add_candidate, open_job, run, sign_in

pytestmark = pytest.mark.usefixtures("model")


def overview(client, headers):
    return client.get("/api/v1/analytics", headers=headers).json()


def matching(client, headers, **params):
    return client.get("/api/v1/analytics/matching", headers=headers, params=params).json()


def test_nothing_is_made_up_when_there_is_no_data(client, ana):
    body = overview(client, ana)
    assert (body["candidates"], body["applications"]) == (0, 0)
    assert body["jobs"] == {"draft": 0, "open": 0, "closed": 0}
    assert body["skills"] == body["applicants_per_job"] == body["trend"] == []
    assert all(band["candidates"] == 0 for band in body["experience"])
    scores = matching(client, ana)
    assert (scores["scores"], scores["coverage"], scores["requirements"]) == (0, [], 0)


def test_overview_counts_candidates_jobs_and_applications(client, db, ana, job, people):
    add_candidate(client, db, ana, samples.analyst_pdf() + b"\n% v2")
    client.post(
        f"/api/v1/jobs/{job['id']}/applicants",
        headers=ana,
        json={"candidate_ids": [person["id"] for person in people.values()]},
    )
    draft = client.post("/api/v1/jobs", headers=ana, json={"description": samples.ENGINEER_JOB})
    body = overview(client, ana)
    assert (body["candidates"], body["applications"]) == (3, 2)
    assert body["jobs"] == {"draft": 1, "open": 1, "closed": 0}
    assert {"name": "Python", "candidates": 2} in body["skills"]
    counts = [skill["candidates"] for skill in body["skills"]]
    assert counts == sorted(counts, reverse=True)
    assert [(j["job_id"], j["applicants"]) for j in body["applicants_per_job"]] == [
        (job["id"], 2),
        (draft.json()["id"], 0),
    ]
    assert body["trend"][-1]["applications"] == 2


def test_experience_bands_agree_with_the_candidate_filter(client, db, ana, people):
    for item in db.scalars(select(WorkExperience)):
        if str(item.candidate_id) == people["grace"]["id"]:
            item.start_date = item.end_date = item.date_precision = None
    db.commit()
    body = overview(client, ana)
    assert body["unknown_experience"] == 1
    for band in body["experience"]:
        params = {"min_years": band["from_years"]}
        if band["to_years"]:
            params["under_years"] = band["to_years"]
        listed = client.get("/api/v1/candidates", headers=ana, params=params).json()
        assert listed["total"] == band["candidates"]


def test_scores_and_coverage_agree_with_the_ranking(client, db, ana, job, people):
    ranked = run(client, ana, job)["items"]
    body = matching(client, ana, job_id=job["id"])
    assert (body["scores"], body["outdated"]) == (2, 0)
    for band in body["distribution"]:
        expected = [
            item
            for item in ranked
            if band["from_percent"] <= round(item["score"] * 100) <= band["to_percent"]
        ]
        assert band["scores"] == len(expected)
    assert body["requirements"] == ranked[0]["required_skills"]
    assert sum(item["found"] for item in body["coverage"]) == sum(
        item["required_skills_found"] for item in ranked
    )
    shares = [item["found"] / item["candidates"] for item in body["coverage"]]
    assert shares == sorted(shares)

    client.patch(f"/api/v1/candidates/{people['priya']['id']}", headers=ana, json={"skills": []})
    assert matching(client, ana)["outdated"] == 1


def test_a_full_score_belongs_to_the_last_band(client, db, ana, job, people):
    run(client, ana, job)
    for result, score in zip(db.scalars(select(MatchResult)), (1.0, 0.796), strict=True):
        result.final_score = score
    db.commit()
    bands = matching(client, ana)["distribution"]
    assert [band["from_percent"] for band in bands if band["scores"]] == [80, 90]
    assert bands[-1]["to_percent"] == 100


def test_a_candidate_counts_once_for_a_skill_that_two_jobs_ask_for(client, ana, job, people):
    second = open_job(client, ana)
    run(client, ana, job)
    run(client, ana, second)
    everything = matching(client, ana)
    assert everything["scores"] == 4
    assert {item["candidates"] for item in everything["coverage"]} == {2}


def test_earlier_scores_are_not_counted(client, ana, job, people):
    run(client, ana, job)
    client.patch(f"/api/v1/candidates/{people['priya']['id']}", headers=ana, json={"skills": []})
    run(client, ana, job)
    assert matching(client, ana)["scores"] == 2


def test_recruiters_only_see_their_own_numbers(client, db, ana, job, people):
    run(client, ana, job)
    db.add(Application(job_id=job["id"], candidate_id=people["priya"]["id"]))
    db.commit()
    ben = sign_in(client, "ben@example.com")
    body = overview(client, ben)
    assert (body["candidates"], body["applications"], body["trend"]) == (0, 0, [])
    assert matching(client, ben)["scores"] == 0
    url = f"/api/v1/analytics/matching?job_id={job['id']}"
    assert client.get(url, headers=ben).status_code == 404


@pytest.mark.parametrize(
    ("first", "unit", "periods", "start"),
    [
        (date(2026, 12, 23), "week", 1, date(2026, 12, 21)),
        (date(2026, 12, 1), "week", 4, date(2026, 11, 30)),
        (date(2026, 1, 31), "month", 12, date(2026, 1, 1)),
        (date(2020, 2, 29), "year", 7, date(2020, 1, 1)),
    ],
)
def test_trend_has_every_period_until_today(first, unit, periods, start):
    today = date(2026, 12, 23)
    found, trend = _trend(Counter({first: 2, today: 1}), today)
    assert (found, len(trend), trend[0].start) == (unit, periods, start)
    assert sum(period.applications for period in trend) == (3 if first != today else 1)


def test_an_application_dated_tomorrow_is_still_shown():
    # It can already be tomorrow where the recruiter is.
    _, trend = _trend(Counter({date(2026, 12, 21): 1}), date(2026, 12, 20))
    assert [period.applications for period in trend] == [1]


def test_today_is_used_for_running_jobs(client, ana, people, monkeypatch):
    monkeypatch.setattr(candidates, "today", lambda: date(2040, 1, 1))
    assert overview(client, ana)["experience"][-1]["candidates"] >= 1
