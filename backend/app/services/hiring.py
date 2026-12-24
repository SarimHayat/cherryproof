"""What happens after the shortlist: stages, interview dates and notes for one job."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Row, Select, and_, delete, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Candidate,
    CandidateDecision,
    Decision,
    HiringEntry,
    HiringProgress,
    HiringStage,
    Job,
    MatchResult,
    Resume,
)
from app.schemas.hiring import (
    HiringChange,
    HiringDetail,
    HiringEntryResponse,
    HiringPerson,
)
from app.services import audit, matching


class NotShortlistedError(Exception):
    """Only people on the shortlist have a stage and notes that can change."""


def shortlisted(job: Job) -> Select:
    """Everyone on the shortlist, with their stage and newest score if they have one."""
    same = (HiringProgress.job_id == job.id, HiringProgress.candidate_id == Candidate.id)
    scored = (MatchResult.job_id == job.id, MatchResult.candidate_id == Candidate.id)
    return (
        select(Candidate, CandidateDecision.updated_at, HiringProgress, MatchResult)
        .join(CandidateDecision, CandidateDecision.candidate_id == Candidate.id)
        .outerjoin(HiringProgress, and_(*same))
        .outerjoin(MatchResult, and_(*scored, MatchResult.is_current))
        .where(
            CandidateDecision.job_id == job.id,
            CandidateDecision.decision == Decision.SHORTLIST,
            Candidate.owner_id == job.owner_id,
        )
        .options(selectinload(Candidate.work_experience))
    )


def _person(row: Row[Any], note: HiringEntry | None) -> HiringPerson:
    candidate, shortlisted_at, progress, match = row
    since = progress.since if progress else shortlisted_at
    return HiringPerson(
        candidate_id=candidate.id,
        candidate_name=candidate.full_name,
        latest_title=matching.latest_title(candidate),
        match_id=match.id if match else None,
        score=match.final_score if match else None,
        stage=progress.stage if progress else HiringStage.SHORTLISTED,
        since=since,
        last_activity=max(since, note.created_at) if note else since,
        interview_at=progress.interview_at if progress else None,
        latest_note=note.note if note else None,
    )


def _order(person: HiringPerson) -> tuple:
    dated = person.stage == HiringStage.INTERVIEW and person.interview_at
    return (
        dated.timestamp() if dated else float("inf"),
        -(person.score or 0),
        person.candidate_id,
    )


def board(db: Session, job: Job) -> list[HiringPerson]:
    newest_notes = (
        select(HiringEntry)
        .where(HiringEntry.job_id == job.id, HiringEntry.note.is_not(None))
        .ext(distinct_on(HiringEntry.candidate_id))
        .order_by(HiringEntry.candidate_id, HiringEntry.created_at.desc())
    )
    notes = {entry.candidate_id: entry for entry in db.scalars(newest_notes)}
    rows = db.execute(shortlisted(job)).all()
    return sorted((_person(row, notes.get(row[0].id)) for row in rows), key=_order)


def detail(db: Session, job: Job, candidate_id: uuid.UUID) -> HiringDetail | None:
    row = db.execute(shortlisted(job).where(Candidate.id == candidate_id)).one_or_none()
    if row is None:
        return None
    candidate, shortlisted_at, *_ = row
    entries = db.scalars(
        select(HiringEntry)
        .where(HiringEntry.job_id == job.id, HiringEntry.candidate_id == candidate_id)
        .order_by(HiringEntry.created_at.desc(), HiringEntry.id)
    ).all()
    person = _person(row, next((entry for entry in entries if entry.note), None))
    return HiringDetail(
        **person.model_dump(),
        email=candidate.email,
        phone=candidate.phone,
        resume_id=db.scalar(
            select(Resume.id)
            .where(Resume.candidate_id == candidate_id)
            .order_by(Resume.created_at.desc(), Resume.id)
            .limit(1)
        ),
        shortlisted_at=shortlisted_at,
        entries=[HiringEntryResponse.model_validate(entry) for entry in entries],
    )


def _shortlisted_at(db: Session, job: Job, candidate_id: uuid.UUID) -> datetime:
    when = db.scalar(
        select(CandidateDecision.updated_at).where(
            CandidateDecision.job_id == job.id,
            CandidateDecision.candidate_id == candidate_id,
            CandidateDecision.decision == Decision.SHORTLIST,
        )
    )
    if when is None:
        raise NotShortlistedError
    return when


def change(db: Session, job: Job, candidate_id: uuid.UUID, wanted: HiringChange) -> None:
    """Move someone, or change their interview date. The job is locked, so clicks cannot collide."""
    shortlisted_at = _shortlisted_at(db, job, candidate_id)
    progress = db.scalar(
        select(HiringProgress).where(
            HiringProgress.job_id == job.id, HiringProgress.candidate_id == candidate_id
        )
    )
    stage = progress.stage if progress else HiringStage.SHORTLISTED
    now = datetime.now(UTC)
    if progress is None:
        progress = HiringProgress(
            job_id=job.id, candidate_id=candidate_id, stage=stage, since=shortlisted_at
        )
        db.add(progress)
    if wanted.stage and wanted.stage != stage:
        progress.stage, progress.since = wanted.stage, now
        db.add(
            HiringEntry(
                job_id=job.id, candidate_id=candidate_id, stage=wanted.stage, created_at=now
            )
        )
        audit.record(db, job.owner_id, "job.hiring_changed", job.id)
    if "interview_at" in wanted.model_fields_set and wanted.interview_at != progress.interview_at:
        progress.interview_at = wanted.interview_at
        audit.record(db, job.owner_id, "job.interview_changed", job.id)
    db.commit()


def add_note(db: Session, job: Job, candidate_id: uuid.UUID, text: str) -> HiringEntry:
    _shortlisted_at(db, job, candidate_id)
    entry = HiringEntry(
        job_id=job.id, candidate_id=candidate_id, note=text, created_at=datetime.now(UTC)
    )
    db.add(entry)
    audit.record(db, job.owner_id, "job.note_added", job.id)
    db.commit()
    return entry


def delete_note(db: Session, job: Job, candidate_id: uuid.UUID, note_id: uuid.UUID) -> bool:
    deleted = db.scalar(
        delete(HiringEntry)
        .where(
            HiringEntry.id == note_id,
            HiringEntry.job_id == job.id,
            HiringEntry.candidate_id == candidate_id,
            HiringEntry.note.is_not(None),
        )
        .returning(HiringEntry.id)
    )
    if deleted:
        audit.record(db, job.owner_id, "job.note_deleted", job.id)
    db.commit()
    return deleted is not None
