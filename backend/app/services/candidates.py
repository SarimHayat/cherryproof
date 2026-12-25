"""Reads and edits candidate profiles."""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import partial

from cherryproof_nlp.extraction import DateRange, canonical_skill, months_worked, role_months
from sqlalchemy import ColumnElement, case, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Application,
    Candidate,
    CandidateSkill,
    Confidence,
    DatePrecision,
    Education,
    MatchResult,
    Skill,
    Source,
    WorkExperience,
)
from app.schemas.candidates import (
    CandidateDetail,
    CandidateLink,
    CandidateList,
    CandidateSummary,
    CandidateUpdate,
    EducationResponse,
    SkillCount,
    SkillResponse,
    WorkResponse,
)
from app.schemas.dates import precision_of, to_date, to_partial
from app.schemas.resumes import ResumeResponse
from app.services import audit, stale, storage
from app.services import skills as skill_service
from app.services.resumes import CONTACT_FIELDS


class UnknownEntryError(Exception):
    """An edit named an entry that is not part of this candidate."""


def today() -> date:
    return datetime.now(UTC).date()


def date_range(job: WorkExperience) -> DateRange:
    return DateRange(
        job.start_date, job.end_date, job.is_current, job.date_precision or DatePrecision.MONTH
    )


def newest_first(items: list) -> list:
    """Current first, then by end date. Undated entries go last."""

    def order(item):
        end = date.max if getattr(item, "is_current", False) else item.end_date or date.min
        return end, item.start_date or date.min

    return sorted(items, key=order, reverse=True)


def _experience(jobs: list[WorkExperience], today: date) -> dict[str, int | bool]:
    counted = [job for job in jobs if role_months(date_range(job), today)]
    return {
        "total_months": months_worked(map(date_range, jobs), today),
        "total_is_approximate": any(job.date_precision == DatePrecision.YEAR for job in counted),
    }


@dataclass(frozen=True)
class Filters:
    text: str = ""
    skills: tuple[str, ...] = ()
    min_years: float | None = None
    under_years: float | None = None
    job_id: uuid.UUID | None = None
    any_skill: bool = False  # one of the skills is enough
    among: tuple[uuid.UUID, ...] | None = None  # only look at these candidates
    most_experience: bool = False  # sort by experience instead of newest first

    @property
    def by_experience(self) -> bool:
        return self.min_years is not None or self.under_years is not None


def conditions_for(owner_id: uuid.UUID, wanted: Filters) -> list[ColumnElement[bool]]:
    conditions = [Candidate.owner_id == owner_id]
    for word in wanted.text.replace("\0", "").split():
        has = partial(ColumnElement.icontains, other=word, autoescape=True)
        conditions.append(
            or_(
                *map(has, (Candidate.full_name, Candidate.email, Candidate.location)),
                Candidate.work_experience.any(
                    or_(has(WorkExperience.title), has(WorkExperience.company))
                ),
                Candidate.skills.any(CandidateSkill.skill.has(has(Skill.name))),
            )
        )
    has_skill = []
    for name in wanted.skills:
        known = canonical_skill(name)
        same = func.lower(Skill.name) == (known.name if known else name.strip()).lower()
        has_skill.append(Candidate.skills.any(CandidateSkill.skill.has(same)))
    conditions += [or_(*has_skill)] if wanted.any_skill and has_skill else has_skill
    if wanted.among is not None:
        conditions.append(Candidate.id.in_(wanted.among))
    if wanted.job_id:
        applied = exists().where(
            Application.job_id == wanted.job_id, Application.candidate_id == Candidate.id
        )
        conditions.append(applied)
    return conditions


def list_page(
    db: Session, owner_id: uuid.UUID, wanted: Filters, limit: int, offset: int
) -> CandidateList:
    conditions = conditions_for(owner_id, wanted)
    unknown = 0
    order = [Candidate.created_at.desc(), Candidate.id]
    if wanted.by_experience or wanted.most_experience:
        months = months_worked_by(db, conditions)
        unknown = sum(1 for total in months.values() if total == 0)
        low = (wanted.min_years or 0) * 12
        high = float("inf") if wanted.under_years is None else wanted.under_years * 12
        fitting = [key for key, total in months.items() if total and low <= total < high]
        conditions = [Candidate.id.in_(fitting)]
        if wanted.most_experience and fitting:
            longest = sorted(fitting, key=lambda key: (-months[key], key))[: offset + limit]
            order.insert(0, case({key: n for n, key in enumerate(longest)}, value=Candidate.id))
    total = db.scalar(select(func.count()).select_from(Candidate).where(*conditions)) or 0
    page = db.scalars(
        select(Candidate)
        .where(*conditions)
        .order_by(*order)
        .limit(limit)
        .offset(offset)
        .options(selectinload(Candidate.skills), selectinload(Candidate.work_experience))
    )
    return CandidateList(
        items=[summary(candidate) for candidate in page], total=total, unknown_experience=unknown
    )


def months_worked_by(db: Session, conditions: list[ColumnElement[bool]]) -> dict[uuid.UUID, int]:
    """Time worked by each candidate. Overlapping jobs count once, so SQL cannot simply add."""
    jobs: dict[uuid.UUID, list] = {
        key: [] for key in db.scalars(select(Candidate.id).where(*conditions))
    }
    rows = db.execute(
        select(
            WorkExperience.candidate_id,
            WorkExperience.start_date,
            WorkExperience.end_date,
            WorkExperience.is_current,
            WorkExperience.date_precision,
        )
        .join(Candidate)
        .where(*conditions)
    )
    for row in rows:
        jobs[row.candidate_id].append(row)
    now = today()
    return {key: months_worked(map(date_range, rows), now) for key, rows in jobs.items()}


def skill_counts(db: Session, owner_id: uuid.UUID) -> list[SkillCount]:
    rows = db.execute(
        select(Skill.name, func.count())
        .join(CandidateSkill, CandidateSkill.skill_id == Skill.id)
        .join(Candidate, Candidate.id == CandidateSkill.candidate_id)
        .where(Candidate.owner_id == owner_id)
        .group_by(Skill.id)
        .order_by(func.lower(Skill.name))
    )
    return [SkillCount(name=name, candidates=count) for name, count in rows]


def summary(candidate: Candidate) -> CandidateSummary:
    jobs = newest_first(candidate.work_experience)
    return CandidateSummary(
        id=candidate.id,
        full_name=candidate.full_name,
        location=candidate.location,
        latest_title=jobs[0].title if jobs else None,
        latest_company=jobs[0].company if jobs else None,
        skills=sorted((item.skill.name for item in candidate.skills), key=str.lower),
        **_experience(jobs, today()),
        created_at=candidate.created_at,
    )


def detail(db: Session, candidate: Candidate) -> CandidateDetail:
    now = today()
    jobs = newest_first(candidate.work_experience)
    same_email = []
    if candidate.email:
        same_email = db.scalars(
            select(Candidate).where(
                Candidate.owner_id == candidate.owner_id,
                Candidate.id != candidate.id,
                func.lower(Candidate.email) == candidate.email.lower(),
            )
        ).all()

    def origin(item) -> dict:
        return {"evidence": item.evidence, "confidence": item.confidence, "source": item.source}

    return CandidateDetail(
        id=candidate.id,
        **{name: getattr(candidate, name) for name in CONTACT_FIELDS},
        field_evidence=candidate.field_evidence,
        skills=[
            SkillResponse(
                id=item.id, name=item.skill.name, category=item.skill.category, **origin(item)
            )
            for item in sorted(candidate.skills, key=lambda item: item.skill.name.lower())
        ],
        education=[
            EducationResponse(
                id=item.id,
                institution=item.institution,
                degree=item.degree,
                field_of_study=item.field_of_study,
                start=to_partial(item.start_date, item.date_precision),
                end=to_partial(item.end_date, item.date_precision),
                **origin(item),
            )
            for item in newest_first(candidate.education)
        ],
        work_experience=[
            WorkResponse(
                id=job.id,
                title=job.title,
                company=job.company,
                start=to_partial(job.start_date, job.date_precision),
                end=to_partial(job.end_date, job.date_precision),
                is_current=job.is_current,
                description=job.description,
                months=role_months(date_range(job), now),
                **origin(job),
            )
            for job in jobs
        ],
        **_experience(jobs, now),
        resumes=[ResumeResponse.model_validate(resume) for resume in candidate.resumes],
        same_email=[CandidateLink(id=other.id, full_name=other.full_name) for other in same_email],
        created_at=candidate.created_at,
    )


def edit(db: Session, candidate: Candidate, changes: CandidateUpdate) -> None:
    sent = changes.model_fields_set
    evidence = dict(candidate.field_evidence)
    for name in CONTACT_FIELDS:
        value = getattr(changes, name)
        if name in sent and value != getattr(candidate, name):
            setattr(candidate, name, value)
            # Keep the original line, so the recruiter can still compare against it.
            original = evidence.get(name, {}).get("evidence")
            evidence[name] = {"evidence": original, "confidence": None, "source": Source.EDITED}
    candidate.field_evidence = evidence

    if "skills" in sent:
        wanted = {skill.id: skill for skill in skill_service.get_or_create(db, changes.skills)}
        kept = [item for item in candidate.skills if item.skill_id in wanted]
        known = {item.skill_id for item in kept}
        added = [
            CandidateSkill(skill_id=skill.id, skill=skill, source=Source.EDITED)
            for skill in wanted.values()
            if skill.id not in known
        ]
        candidate.skills = kept + added
    if "education" in sent:
        candidate.education = _merge(
            candidate.education,
            changes.education,
            Education,
            ("institution", "degree", "field_of_study"),
        )
    if "work_experience" in sent:
        candidate.work_experience = _merge(
            candidate.work_experience,
            changes.work_experience,
            WorkExperience,
            ("title", "company", "is_current", "description"),
        )
    if sent & {"summary", "skills", "work_experience", "education", "full_name"}:
        stale.mark_scores(db, MatchResult.candidate_id == candidate.id)
    audit.record(db, candidate.owner_id, "candidate.edited", candidate.id)
    db.commit()


def confirm(db: Session, candidate: Candidate, entry: uuid.UUID | str) -> None:
    """The recruiter compared a detail with the resume and says that it was read correctly."""
    if isinstance(entry, str):
        evidence = candidate.field_evidence.get(entry)
        if evidence is None:
            raise UnknownEntryError
        candidate.field_evidence = candidate.field_evidence | {
            entry: evidence | {"confidence": Confidence.HIGH}
        }
    else:
        entries = [*candidate.skills, *candidate.work_experience, *candidate.education]
        item = next((item for item in entries if item.id == entry), None)
        if item is None:
            raise UnknownEntryError
        if item.confidence == Confidence.LOW:
            item.confidence = Confidence.HIGH
            # How sure a score is depends on how much of the resume was unclear.
            stale.mark_scores(db, MatchResult.candidate_id == candidate.id)
    audit.record(db, candidate.owner_id, "candidate.confirmed", candidate.id)
    db.commit()


def _merge(current: list, inputs: list, model: type, names: tuple[str, ...]) -> list:
    """Update entries that have an id, add those that do not, and drop the rest."""
    by_id = {item.id: item for item in current}
    result = []
    for entry in inputs:
        values = {name: getattr(entry, name) for name in names} | {
            "start_date": to_date(entry.start),
            "end_date": to_date(entry.end),
        }
        if entry.id is None:
            item = model(source=Source.EDITED, **values)
            item.date_precision = precision_of(entry.start, entry.end)
        else:
            item = by_id.pop(entry.id, None)
            if item is None:
                raise UnknownEntryError
            shown = tuple(
                to_partial(d, item.date_precision) for d in (item.start_date, item.end_date)
            )
            if shown != (entry.start, entry.end):
                item.date_precision = precision_of(entry.start, entry.end)
            if shown != (entry.start, entry.end) or any(
                getattr(item, name) != value for name, value in values.items()
            ):
                for name, value in values.items():
                    setattr(item, name, value)
                item.source, item.confidence = Source.EDITED, None
        result.append(item)
    return result


def delete(db: Session, candidate: Candidate) -> None:
    """Remove a candidate, everything extracted about them, and their files."""
    keys = [resume.storage_key for resume in candidate.resumes]
    audit.record(db, candidate.owner_id, "candidate.deleted", candidate.id)
    db.delete(candidate)
    db.commit()
    for key in keys:
        storage.delete(key)
