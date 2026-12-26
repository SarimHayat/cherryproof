"""How much of the experience a job asks for is relevant experience?

A year only counts if the job held in that year fits the requirement. Every role is judged on its
own, and the reason is kept so the recruiter can disagree with it.

Years alone say little: a long career can still miss most of what a job needs. So they count only as
far as the skills match.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from typing import Literal

from cherryproof_nlp.extraction import (
    Job,
    JobProfile,
    Requirement,
    ResumeProfile,
    canonical_skill,
    month_span,
)
from cherryproof_nlp.extraction.skills import find_skills
from cherryproof_nlp.matching.model import Vector
from cherryproof_nlp.matching.skills import blend, phrase, shown_by_title, standard_name

# Cosine similarity between short titles. Chosen by looking at examples such as "Data Analyst" with
# "Data Scientist" (0.81) and with "Staff Nurse" (0.21). They have not been validated.
CLOSE = 0.65
RELATED = 0.50

Reason = Literal["skill", "skill_title", "job_title", "related_job_title", "unrelated"]


@dataclass(frozen=True)
class RoleCheck:
    title: str | None
    company: str | None
    months: int | None  # None when the dates do not say
    counts: float  # the share of each month that counts: 1, 0.5 or 0
    reason: Reason
    match: str | None  # the skill or job title behind the decision


@dataclass(frozen=True)
class ExperienceCheck:
    requirement: str
    importance: Literal["required", "preferred"]
    needed_years: float
    relevant_years: float
    roles: tuple[RoleCheck, ...]


@dataclass(frozen=True)
class ExperienceDetail:
    """The part's score is `years_score` times `skills_score`. Results of older versions have
    neither, because there the years always counted in full."""

    checks: tuple[ExperienceCheck, ...]
    years_score: float | None = None  # the share of the years asked for, from 0 to 1
    skills_score: float | None = None  # None when the job names no skills: nothing to hold back


def _mentions(role: Job, skill: str) -> bool:
    if shown_by_title(skill, role.title):
        return True
    lines = [role.title or "", *(role.description or "").splitlines()]
    known = canonical_skill(skill)
    if known is None:
        return any(phrase(skill).search(line) for line in lines)
    return standard_name(skill) in {hit.skill.name.lower() for hit in find_skills(lines)}


def _judge(
    role: Job, wanted: Requirement, job_title: str | None, vectors: Mapping[str, Vector]
) -> tuple[float, Reason, str | None]:
    def similarity(text: str | None) -> float:
        return float(vectors[text] @ vectors[role.title]) if text and role.title else 0.0

    for skill in wanted.skills:
        if _mentions(role, skill):
            return 1.0, "skill", skill
    if wanted.skills:
        closest = max(wanted.skills, key=similarity)
        if similarity(closest) >= RELATED:
            return 1.0, "skill_title", closest
        # A similar job that never mentions the skill is weaker evidence.
        if similarity(job_title) >= RELATED:
            return 0.5, "related_job_title", job_title
    elif similarity(job_title) >= CLOSE:
        return 1.0, "job_title", job_title
    elif similarity(job_title) >= RELATED:
        return 0.5, "related_job_title", job_title
    return 0.0, "unrelated", None


def experience_texts(job: JobProfile) -> list[str]:
    """Texts on the job's side that role titles are compared with."""
    skills = [s for item in job.requirements if item.kind == "experience" for s in item.skills]
    return ([job.title.value] if job.title else []) + skills


def compare_experience(
    job: JobProfile, resume: ResumeProfile, vectors: Mapping[str, Vector], today: date
) -> tuple[float | None, ExperienceDetail]:
    """How much of the years asked for is there, whatever the skills are."""
    title = job.title.value if job.title else None
    checks = []
    for item in job.requirements:
        # "Experience in retail" without a number cannot be measured in years.
        if item.kind != "experience" or not item.minimum_years:
            continue
        roles = []
        months: dict[int, float] = {}
        for role in resume.jobs:
            counts, reason, match = _judge(role, item, title, vectors)
            span = month_span(role.dates, today) if role.dates else None
            for month in range(*span) if span else ():
                # Two jobs in the same month still make one month. The more relevant one counts.
                months[month] = max(months.get(month, 0.0), counts)
            length = span[1] - span[0] if span else None
            roles.append(RoleCheck(role.title, role.company, length, counts, reason, match))
        needed = float(item.minimum_years)
        relevant = sum(months.values()) / 12
        checks.append(ExperienceCheck(item.text, item.importance, needed, relevant, tuple(roles)))
    score = blend((c.importance, min(1.0, c.relevant_years / c.needed_years)) for c in checks)
    return score, ExperienceDetail(tuple(checks), years_score=score)


def hold_back(
    detail: ExperienceDetail, skills_score: float | None
) -> tuple[float | None, ExperienceDetail]:
    """Let the years count only as far as the skills match."""
    if detail.years_score is None or skills_score is None:
        return detail.years_score, detail
    return detail.years_score * skills_score, replace(detail, skills_score=skills_score)
