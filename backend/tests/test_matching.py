"""Matching through the API: who is scored, when, and who may see it."""

import uuid

import pytest
from app.core.config import get_settings
from app.models import AuditLog, CandidateSkill, Embedding, MatchComponent, MatchResult
from cherryproof_nlp import samples
from cherryproof_nlp.matching import SentenceModel
from sqlalchemy import func, select

from .helpers import add_candidate, create_job, open_job, ranking, run, sign_in
from .test_jobs import as_input, put

DEFAULTS = {"skills": 40, "semantic": 35, "experience": 25, "tfidf": 0}


pytestmark = pytest.mark.usefixtures("model")


def count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


def explain(client, headers, item):
    return client.get(f"/api/v1/matches/{item['id']}", headers=headers).json()


# Scoring


def test_candidates_are_ranked_with_every_part_shown(client, db, ana, job, people):
    before = ranking(client, ana, job)
    assert (before["items"], before["candidates"], before["to_score"]) == ([], 2, 2)
    result = run(client, ana, job)
    assert (result["total"], result["to_score"], result["weights"]) == (2, 0, DEFAULTS)
    first, second = result["items"]
    assert first["candidate_name"] == "Priya Nair"
    assert first["score"] > second["score"]
    for item in result["items"]:
        parts = {part["name"]: part for part in item["components"]}
        assert set(parts) == set(DEFAULTS)
        total = sum((part["score"] or 0) * part["weight"] for part in parts.values())
        assert item["score"] == pytest.approx(total)
    assert first["required_skills_found"] > second["required_skills_found"]
    assert ranking(client, ana, job) == result
    assert count(db, AuditLog, AuditLog.action == "job.matched") == 1


def test_explanation_shows_the_evidence_for_each_part(client, ana, job, people):
    detail = explain(client, ana, run(client, ana, job)["items"][0])
    assert (detail["job_title"], detail["candidate_name"]) == ("Data Analyst", "Priya Nair")
    checks = {check["requirement"]: check for check in detail["skills"]["checks"]}
    assert checks["SQL"]["found"] == "SQL"
    assert "SQL" in checks["SQL"]["evidence"]
    [years] = detail["experience"]["checks"]
    assert years["needed_years"] == 3
    assert years["roles"][0]["title"] == "Senior Data Analyst"
    assert (years["roles"][0]["counts"], years["roles"][0]["reason"]) == (1, "skill")
    parts = {part["name"]: part["score"] for part in detail["components"]}
    assert detail["experience"]["skills_score"] == parts["skills"]
    assert parts["experience"] == pytest.approx(
        detail["experience"]["years_score"] * parts["skills"]
    )
    assert detail["semantic"]["pairs"][0]["requirement"] == "Data Analyst"
    assert detail["tfidf"]["terms"]
    assert detail["weights"] == DEFAULTS


def test_a_score_from_before_the_years_depended_on_skills_can_still_be_read(
    client, db, ana, job, people
):
    item = run(client, ana, job)["items"][0]
    old = db.scalars(
        select(MatchComponent).where(MatchComponent.match_result_id == item["id"])
    ).all()
    [part] = [part for part in old if part.component == "experience"]
    part.explanation = {"checks": part.explanation["checks"]}
    db.commit()
    detail = explain(client, ana, item)
    assert detail["experience"]["checks"]
    assert (detail["experience"]["years_score"], detail["experience"]["skills_score"]) == (
        None,
        None,
    )


def test_job_without_years_gives_the_weight_to_the_other_parts(client, ana, people):
    job = open_job(client, ana, "Analyst\n\nRequirements\n- SQL\n- Python\n- Tableau")
    parts = {p["name"]: p for p in run(client, ana, job)["items"][0]["components"]}
    assert parts["experience"] == {"name": "experience", "score": None, "weight": 0}
    assert parts["skills"]["weight"] == pytest.approx(40 / 75)


def test_no_candidates_yet_gives_an_empty_list(client, ana, job):
    result = run(client, ana, job)
    assert (result["items"], result["candidates"]) == ([], 0)


def test_draft_job_must_be_opened_first(client, ana, people):
    job = create_job(client, ana, samples.ANALYST_JOB)
    assert "open this job first" in run(client, ana, job, 409)["detail"]


def test_job_the_weights_cannot_measure_is_refused(client, db, ana, people):
    job = open_job(client, ana, "Analyst\n\nRequirements\n- A driving licence")
    weights = DEFAULTS | {"skills": 100, "semantic": 0, "experience": 0}
    client.put("/api/v1/settings/scoring", headers=ana, json=weights)
    assert "nothing your scoring weights can measure" in run(client, ana, job, 409)["detail"]
    assert count(db, MatchResult) == 0


def test_missing_model_says_how_to_install_it(client, ana, job, people, tmp_path):
    client.app.state.language_model = SentenceModel(tmp_path)
    assert "scripts/download_model.py" in run(client, ana, job, 503)["detail"]


# What is calculated again


def test_only_new_candidates_are_scored_again(client, db, ana, job, people, model):
    first = run(client, ana, job)
    model.texts.clear()
    add_candidate(client, db, ana, samples.engineer_pdf())
    assert ranking(client, ana, job)["to_score"] == 1
    second = run(client, ana, job)
    assert second["total"] == 3
    assert {item["id"] for item in first["items"]} < {item["id"] for item in second["items"]}
    assert "Senior Data Analyst" not in model.texts
    assert len(model.texts) == len(set(model.texts))
    run(client, ana, job)
    assert count(db, MatchResult) == 3


def test_more_candidates_than_one_batch_are_all_scored(client, db, ana, job, people, monkeypatch):
    monkeypatch.setattr("app.services.matching.BATCH", 1)
    assert run(client, ana, job)["total"] == 2


def test_correcting_a_candidate_changes_the_score_and_keeps_the_old_one(
    client, db, ana, job, people
):
    before = run(client, ana, job)["items"]
    grace = people["grace"]
    old = next(item for item in before if item["candidate_id"] == grace["id"])
    names = [skill["name"] for skill in grace["skills"]] + ["SQL", "Python"]
    client.patch(f"/api/v1/candidates/{grace['id']}", headers=ana, json={"skills": names})
    shown = ranking(client, ana, job)
    assert shown["to_score"] == 1
    assert {i["candidate_id"]: i["is_outdated"] for i in shown["items"]}[grace["id"]] is True
    new = next(i for i in run(client, ana, job)["items"] if i["candidate_id"] == grace["id"])
    assert new["score"] > old["score"]
    assert new["is_outdated"] is False
    assert explain(client, ana, old)["is_outdated"] is True
    assert count(db, MatchResult, MatchResult.candidate_id == uuid.UUID(grace["id"])) == 2


def test_changing_only_contact_details_keeps_scores(client, ana, job, people):
    run(client, ana, job)
    url = f"/api/v1/candidates/{people['priya']['id']}"
    client.patch(url, headers=ana, json={"phone": "123", "location": "Oslo"})
    assert ranking(client, ana, job)["to_score"] == 0


@pytest.mark.parametrize("change", ["title", "requirements", "read again"])
def test_changing_the_job_makes_every_score_outdated(client, ana, job, people, change):
    run(client, ana, job)
    url = f"/api/v1/jobs/{job['id']}"
    if change == "title":
        client.patch(url, headers=ana, json={"title": "Nurse"})
    elif change == "requirements":
        put(client, ana, job, [as_input(item) for item in job["requirements"][:3]])
    else:
        client.post(f"{url}/analyze", headers=ana)
    assert ranking(client, ana, job)["to_score"] == 2
    assert run(client, ana, job)["to_score"] == 0


def test_vectors_of_text_that_was_edited_away_are_deleted(client, db, ana, job, people):
    run(client, ana, job)
    before = count(db, Embedding, Embedding.job_id.is_not(None))
    put(client, ana, job, [as_input(job["requirements"][0])])
    run(client, ana, job)
    assert 0 < count(db, Embedding, Embedding.job_id.is_not(None)) < before


def test_deleting_a_candidate_deletes_scores_and_vectors(client, db, ana, job, people):
    run(client, ana, job)
    for person in people.values():
        client.delete(f"/api/v1/candidates/{person['id']}", headers=ana)
    db.expire_all()
    assert ranking(client, ana, job)["total"] == 0
    assert count(db, MatchResult) == count(db, MatchComponent) == 0
    assert count(db, Embedding, Embedding.candidate_id.is_not(None)) == 0


# Weights


def test_weights_start_at_the_defaults_and_can_be_changed(client, ana, job, people):
    url = "/api/v1/settings/scoring"
    assert client.get(url, headers=ana).json() == {"weights": DEFAULTS, "defaults": DEFAULTS}
    run(client, ana, job)
    for weights in (
        {"skills": 0, "semantic": 0, "experience": 0, "tfidf": 100},
        {"skills": 100, "semantic": 0, "experience": 0, "tfidf": 0},
    ):
        assert client.put(url, headers=ana, json=weights).json()["weights"] == weights
        assert ranking(client, ana, job)["to_score"] == 2
        for item in run(client, ana, job)["items"]:
            chosen = next(name for name, value in weights.items() if value)
            part = next(p for p in item["components"] if p["name"] == chosen)
            assert item["score"] == pytest.approx(part["score"])


@pytest.mark.parametrize("change", [{"skills": 41}, {"skills": -5, "tfidf": 45}, {"skills": None}])
def test_impossible_weights_are_refused(client, ana, change):
    response = client.put("/api/v1/settings/scoring", headers=ana, json=DEFAULTS | change)
    assert response.status_code == 422
    assert client.get("/api/v1/settings/scoring", headers=ana).json()["weights"] == DEFAULTS


# Privacy between recruiters


def test_recruiters_cannot_reach_each_other(client, db, ana, job, people):
    mine = run(client, ana, job)["items"][0]
    ben = sign_in(client, "ben@example.com")
    for method, path in (
        ("GET", f"/jobs/{job['id']}/matches"),
        ("POST", f"/jobs/{job['id']}/matches"),
        ("GET", f"/matches/{mine['id']}"),
    ):
        assert client.request(method, f"/api/v1{path}", headers=ben).status_code == 404
    client.put("/api/v1/settings/scoring", headers=ben, json=DEFAULTS | {"skills": 30, "tfidf": 10})
    assert ranking(client, ana, job)["to_score"] == 0
    assert run(client, ben, open_job(client, ben))["candidates"] == 0


def test_pages_do_not_overlap(client, ana, job, people):
    everyone = run(client, ana, job)["items"]
    pages = [ranking(client, ana, job, limit=1, offset=n)["items"] for n in range(3)]
    assert pages == [[everyone[0]], [everyone[1]], []]


# With the real language model


def test_real_model_ranks_the_right_candidate_first(client, db, ana):
    client.app.state.language_model = SentenceModel(get_settings().model_dir)
    for data in (samples.nurse_docx(), samples.engineer_pdf(), samples.analyst_pdf()):
        add_candidate(client, db, ana, data)
    analyst = run(client, ana, open_job(client, ana))["items"]
    engineer = run(client, ana, open_job(client, ana, samples.ENGINEER_JOB))["items"]
    assert analyst[0]["candidate_name"] == "Priya Nair"
    assert engineer[0]["candidate_name"] == "Tomas Herrera"
    for ranked in (analyst, engineer):
        assert ranked[0]["score"] > ranked[1]["score"] + 0.3


def test_confirming_an_unsure_skill_makes_the_score_out_of_date(client, db, ana, job, people):
    first = run(client, ana, job)["items"][0]
    person = f"/api/v1/candidates/{first['candidate_id']}"
    skill = client.get(person, headers=ana).json()["skills"][0]
    confirm = {"url": f"{person}/confirm", "headers": ana, "json": {"entry": skill["id"]}}
    client.post(**confirm)  # it was sure already, so nothing changes
    assert ranking(client, ana, job)["to_score"] == 0
    db.get(CandidateSkill, uuid.UUID(skill["id"])).confidence = "low"
    db.commit()
    client.post(**confirm)
    assert ranking(client, ana, job)["to_score"] == 1


def test_a_match_shows_the_degrees_without_schools(client, ana, job, people):
    first = run(client, ana, job)["items"][0]
    match = client.get(f"/api/v1/matches/{first['id']}", headers=ana).json()
    profile = client.get(f"/api/v1/candidates/{first['candidate_id']}", headers=ana).json()
    [education] = profile["education"]
    assert match["degrees"] == [f"{education['degree']}, {education['field_of_study']}"]
