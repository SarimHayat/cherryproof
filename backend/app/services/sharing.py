"""The shortlist as a file for someone who does not use Cherryproof, such as a hiring manager."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import ComponentName, HiringEntry, HiringStage, Job, MatchResult
from app.services import hiring, matching

# Python itself writes them in the language of the computer.
MONTHS = [
    *("January", "February", "March", "April", "May", "June"),
    *("July", "August", "September", "October", "November", "December"),
]


class NobodyToShareError(Exception):
    """There is nobody on the shortlist, or all of them were not selected."""


class FileKind(StrEnum):
    PDF = "pdf"
    EXCEL = "excel"


@dataclass(frozen=True)
class Note:
    written_on: date
    text: str


@dataclass(frozen=True)
class SharedPerson:
    name: str
    job_title: str | None
    stage: str
    interview: datetime | None  # as the clock of the recruiter shows it, without a time zone
    percent: int | None  # empty without a score, just like the skills
    skills_found: tuple[str, ...] = ()
    skills_missing: tuple[str, ...] = ()
    email: str | None = None
    phone: str | None = None
    notes: tuple[Note, ...] = ()


@dataclass(frozen=True)
class SharedShortlist:
    job_title: str
    made_on: date
    people: tuple[SharedPerson, ...]
    with_contact: bool
    with_notes: bool

    @property
    def title(self) -> str:
        return f"Shortlist for {self.job_title}"


def day(moment: date) -> str:
    """For example "24 Dec"."""
    return f"{moment.day} {MONTHS[moment.month - 1][:3]}"


def long_day(moment: date) -> str:
    return f"{moment.day} {MONTHS[moment.month - 1]} {moment.year}"


def shortlist(
    db: Session, job: Job, zone: ZoneInfo, *, with_contact: bool, with_notes: bool
) -> SharedShortlist:
    """Everyone who is still in the running, best fit first.

    Contact details and notes are only looked up when they were asked for.
    """
    rows = db.execute(hiring.shortlisted(job).options(selectinload(MatchResult.components))).all()
    notes = _notes(db, job, zone) if with_notes else {}
    people = []
    for candidate, _, progress, match in rows:
        stage = progress.stage if progress else HiringStage.SHORTLISTED
        if stage == HiringStage.NOT_SELECTED:
            continue
        found, missing = _required_skills(match)
        interview = progress.interview_at if progress and stage == HiringStage.INTERVIEW else None
        people.append(
            SharedPerson(
                name=candidate.full_name or "Name not found",
                job_title=matching.latest_title(candidate),
                stage=stage.value.capitalize(),
                interview=interview and interview.astimezone(zone).replace(tzinfo=None),
                percent=int(match.final_score * 100 + 0.5) if match else None,
                skills_found=found,
                skills_missing=missing,
                email=candidate.email if with_contact else None,
                phone=candidate.phone if with_contact else None,
                notes=tuple(notes.get(candidate.id, ())),
            )
        )
    if not people:
        raise NobodyToShareError
    people.sort(key=lambda person: -1 if person.percent is None else person.percent, reverse=True)
    return SharedShortlist(
        job.title, datetime.now(zone).date(), tuple(people), with_contact, with_notes
    )


def _notes(db: Session, job: Job, zone: ZoneInfo) -> dict:
    """What was written about each candidate for this job, newest first."""
    result = defaultdict(list)
    for entry in db.scalars(
        select(HiringEntry)
        .where(HiringEntry.job_id == job.id, HiringEntry.note.is_not(None))
        .order_by(HiringEntry.created_at.desc(), HiringEntry.id)
    ):
        written = entry.created_at.astimezone(zone).date()
        result[entry.candidate_id].append(Note(written, entry.note))
    return result


def _required_skills(match: MatchResult | None) -> tuple[tuple[str, ...], tuple[str, ...]]:
    parts = match.components if match else []
    checks = [
        check
        for part in parts
        if part.component == ComponentName.SKILLS
        for check in part.explanation["checks"]
        if check["importance"] == "required"
    ]
    return (
        tuple(check["requirement"] for check in checks if check["found"] is not None),
        tuple(check["requirement"] for check in checks if check["found"] is None),
    )
