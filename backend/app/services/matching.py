"""Scores candidates against a job, and reads the results.

The calculation itself is in cherryproof_nlp.matching. This module loads what it needs, remembers
language model vectors, and keeps track of which scores are out of date.
"""

import hashlib
import uuid
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Literal

import numpy as np
from cherryproof_nlp import extraction as nlp
from cherryproof_nlp.matching import (
    ENGINE_VERSION,
    MODEL_NAME,
    MODEL_REVISION,
    Match,
    SentenceModel,
    Vector,
    Weights,
    job_texts,
    match,
    resume_texts,
)
from sqlalchemy import ColumnElement, and_, delete, exists, func, or_, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import (
    Application,
    Candidate,
    CandidateDecision,
    ComponentName,
    Confidence,
    Decision,
    Embedding,
    Job,
    JobRequirement,
    MatchComponent,
    MatchResult,
    Source,
)
from app.schemas.matching import (
    ComparedCandidate,
    Comparison,
    DecisionCounts,
    MatchDetail,
    MatchList,
    MatchSummary,
    ScoringWeights,
)
from app.services import audit, candidates, scoring

MODEL_ID = f"{MODEL_NAME}@{MODEL_REVISION}"
BATCH = 25
# A current job grows every month, so an old score slowly becomes wrong even without any edit.
MAX_AGE = timedelta(days=30)


class JobGoneError(Exception):
    """The job was deleted while its candidates were being scored."""


def up_to_date(weights: Weights) -> ColumnElement[bool]:
    return and_(
        MatchResult.is_current,
        ~MatchResult.is_stale,
        MatchResult.engine_version == ENGINE_VERSION,
        MatchResult.weights == asdict(weights),
        MatchResult.created_at > datetime.now(UTC) - MAX_AGE,
    )


def _to_score(job: Job, weights: Weights) -> ColumnElement[bool]:
    """Candidates that have no score for this job yet, or an outdated one."""
    scored = exists().where(
        MatchResult.job_id == job.id,
        MatchResult.candidate_id == Candidate.id,
        up_to_date(weights),
    )
    return and_(Candidate.owner_id == job.owner_id, ~scored)


# Scoring


def run(db: Session, job_id: uuid.UUID, owner_id: uuid.UUID, model: SentenceModel) -> None:
    """Score every candidate whose score is missing or out of date.

    Works in small batches that are saved one by one. The job and the batch are locked meanwhile, so
    an edit waits and then marks the new scores as out of date.
    """
    model.load()  # can take a while, so do it before locking anything
    scored = False
    while True:
        job = db.scalar(
            select(Job)
            .where(Job.id == job_id, Job.owner_id == owner_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if job is None:
            raise JobGoneError
        weights = scoring.get_weights(db, owner_id)
        batch = db.scalars(
            select(Candidate)
            .where(_to_score(job, weights))
            .order_by(Candidate.created_at, Candidate.id)
            .limit(BATCH)
            .with_for_update(read=True, of=Candidate)
            .options(
                selectinload(Candidate.skills),
                selectinload(Candidate.education),
                selectinload(Candidate.work_experience),
                selectinload(Candidate.resumes),
            )
            .execution_options(populate_existing=True)
        ).all()
        if not batch:
            break
        _score(db, job, batch, weights, model)
        scored = True
        db.commit()
    if scored:
        audit.record(db, owner_id, "job.matched", job_id)
    db.commit()


def _score(
    db: Session, job: Job, batch: list[Candidate], weights: Weights, model: SentenceModel
) -> None:
    wanted = job_profile(db, job)
    resumes = {candidate.id: resume_profile(candidate) for candidate in batch}
    vectors = _vectors(
        db,
        {job.id: job_texts(wanted)},
        {key: resume_texts(resume) for key, resume in resumes.items()},
        model,
    )
    today = candidates.today()
    results = []
    for candidate in batch:
        text = "\n".join(resume.extracted_text or "" for resume in candidate.resumes)
        outcome = match(wanted, resumes[candidate.id], vectors, weights, today, text)
        results.append(_result(job.id, candidate.id, outcome, weights))
    db.execute(
        update(MatchResult)
        .where(
            MatchResult.job_id == job.id,
            MatchResult.candidate_id.in_(resumes),
            MatchResult.is_current,
        )
        .values(is_current=False),
        execution_options={"synchronize_session": False},
    )
    db.add_all(results)
    db.flush()


def _result(
    job_id: uuid.UUID, candidate_id: uuid.UUID, outcome: Match, weights: Weights
) -> MatchResult:
    return MatchResult(
        job_id=job_id,
        candidate_id=candidate_id,
        final_score=outcome.score,
        weights=asdict(weights),
        engine_version=ENGINE_VERSION,
        confidence=Confidence(outcome.confidence),
        confidence_reasons=list(outcome.confidence_reasons),
        components=[
            MatchComponent(
                component=ComponentName(item.name),
                is_applicable=item.score is not None,
                score=item.score,
                weight=item.weight,
                explanation=asdict(getattr(outcome, item.name)),
            )
            for item in outcome.components
        ],
    )


def job_profile(db: Session, job: Job) -> nlp.JobProfile:
    """The job as the recruiter left it, including corrections."""
    requirements = db.scalars(
        select(JobRequirement)
        .where(JobRequirement.job_id == job.id)
        .order_by(JobRequirement.position)
        .options(selectinload(JobRequirement.skills))
    )
    return nlp.JobProfile(
        title=nlp.Found(job.title, job.title, "high"),
        requirements=[
            nlp.Requirement(
                kind=item.kind.value,
                importance=item.importance.value,
                text=item.text,
                # The original sentence no longer describes a requirement that was changed.
                evidence=(item.source == Source.EXTRACTED and item.evidence) or item.text,
                confidence=item.confidence.value if item.confidence else "high",
                skills=tuple(skill.name for skill in item.skills),
                minimum_years=None if item.minimum_years is None else float(item.minimum_years),
            )
            for item in requirements
        ],
    )


def resume_profile(candidate: Candidate) -> nlp.ResumeProfile:
    """The candidate as the recruiter left them. Only the name is passed on, to remove it."""

    def sure(item) -> str:
        return item.confidence.value if item.confidence else "high"

    def found(value: str | None) -> nlp.Found | None:
        return nlp.Found(value, value, "high") if value else None

    return nlp.ResumeProfile(
        full_name=found(candidate.full_name),
        summary=found(candidate.summary),
        skills=[
            nlp.SkillMention(item.skill.name, item.skill.category, item.evidence or "", sure(item))
            for item in sorted(candidate.skills, key=lambda item: item.skill.name.lower())
        ],
        education=[
            nlp.Education(None, item.degree, item.field_of_study, None, "", sure(item))
            for item in candidates.newest_first(candidate.education)
        ],
        jobs=[
            nlp.Job(
                item.title,
                item.company,
                candidates.date_range(item) if item.start_date else None,
                item.description,
                item.evidence or "",
                sure(item),
            )
            for item in candidates.newest_first(candidate.work_experience)
        ],
    )


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _vectors(
    db: Session,
    jobs: dict[uuid.UUID, list[str]],
    people: dict[uuid.UUID, list[str]],
    model: SentenceModel,
) -> dict[str, Vector]:
    """Look up the vector of every text. Calculate and save the ones not seen before."""
    owners = [("job_id", key, texts) for key, texts in jobs.items()]
    owners += [("candidate_id", key, texts) for key, texts in people.items()]
    wanted = {(key, _hash(text)): (column, text) for column, key, texts in owners for text in texts}
    vectors: dict[str, Vector] = {}
    outdated = []
    belongs = or_(Embedding.job_id.in_(jobs), Embedding.candidate_id.in_(people))
    for row in db.scalars(select(Embedding).where(belongs)):
        entry = wanted.get((row.job_id or row.candidate_id, row.content_hash))
        if entry and row.model_name == MODEL_ID:
            vectors[entry[1]] = np.frombuffer(row.vector, dtype="<f4")
            del wanted[(row.job_id or row.candidate_id, row.content_hash)]
        else:
            outdated.append(row.id)  # text that was edited away, or an older model
    if outdated:
        db.execute(delete(Embedding).where(Embedding.id.in_(outdated)))
    missing = list(dict.fromkeys(text for _, text in wanted.values() if text not in vectors))
    vectors |= zip(missing, model.encode(missing), strict=True)
    db.add_all(
        Embedding(
            **{column: key},
            content_hash=digest,
            model_name=MODEL_ID,
            dimensions=len(vectors[text]),
            vector=vectors[text].astype("<f4").tobytes(),
        )
        for (key, digest), (column, text) in wanted.items()
    )
    return vectors


# Reading results


def _decision(job_id: ColumnElement | uuid.UUID) -> ColumnElement[Decision | None]:
    """What the recruiter decided about the candidate in the same row."""
    return (
        select(CandidateDecision.decision)
        .where(
            CandidateDecision.job_id == job_id,
            CandidateDecision.candidate_id == MatchResult.candidate_id,
        )
        .correlate(MatchResult)
        .scalar_subquery()
    )


def ranking(
    db: Session,
    job: Job,
    limit: int,
    offset: int,
    *,
    applicants_only: bool = False,
    decision: Decision | Literal["none"] | None = None,
    text: str = "",
) -> MatchList:
    """The newest score of each candidate, highest first."""
    weights = scoring.get_weights(db, job.owner_id)
    current = and_(MatchResult.job_id == job.id, MatchResult.is_current)
    applied = exists().where(
        Application.job_id == job.id, Application.candidate_id == MatchResult.candidate_id
    )
    if applicants_only:
        current = and_(current, applied)
    decided = _decision(job.id)
    counts = {
        key or "none": number
        for key, number in db.execute(
            select(decided.label("decided"), func.count())
            .select_from(MatchResult)
            .where(current)
            .group_by("decided")
        )
    }
    shown = current
    if decision == "none":
        shown = and_(shown, decided.is_(None))
    elif decision:
        shown = and_(shown, decided == decision)
    if text.strip():
        found = candidates.conditions_for(job.owner_id, candidates.Filters(text=text))
        shown = and_(shown, MatchResult.candidate_id.in_(select(Candidate.id).where(*found)))
    rows = db.execute(
        select(MatchResult, Candidate, up_to_date(weights), applied, decided)
        .join(Candidate, Candidate.id == MatchResult.candidate_id)
        .where(shown)
        .order_by(MatchResult.final_score.desc(), MatchResult.candidate_id)
        .limit(limit)
        .offset(offset)
        .options(
            selectinload(MatchResult.components),
            selectinload(Candidate.work_experience),
        )
    ).all()
    count = select(func.count())
    return MatchList(
        items=[_summary(*row) for row in rows],
        total=db.scalar(count.select_from(MatchResult).where(shown)) or 0,
        candidates=db.scalar(count.select_from(Candidate).where(Candidate.owner_id == job.owner_id))
        or 0,
        applicants=db.scalar(count.select_from(Application).where(Application.job_id == job.id))
        or 0,
        decisions=DecisionCounts(**dict.fromkeys(("none", *Decision), 0) | counts),
        to_score=db.scalar(count.select_from(Candidate).where(_to_score(job, weights))) or 0,
        weights=ScoringWeights.model_validate(asdict(weights)),
    )


def _parts(result: MatchResult) -> dict[ComponentName, MatchComponent]:
    return {part.component: part for part in result.components}


def _component_scores(result: MatchResult) -> list[dict]:
    parts = _parts(result)
    return [
        {"name": name, "score": parts[name].score, "weight": parts[name].weight}
        for name in ComponentName
    ]


def latest_title(candidate: Candidate) -> str | None:
    roles = candidates.newest_first(candidate.work_experience)
    return roles[0].title if roles else None


def _degrees(candidate: Candidate) -> list[str]:
    """Schools are left out: they are not used for matching."""
    return [
        ", ".join(filter(None, (item.degree, item.field_of_study)))
        for item in candidates.newest_first(candidate.education)
        if item.degree or item.field_of_study
    ]


def _summary(
    result: MatchResult,
    candidate: Candidate,
    is_fresh: bool,
    applied: bool,
    decision: Decision | None,
) -> MatchSummary:
    checks = _parts(result)[ComponentName.SKILLS].explanation["checks"]
    required = [check for check in checks if check["importance"] == "required"]
    return MatchSummary(
        id=result.id,
        candidate_id=candidate.id,
        candidate_name=candidate.full_name,
        latest_title=latest_title(candidate),
        score=result.final_score,
        components=_component_scores(result),
        confidence=result.confidence,
        required_skills=len(required),
        required_skills_found=sum(check["found"] is not None for check in required),
        is_outdated=not is_fresh,
        applied=applied,
        decision=decision,
    )


def find(db: Session, owner_id: uuid.UUID, match_id: uuid.UUID) -> MatchDetail | None:
    row = db.execute(
        select(
            MatchResult,
            Job,
            Candidate,
            up_to_date(scoring.get_weights(db, owner_id)),
            _decision(Job.id).correlate(Job, MatchResult),
        )
        .join(Job, Job.id == MatchResult.job_id)
        .join(Candidate, Candidate.id == MatchResult.candidate_id)
        .where(MatchResult.id == match_id, Job.owner_id == owner_id, Candidate.owner_id == owner_id)
        .options(joinedload(MatchResult.components))
    ).first()
    return _detail(*row) if row else None


def _detail(
    result: MatchResult,
    job: Job,
    candidate: Candidate,
    is_fresh: bool,
    decision: Decision | None,
) -> MatchDetail:
    parts = _parts(result)
    return MatchDetail(
        id=result.id,
        job_id=job.id,
        job_title=job.title,
        candidate_id=candidate.id,
        candidate_name=candidate.full_name,
        latest_title=latest_title(candidate),
        decision=decision,
        score=result.final_score,
        components=_component_scores(result),
        confidence=result.confidence,
        confidence_reasons=result.confidence_reasons,
        weights=ScoringWeights.model_validate(result.weights),
        **{name.value: parts[name].explanation for name in ComponentName},
        degrees=_degrees(candidate),
        is_newest=result.is_current,
        is_outdated=not is_fresh,
        created_at=result.created_at,
    )


def compare(db: Session, job: Job, people: list[Candidate]) -> Comparison:
    """Put candidates side by side. Only up-to-date scores used the same job and weights."""
    fresh = up_to_date(scoring.get_weights(db, job.owner_id))
    results = {
        result.candidate_id: (result, decision)
        for result, decision in db.execute(
            select(MatchResult, _decision(job.id))
            .where(
                MatchResult.job_id == job.id,
                MatchResult.candidate_id.in_([person.id for person in people]),
                fresh,
            )
            .options(selectinload(MatchResult.components))
        )
    }
    compared = []
    for person in people:
        about = candidates.summary(person)
        result = results.get(person.id)
        compared.append(
            ComparedCandidate(
                id=person.id,
                full_name=person.full_name,
                latest_title=about.latest_title,
                total_months=about.total_months,
                total_is_approximate=about.total_is_approximate,
                degrees=_degrees(person),
                match=_detail(result[0], job, person, True, result[1]) if result else None,
            )
        )
    return Comparison(
        job_id=job.id, job_title=job.title, job_status=job.status, candidates=compared
    )
