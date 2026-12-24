"""Receives resumes, and turns processed ones into candidates."""

import hashlib
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from cherryproof_nlp.extraction import DateRange, ResumeProfile
from cherryproof_nlp.parsing import DocumentError, ParsedDocument, detect_kind
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    Candidate,
    CandidateSkill,
    Confidence,
    DatePrecision,
    Education,
    Resume,
    ResumeStatus,
    Source,
    WorkExperience,
)
from app.services import audit, storage
from app.services import skills as skill_service

logger = logging.getLogger(__name__)

CONTENT_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
MAX_ATTEMPTS = 3
CONTACT_FIELDS = ("full_name", "email", "phone", "location", "summary")

Reader = Callable[[bytes], tuple[ParsedDocument, ResumeProfile]]


class UploadError(Exception):
    def __init__(self, code: str, resume_id: uuid.UUID | None = None):
        super().__init__(code)
        self.code = code
        self.resume_id = resume_id


class ReadTimeoutError(Exception):
    pass


@dataclass(frozen=True)
class Upload:
    filename: str
    data: bytes


def clean_filename(name: str | None) -> str:
    """Keep only the last part of a path, without invisible characters."""
    name = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(character for character in name if character.isprintable()).strip()
    return name[-255:] or "resume"


def receive(db: Session, owner_id: uuid.UUID, upload: Upload, max_bytes: int) -> Resume:
    """Check and store one file. Reading its content happens later, in the background."""
    if not upload.data:
        raise UploadError("empty_file")
    if len(upload.data) > max_bytes:
        raise UploadError("too_large")
    kind = detect_kind(upload.data)
    if kind is None:
        raise UploadError("unsupported_format")
    digest = hashlib.sha256(upload.data).hexdigest()
    same_file = select(Resume.id).where(Resume.owner_id == owner_id, Resume.sha256 == digest)
    if existing := db.scalar(same_file):
        raise UploadError("duplicate", existing)
    used = select(func.coalesce(func.sum(Resume.size_bytes), 0)).where(Resume.owner_id == owner_id)
    room = get_settings().max_storage_mb_per_account * 1024 * 1024 - (db.scalar(used) or 0)
    if len(upload.data) > room:
        raise UploadError("storage_full")
    key = storage.save(upload.data)
    resume = Resume(
        owner_id=owner_id,
        original_filename=upload.filename,
        storage_key=key,
        sha256=digest,
        content_type=CONTENT_TYPES[kind],
        size_bytes=len(upload.data),
    )
    try:
        db.add(resume)
        db.flush()
        audit.record(db, owner_id, "resume.uploaded", resume.id)
        db.commit()
    except IntegrityError as error:  # the same file arrived twice at the same moment
        db.rollback()
        storage.delete(key)
        raise UploadError("duplicate", db.scalar(same_file)) from error
    except Exception:
        db.rollback()
        storage.delete(key)
        raise
    return resume


def requeue(db: Session, resume: Resume) -> None:
    resume.status = ResumeStatus.UPLOADED
    resume.error_code = None
    resume.attempts = 0
    db.commit()


def delete(db: Session, resume: Resume) -> None:
    key = resume.storage_key
    audit.record(db, resume.owner_id, "resume.deleted", resume.id)
    db.delete(resume)
    db.commit()
    storage.delete(key)


# Background processing


def recover_interrupted(db: Session) -> None:
    """After a restart, queue the resumes that were being read when the program stopped."""
    interrupted = Resume.status == ResumeStatus.PROCESSING
    db.execute(
        update(Resume)
        .where(interrupted, Resume.attempts >= MAX_ATTEMPTS)
        .values(status=ResumeStatus.FAILED, error_code="crashed")
    )
    db.execute(update(Resume).where(interrupted).values(status=ResumeStatus.UPLOADED))
    db.commit()


def claim_next(db: Session) -> uuid.UUID | None:
    resume = db.scalar(
        select(Resume)
        .where(Resume.status == ResumeStatus.UPLOADED)
        .order_by(Resume.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if resume is None:
        return None
    resume.status = ResumeStatus.PROCESSING
    resume.attempts += 1
    db.commit()
    return resume.id


def process(db: Session, resume_id: uuid.UUID, read: Reader) -> None:
    resume = db.get(Resume, resume_id)
    if resume is None:
        return
    key = resume.storage_key
    db.commit()  # do not hold a database connection open while reading the document
    document = profile = None
    error: str | None = None
    try:
        document, profile = read(storage.locate(key).read_bytes())
    except DocumentError as problem:
        error = problem.code
    except ReadTimeoutError:
        error = "timeout"
    except FileNotFoundError:
        error = "file_missing"
    except Exception:
        logger.exception("Resume %s could not be processed", resume_id)
        error = "internal_error"

    # The recruiter may have deleted it in the meantime.
    resume = db.scalar(
        select(Resume)
        .where(Resume.id == resume_id, Resume.status == ResumeStatus.PROCESSING)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if resume is None:
        db.rollback()
        return
    resume.processed_at = datetime.now(UTC)
    if error or document is None or profile is None:
        needs_ocr = error == "needs_ocr"
        resume.status = ResumeStatus.NEEDS_OCR if needs_ocr else ResumeStatus.FAILED
        resume.error_code = error
    else:
        resume.status = ResumeStatus.PROCESSED
        resume.error_code = None
        resume.extracted_text = document.text
        resume.page_count = document.page_count
        resume.used_ocr = document.used_ocr
        resume.candidate_id = _create_candidate(db, resume.owner_id, profile).id
    db.commit()


def _dates(dates: DateRange | None) -> dict:
    if dates is None:
        return {}
    return {
        "start_date": dates.start,
        "end_date": dates.end,
        "date_precision": DatePrecision(dates.precision),
    }


def _create_candidate(db: Session, owner_id: uuid.UUID, profile: ResumeProfile) -> Candidate:
    details = {name: getattr(profile, name) for name in CONTACT_FIELDS}
    candidate = Candidate(
        owner_id=owner_id,
        **{name: item.value for name, item in details.items() if item},
        field_evidence={
            name: {
                "evidence": item.evidence,
                "confidence": item.confidence,
                "source": Source.EXTRACTED,
            }
            for name, item in details.items()
            if item
        },
        education=[
            Education(
                institution=item.institution,
                degree=item.degree,
                field_of_study=item.field_of_study,
                evidence=item.evidence,
                confidence=Confidence(item.confidence),
                **_dates(item.dates),
            )
            for item in profile.education
        ],
        work_experience=[
            WorkExperience(
                title=job.title,
                company=job.company,
                description=job.description,
                is_current=bool(job.dates and job.dates.is_current),
                evidence=job.evidence,
                confidence=Confidence(job.confidence),
                **_dates(job.dates),
            )
            for job in profile.jobs
        ],
    )
    skills = {
        skill.name: skill
        for skill in skill_service.get_or_create(db, [item.name for item in profile.skills])
    }
    candidate.skills = [
        CandidateSkill(
            skill=skills[item.name],
            evidence=item.evidence,
            confidence=Confidence(item.confidence),
        )
        for item in profile.skills
    ]
    db.add(candidate)
    db.flush()
    return candidate
