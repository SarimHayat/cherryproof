"""Records who applied for which job, and shows what happened to a candidate."""

import uuid
from datetime import UTC, date, datetime, time

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import (
    Application,
    Candidate,
    CandidateDecision,
    Decision,
    HiringProgress,
    HiringStage,
    Job,
    MatchResult,
)
from app.schemas.applications import CandidateJob, DecisionsChanged, PastScore
from app.services import audit, matching, scoring


class CandidateGoneError(Exception):
    """One of the candidates does not exist, or no longer does."""


def add(db: Session, job: Job, candidate_ids: set[uuid.UUID], applied_on: date | None) -> int:
    """Return how many are new. Those who had already applied keep their original date."""
    # The lock stops a candidate from being deleted halfway through.
    found = db.scalars(
        select(Candidate.id)
        .where(Candidate.id.in_(candidate_ids), Candidate.owner_id == job.owner_id)
        .with_for_update(read=True, key_share=True)
    ).all()
    if len(found) != len(candidate_ids):
        raise CandidateGoneError
    # Noon, so that the date stays the same when it is read in another time zone.
    when = datetime.combine(applied_on or datetime.now(UTC).date(), time(12), UTC)
    added = db.scalars(
        insert(Application)
        .values([{"job_id": job.id, "candidate_id": key, "applied_at": when} for key in found])
        .on_conflict_do_nothing()
        .returning(Application.id)
    ).all()
    if added:
        audit.record(db, job.owner_id, "job.applicants_added", job.id)
    db.commit()
    return len(added)


def remove(db: Session, job: Job, candidate_id: uuid.UUID) -> bool:
    removed = db.scalar(
        delete(Application)
        .where(Application.job_id == job.id, Application.candidate_id == candidate_id)
        .returning(Application.id)
    )
    if removed:
        audit.record(db, job.owner_id, "job.applicant_removed", job.id)
    db.commit()
    return removed is not None


def decide(
    db: Session, job: Job, candidate_ids: set[uuid.UUID], decision: Decision | None
) -> DecisionsChanged:
    """Save what the recruiter decided. The job is locked, so two clicks cannot collide."""
    # The lock stops a candidate from being deleted halfway through.
    found = db.scalars(
        select(Candidate.id)
        .where(Candidate.id.in_(candidate_ids), Candidate.owner_id == job.owner_id)
        .with_for_update(read=True, key_share=True)
    ).all()
    if len(found) != len(candidate_ids):
        raise CandidateGoneError
    saved = {
        item.candidate_id: item
        for item in db.scalars(
            select(CandidateDecision).where(
                CandidateDecision.job_id == job.id, CandidateDecision.candidate_id.in_(found)
            )
        )
    }
    changed = off_the_shortlist = 0
    for key in found:
        old = saved.get(key)
        before = old.decision if old else None
        if before == decision:
            continue
        if decision is None:
            db.delete(old)
        elif old:
            old.decision = decision
        else:
            db.add(CandidateDecision(job_id=job.id, candidate_id=key, decision=decision))
        changed += 1
        off_the_shortlist += before == Decision.SHORTLIST
        audit.record(db, job.owner_id, "job.decision_changed", job.id)
    db.commit()
    return DecisionsChanged(changed=changed, off_the_shortlist=off_the_shortlist)


def history(db: Session, candidate: Candidate) -> list[CandidateJob]:
    """Every job this candidate applied for, was scored against or was decided about."""
    applied = dict(
        db.execute(
            select(Application.job_id, Application.applied_at).where(
                Application.candidate_id == candidate.id
            )
        ).all()
    )
    decided = dict(
        db.execute(
            select(CandidateDecision.job_id, CandidateDecision.decision).where(
                CandidateDecision.candidate_id == candidate.id
            )
        ).all()
    )
    stages = dict(
        db.execute(
            select(HiringProgress.job_id, HiringProgress.stage).where(
                HiringProgress.candidate_id == candidate.id
            )
        ).all()
    )
    weights = scoring.get_weights(db, candidate.owner_id)
    scores: dict[uuid.UUID, list] = {}
    rows = db.execute(
        select(MatchResult, matching.up_to_date(weights))
        .where(MatchResult.candidate_id == candidate.id)
        .order_by(MatchResult.is_current.desc(), MatchResult.created_at.desc())
    )
    for result, fresh in rows:
        scores.setdefault(result.job_id, []).append((result, fresh))
    jobs = db.scalars(
        select(Job)
        .where(
            Job.id.in_(applied.keys() | scores.keys() | decided.keys()),
            Job.owner_id == candidate.owner_id,
        )
        .order_by(Job.created_at.desc(), Job.id)
    )
    return [
        CandidateJob(
            job_id=job.id,
            job_title=job.title,
            job_status=job.status,
            applied_on=applied[job.id].astimezone(UTC).date() if job.id in applied else None,
            decision=decided.get(job.id),
            stage=stages.get(job.id, HiringStage.SHORTLISTED)
            if decided.get(job.id) == Decision.SHORTLIST
            else None,
            is_outdated=job.id in scores and not scores[job.id][0][1],
            scores=[
                PastScore(
                    id=result.id,
                    score=result.final_score,
                    confidence=result.confidence,
                    created_at=result.created_at,
                )
                for result, _ in scores.get(job.id, [])
            ],
        )
        for job in jobs
    ]
