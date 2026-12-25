"""What happens after the shortlist: stages, interview dates and notes for one job."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Row, Select, and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, aliased, selectinload

from app.models import (
    Candidate,
    CandidateDecision,
    Decision,
    HiringEntry,
    HiringProgress,
    HiringStage,
    Job,
    JobStatus,
    MatchResult,
    Resume,
)
from app.schemas.hiring import (
    AgendaPerson,
    HiringChange,
    HiringDetail,
    HiringEntryResponse,
    HiringPerson,
)
from app.services import audit, matching


class NotShortlistedError(Exception):
    """Only people on the shortlist have a stage and notes that can change."""


# A little more than the page shows. It knows the time zone of the reader, and so where a day ends.
AGENDA_AHEAD = timedelta(days=8)
AGENDA_QUIET = timedelta(days=5)


def _on_a_shortlist(owner_id: uuid.UUID) -> Select:
    """Everyone on a shortlist, with their stage and newest score if they have one."""
    job_id = CandidateDecision.job_id
    same = (HiringProgress.job_id == job_id, HiringProgress.candidate_id == Candidate.id)
    scored = (MatchResult.job_id == job_id, MatchResult.candidate_id == Candidate.id)
    return (
        select(Candidate, CandidateDecision.updated_at, HiringProgress, MatchResult)
        .join(CandidateDecision, CandidateDecision.candidate_id == Candidate.id)
        .outerjoin(HiringProgress, and_(*same))
        .outerjoin(MatchResult, and_(*scored, MatchResult.is_current))
        .where(
            CandidateDecision.decision == Decision.SHORTLIST,
            Candidate.owner_id == owner_id,
        )
        .options(selectinload(Candidate.work_experience))
    )


def shortlisted(job: Job) -> Select:
    """Everyone on the shortlist for one job."""
    return _on_a_shortlist(job.owner_id).where(CandidateDecision.job_id == job.id)


def _person(row: Row[Any] | tuple[Any, ...], note: HiringEntry | None) -> HiringPerson:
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


def agenda(db: Session, owner_id: uuid.UUID) -> list[AgendaPerson]:
    """Interviews that are near or over, and people who have waited for days, for all jobs.

    A closed job only counts for interviews that still have to happen.
    """
    now = datetime.now(UTC)
    about = (HiringEntry.job_id, HiringEntry.candidate_id)
    newest_notes = (
        select(HiringEntry)
        .join(Job, Job.id == HiringEntry.job_id)
        .where(Job.owner_id == owner_id, HiringEntry.note.is_not(None))
        .ext(distinct_on(*about))
        .order_by(*about, HiringEntry.created_at.desc())
    )
    note = aliased(HiringEntry, newest_notes.subquery())
    stage = func.coalesce(HiringProgress.stage, HiringStage.SHORTLISTED)
    since = func.coalesce(HiringProgress.since, CandidateDecision.updated_at)
    dated = and_(stage == HiringStage.INTERVIEW, HiringProgress.interview_at.is_not(None))
    not_closed = Job.status != JobStatus.CLOSED
    rows = db.execute(
        _on_a_shortlist(owner_id)
        .join(Job, Job.id == CandidateDecision.job_id)
        .outerjoin(note, and_(note.job_id == Job.id, note.candidate_id == Candidate.id))
        .where(
            Job.owner_id == owner_id,
            stage.not_in([HiringStage.HIRED, HiringStage.NOT_SELECTED]),
            or_(
                and_(
                    dated,
                    HiringProgress.interview_at <= now + AGENDA_AHEAD,
                    or_(not_closed, HiringProgress.interview_at >= now),
                ),
                # PostgreSQL leaves an empty date out of "greatest".
                and_(
                    ~dated, not_closed, func.greatest(since, note.created_at) <= now - AGENDA_QUIET
                ),
            ),
        )
        .add_columns(note, Job.id, Job.title)
    )
    return [
        AgendaPerson(**_person(row[:4], row[4]).model_dump(), job_id=row[5], job_title=row[6])
        for row in rows
    ]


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
