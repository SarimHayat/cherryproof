"""The rules the database itself must enforce, whatever the application code does."""

import math
from datetime import date

import pytest
from app.models import (
    Application,
    Candidate,
    CandidateSkill,
    ComponentName,
    Education,
    Embedding,
    Importance,
    Job,
    JobRequirement,
    MatchComponent,
    MatchResult,
    RequirementKind,
    Resume,
    ScoringSettings,
    Skill,
    SkillAlias,
    User,
    WorkExperience,
)
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError


def add(db, *records):
    db.add_all(records)
    db.flush()
    return records[0]


def make_user(db, email="ana@example.com"):
    return add(db, User(email=email, password_hash="x", full_name="Ana"))


def make_resume(owner, key="a", **values):
    defaults = {
        "original_filename": "cv.pdf",
        "storage_key": key,
        "sha256": "a" * 64,
        "content_type": "application/pdf",
        "size_bytes": 10,
    }
    return Resume(owner_id=owner.id, **(defaults | values))


def make_match(db, final_score=0.5):
    user = make_user(db)
    job = add(db, Job(owner_id=user.id, title="Analyst", description="SQL"))
    candidate = add(db, Candidate(owner_id=user.id))
    return add(
        db,
        MatchResult(
            job_id=job.id,
            candidate_id=candidate.id,
            final_score=final_score,
            weights={"skills": 1},
            engine_version="test",
            confidence="high",
            confidence_reasons=[],
        ),
    )


def test_email_must_be_unique(db):
    make_user(db)
    with pytest.raises(IntegrityError):
        make_user(db)


def test_mixed_case_email_is_rejected(db):
    with pytest.raises(IntegrityError, match="email_lowercase"):
        make_user(db, "Ana@Example.com")


def test_same_resume_twice_for_one_owner_is_rejected(db):
    owner = make_user(db)
    add(db, make_resume(owner, "a"))
    with pytest.raises(IntegrityError, match="uq_resumes_owner_id_sha256"):
        add(db, make_resume(owner, "b"))


def test_two_owners_can_hold_the_same_resume(db):
    first, second = make_user(db), make_user(db, "ben@example.com")
    add(db, make_resume(first, "a"), make_resume(second, "b"))
    assert db.scalar(select(func.count()).select_from(Resume)) == 2


@pytest.mark.parametrize("values", [{"sha256": "not-a-hash"}, {"size_bytes": 0}])
def test_invalid_resume_metadata_is_rejected(db, values):
    owner = make_user(db)
    with pytest.raises(IntegrityError):
        add(db, make_resume(owner, **values))


def test_unknown_status_is_rejected_by_the_database(db):
    add(db, make_resume(make_user(db)))
    with pytest.raises(IntegrityError):
        db.execute(text("UPDATE resumes SET status = 'banana'"))


@pytest.mark.parametrize("score", [-0.01, 1.01, math.nan])
def test_final_score_outside_zero_to_one_is_rejected(db, score):
    with pytest.raises(IntegrityError, match="final_score_range"):
        make_match(db, score)


@pytest.mark.parametrize(
    ("applicable", "score", "valid"),
    [(True, 0.0, True), (True, None, False), (False, None, True), (False, 0.0, False)],
)
def test_not_applicable_is_an_empty_score_not_a_zero(db, applicable, score, valid):
    component = MatchComponent(
        match_result_id=make_match(db).id,
        component=ComponentName.EXPERIENCE,
        is_applicable=applicable,
        score=score,
        weight=0.25,
        explanation={},
    )
    if valid:
        add(db, component)
    else:
        with pytest.raises(IntegrityError, match="score_when_applicable"):
            add(db, component)


def test_embedding_vector_must_match_its_dimensions(db):
    candidate = add(db, Candidate(owner_id=make_user(db).id))
    values = {"content_hash": "h", "model_name": "m", "dimensions": 3}
    with pytest.raises(IntegrityError, match="vector_size"):
        add(db, Embedding(candidate_id=candidate.id, vector=b"\0" * 8, **values))


def test_embedding_must_belong_to_someone(db):
    with pytest.raises(IntegrityError, match="one_owner"):
        add(db, Embedding(content_hash="h", model_name="m", dimensions=1, vector=b"\0" * 4))


def test_candidate_has_one_current_score_per_job(db):
    first = make_match(db)
    values = {name: getattr(first, name) for name in ("job_id", "candidate_id", "weights")}
    values |= {"final_score": 1, "engine_version": "x", "confidence": "low"}
    add(db, MatchResult(is_current=False, confidence_reasons=[], **values))
    with pytest.raises(IntegrityError, match="uq_match_results_current"):
        add(db, MatchResult(confidence_reasons=[], **values))


def test_saved_weights_must_add_up_to_100(db):
    settings = ScoringSettings(
        user_id=make_user(db).id, skills=50, semantic=50, experience=50, tfidf=0
    )
    with pytest.raises(IntegrityError, match="total_is_100"):
        add(db, settings)


@pytest.mark.parametrize(
    "values",
    [
        {"start_date": date(2022, 1, 1), "end_date": date(2021, 1, 1)},
        {"is_current": True, "end_date": date(2021, 1, 1)},
    ],
)
def test_impossible_employment_dates_are_rejected(db, values):
    candidate = add(db, Candidate(owner_id=make_user(db).id))
    with pytest.raises(IntegrityError):
        add(db, WorkExperience(candidate_id=candidate.id, **values))


def test_experience_with_unknown_dates_is_allowed(db):
    candidate = add(db, Candidate(owner_id=make_user(db).id))
    role = add(db, WorkExperience(candidate_id=candidate.id, title="Analyst"))
    assert role.start_date is None


def test_deleting_a_candidate_leaves_nothing_behind(db):
    match = make_match(db)
    candidate = db.get(Candidate, match.candidate_id)
    skill = add(db, Skill(name="Python", category="language"))
    add(
        db,
        make_resume(db.get(User, candidate.owner_id), candidate_id=candidate.id),
        CandidateSkill(candidate_id=candidate.id, skill_id=skill.id),
        Education(candidate_id=candidate.id, degree="BS"),
        WorkExperience(candidate_id=candidate.id, title="Analyst"),
        Application(candidate_id=candidate.id, job_id=match.job_id),
        Embedding(
            candidate_id=candidate.id,
            content_hash="h",
            model_name="m",
            dimensions=1,
            vector=b"\0" * 4,
        ),
        MatchComponent(
            match_result_id=match.id,
            component=ComponentName.SKILLS,
            score=1,
            weight=1,
            explanation={},
        ),
    )
    db.delete(candidate)
    db.flush()
    dependent = (Resume, CandidateSkill, Education, WorkExperience, Application)
    for model in (*dependent, MatchResult, MatchComponent, Embedding):
        assert db.scalar(select(func.count()).select_from(model)) == 0, model.__name__
    # The job and the shared skill list are not the candidate's data.
    assert db.scalar(select(func.count()).select_from(Job)) == 1
    assert db.scalar(select(func.count()).select_from(Skill)) == 1


def test_deleting_a_skill_keeps_the_requirement_text(db):
    job = add(db, Job(owner_id=make_user(db).id, title="Analyst", description="SQL"))
    skill = add(db, Skill(name="SQL", category="language"))
    add(db, SkillAlias(skill_id=skill.id, alias="structured query language"))
    requirement = add(
        db,
        JobRequirement(
            job_id=job.id,
            kind=RequirementKind.SKILL,
            importance=Importance.REQUIRED,
            text="Strong SQL",
            skills=[skill],
        ),
    )
    db.delete(skill)
    db.flush()
    db.refresh(requirement)
    assert (requirement.text, requirement.skills) == ("Strong SQL", [])
