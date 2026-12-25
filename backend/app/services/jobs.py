"""Creates jobs, reads their requirements and applies the recruiter's corrections."""

import uuid
from collections.abc import Iterable
from decimal import Decimal

from cherryproof_nlp.extraction import JobProfile, analyze_job, canonical_skill, protected_lines
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Application,
    CandidateDecision,
    Confidence,
    Importance,
    Job,
    JobRequirement,
    JobStatus,
    MatchResult,
    RequirementKind,
    Skill,
    Source,
)
from app.schemas.jobs import (
    JobCreate,
    JobDetail,
    JobSummary,
    JobUpdate,
    RequirementInput,
    RequirementResponse,
)
from app.schemas.matching import DecisionCounts
from app.services import audit, stale
from app.services import skills as skill_service


class TitleNotFoundError(Exception):
    """No title was given and the description does not state one."""


class UnknownRequirementError(Exception):
    """An edit named a requirement that is not part of this job."""


def create(db: Session, owner_id: uuid.UUID, data: JobCreate) -> Job:
    profile = analyze_job(data.description)
    title = data.title or (profile.title and profile.title.value)
    if not title:
        raise TitleNotFoundError
    job = Job(owner_id=owner_id, title=title, description=data.description)
    job.requirements = _extracted(db, profile)
    db.add(job)
    db.flush()
    audit.record(db, owner_id, "job.created", job.id)
    db.commit()
    return job


def analyze(db: Session, job: Job) -> None:
    """Read the description again, replacing every requirement."""
    job.requirements = _extracted(db, analyze_job(job.description))
    job.requirements_outdated = False
    stale.mark_scores(db, MatchResult.job_id == job.id)
    audit.record(db, job.owner_id, "job.analyzed", job.id)
    db.commit()


def update(db: Session, job: Job, changes: JobUpdate) -> None:
    if changes.description and changes.description != job.description:
        job.description = changes.description
        job.requirements_outdated = True
    if changes.title and changes.title != job.title:
        job.title = changes.title
        stale.mark_scores(db, MatchResult.job_id == job.id)
    if changes.status:
        job.status = changes.status
    audit.record(db, job.owner_id, "job.edited", job.id)
    db.commit()


def delete(db: Session, job: Job) -> None:
    audit.record(db, job.owner_id, "job.deleted", job.id)
    db.delete(job)
    db.commit()


def _skills_by_name(db: Session, names: Iterable[str]) -> dict[str, Skill]:
    return {skill.name.lower(): skill for skill in skill_service.get_or_create(db, names)}


def _extracted(db: Session, profile: JobProfile) -> list[JobRequirement]:
    found = profile.requirements
    skills = _skills_by_name(db, (name for item in found for name in item.skills))
    return [
        JobRequirement(
            kind=RequirementKind(item.kind),
            importance=Importance(item.importance),
            text=item.text,
            position=position,
            minimum_years=item.minimum_years,
            skills=[skills[name.lower()] for name in item.skills],
            evidence=item.evidence,
            confidence=Confidence(item.confidence),
            source=Source.EXTRACTED,
        )
        for position, item in enumerate(found)
    ]


def _canonical(name: str) -> str:
    known = canonical_skill(name)
    return known.name if known else name


def replace_requirements(db: Session, job: Job, inputs: list[RequirementInput]) -> None:
    """Update requirements that have an id, add those that do not, and drop the rest."""
    current = {item.id: item for item in job.requirements}
    skills = _skills_by_name(db, (name for entry in inputs for name in entry.skills))
    result = []
    for position, entry in enumerate(inputs):
        chosen = list(
            dict.fromkeys(skills[_canonical(name).strip().lower()] for name in entry.skills)
        )
        is_skill = entry.kind == RequirementKind.SKILL
        values = {
            "kind": entry.kind,
            "importance": entry.importance,
            "text": " or ".join(skill.name for skill in chosen) if is_skill else entry.text,
            "minimum_years": None
            if entry.minimum_years is None
            else Decimal(str(entry.minimum_years)),
        }
        if entry.id is None:
            item = JobRequirement(source=Source.EDITED, skills=chosen, **values)
        else:
            item = current.pop(entry.id, None)
            if item is None:
                raise UnknownRequirementError
            same_skills = {skill.id for skill in item.skills} == {skill.id for skill in chosen}
            if is_skill and same_skills:
                values["text"] = item.text  # only the order of the alternatives differs
            if not same_skills or any(getattr(item, k) != value for k, value in values.items()):
                for name, value in values.items():
                    setattr(item, name, value)
                item.skills = chosen
                item.source, item.confidence = Source.EDITED, None
        item.position = position
        result.append(item)
    job.requirements = result
    stale.mark_scores(db, MatchResult.job_id == job.id)
    audit.record(db, job.owner_id, "job.requirements_edited", job.id)
    db.commit()


def confirm_requirement(db: Session, job: Job, requirement_id: uuid.UUID) -> None:
    """The recruiter compared a requirement with the description and says that it is right."""
    item = next((item for item in job.requirements if item.id == requirement_id), None)
    if item is None:
        raise UnknownRequirementError
    if item.confidence == Confidence.LOW:
        item.confidence = Confidence.HIGH
        # How sure a score is depends on how many of the requirements were unclear.
        stale.mark_scores(db, MatchResult.job_id == job.id)
    audit.record(db, job.owner_id, "job.requirement_confirmed", job.id)
    db.commit()


def _decisions(db: Session, job_ids: list[uuid.UUID]) -> dict[uuid.UUID, DecisionCounts]:
    """How far the review of each job is, counted over everyone with a score."""
    counts = {job_id: DecisionCounts(none=0, shortlist=0, maybe=0, no=0) for job_id in job_ids}
    rows = db.execute(
        select(MatchResult.job_id, CandidateDecision.decision, func.count())
        .outerjoin(
            CandidateDecision,
            and_(
                CandidateDecision.job_id == MatchResult.job_id,
                CandidateDecision.candidate_id == MatchResult.candidate_id,
            ),
        )
        .where(MatchResult.job_id.in_(job_ids), MatchResult.is_current)
        .group_by(MatchResult.job_id, CandidateDecision.decision)
    )
    for job_id, decision, number in rows:
        setattr(counts[job_id], decision or "none", number)
    return counts


def list_page(
    db: Session, owner_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[JobSummary], int]:
    mine = Job.owner_id == owner_id
    total = db.scalar(select(func.count()).select_from(Job).where(mine)) or 0
    jobs = db.scalars(
        select(Job)
        .where(mine)
        .order_by(Job.created_at.desc(), Job.id)
        .limit(limit)
        .offset(offset)
        .options(selectinload(Job.requirements))
    ).all()
    decisions = _decisions(db, [job.id for job in jobs])
    return [
        JobSummary(
            id=job.id,
            title=job.title,
            status=JobStatus(job.status),
            required_skills=[
                item.text
                for item in job.requirements
                if item.kind == RequirementKind.SKILL and item.importance == Importance.REQUIRED
            ],
            decisions=decisions[job.id],
            created_at=job.created_at,
        )
        for job in jobs
    ], total


def detail(db: Session, job: Job) -> JobDetail:
    requirements = db.scalars(
        select(JobRequirement)
        .where(JobRequirement.job_id == job.id)
        .order_by(JobRequirement.position)
        .options(selectinload(JobRequirement.skills))
    )
    return JobDetail(
        id=job.id,
        title=job.title,
        description=job.description,
        status=job.status,
        requirements=[
            RequirementResponse(
                id=item.id,
                kind=item.kind,
                importance=item.importance,
                text=item.text,
                skills=[skill.name for skill in item.skills],
                minimum_years=item.minimum_years,
                evidence=item.evidence,
                confidence=item.confidence,
                source=item.source,
            )
            for item in requirements
        ],
        requirements_outdated=job.requirements_outdated,
        left_out=protected_lines(job.description),
        applicants=db.scalar(
            select(func.count()).select_from(Application).where(Application.job_id == job.id)
        ),
        created_at=job.created_at,
    )
