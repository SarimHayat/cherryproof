"""Combines the comparisons into one explained score.

The score describes how relevant a resume is to a job description. It is not a hiring
recommendation.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Literal

from cherryproof_nlp.extraction import JobProfile, ResumeProfile
from cherryproof_nlp.matching.experience import (
    ExperienceDetail,
    compare_experience,
    experience_texts,
    hold_back,
)
from cherryproof_nlp.matching.model import MODEL_NAME, MODEL_REVISION, Vector
from cherryproof_nlp.matching.semantic import SemanticDetail, compare_meaning
from cherryproof_nlp.matching.skills import SkillsDetail, compare_skills
from cherryproof_nlp.matching.texts import job_chunks, resume_chunks
from cherryproof_nlp.matching.tfidf import TfidfDetail, compare_words

# Raise the number whenever a change can alter scores, so older results are known to be out of date.
ENGINE_VERSION = f"3/{MODEL_NAME.rsplit('/', 1)[-1]}@{MODEL_REVISION[:7]}"

ComponentName = Literal["skills", "semantic", "experience", "tfidf"]
Confidence = Literal["high", "medium", "low"]
ConfidenceReason = Literal[
    "empty_resume",
    "few_skills_requested",
    "unchecked_requirements",
    "unclear_resume",
    "missing_dates",
    "approximate_dates",
    "component_not_applicable",
]


class NothingToMatchError(Exception):
    """None of the components with a weight can be measured for this job."""


@dataclass(frozen=True)
class Weights:
    """Percentages. The defaults are a starting point, not validated hiring criteria."""

    skills: int = 40
    semantic: int = 35
    experience: int = 25
    tfidf: int = 0

    def __post_init__(self) -> None:
        values = (self.skills, self.semantic, self.experience, self.tfidf)
        if min(values) < 0 or sum(values) != 100:
            raise ValueError("Weights must be zero or more and add up to 100.")


@dataclass(frozen=True)
class Component:
    name: ComponentName
    score: float | None  # None when the job gives this component nothing to measure
    weight: float  # the share actually used, from 0 to 1


@dataclass(frozen=True)
class Match:
    score: float
    components: tuple[Component, ...]
    confidence: Confidence
    confidence_reasons: tuple[ConfidenceReason, ...]
    skills: SkillsDetail
    semantic: SemanticDetail
    experience: ExperienceDetail
    tfidf: TfidfDetail


def job_texts(job: JobProfile) -> list[str]:
    """Every text on the job's side that needs a vector."""
    return list(dict.fromkeys(job_chunks(job) + experience_texts(job)))


def resume_texts(resume: ResumeProfile) -> list[str]:
    """Every text on the resume's side that needs a vector."""
    titles = [role.title for role in resume.jobs if role.title]
    return list(dict.fromkeys(resume_chunks(resume) + titles))


def match(
    job: JobProfile,
    resume: ResumeProfile,
    vectors: Mapping[str, Vector],
    weights: Weights,
    today: date,
    resume_text: str = "",
) -> Match:
    """Compare one resume with one job.

    `vectors` must hold every text from `job_texts` and `resume_texts`. `resume_text` is the
    original text, searched only for skills that are not in the dictionary.
    """
    wanted, offered = job_chunks(job), resume_chunks(resume)
    skills_score, skills = compare_skills(job, resume, resume_text)
    semantic_score, semantic = compare_meaning(wanted, offered, vectors)
    _, years = compare_experience(job, resume, vectors, today)
    experience_score, experience = hold_back(years, skills_score)
    tfidf_score, tfidf = compare_words(wanted, offered)
    components = combine(
        {
            "skills": skills_score,
            "semantic": semantic_score,
            "experience": experience_score,
            "tfidf": tfidf_score,
        },
        weights,
    )
    reasons = _doubts(job, resume, components, experience, weights)
    return Match(
        score=min(1.0, sum(item.weight * (item.score or 0.0) for item in components)),
        components=components,
        confidence=_confidence(reasons),
        confidence_reasons=reasons,
        skills=skills,
        semantic=semantic,
        experience=experience,
        tfidf=tfidf,
    )


def combine(
    scores: Mapping[ComponentName, float | None], weights: Weights
) -> tuple[Component, ...]:
    """Share the weight of components that cannot be measured among the ones that can."""
    chosen: dict[ComponentName, int] = {name: getattr(weights, name) for name in scores}
    usable = sum(chosen[name] for name, score in scores.items() if score is not None)
    if not usable:
        raise NothingToMatchError
    return tuple(
        Component(name, score, chosen[name] / usable if score is not None else 0.0)
        for name, score in scores.items()
    )


def _doubts(
    job: JobProfile,
    resume: ResumeProfile,
    components: tuple[Component, ...],
    experience: ExperienceDetail,
    weights: Weights,
) -> tuple[ConfidenceReason, ...]:
    def often_unsure(items: list) -> bool:
        unsure = sum(item.confidence == "low" for item in items)
        return unsure > 0 and unsure * 3 >= len(items)

    wanted = [item for item in job.requirements if item.kind == "skill"]
    # Only roles that count can change the result, so only their dates matter.
    counted = [role for check in experience.checks for role in check.roles if role.counts]
    by_year = {
        (job.title, job.company)
        for job in resume.jobs
        if job.dates and job.dates.precision == "year"
    }
    found: dict[ConfidenceReason, bool] = {
        "empty_resume": not resume.skills and not resume.jobs,
        "few_skills_requested": len(wanted) < 3,
        "unchecked_requirements": often_unsure(wanted),
        "unclear_resume": often_unsure([*resume.skills, *resume.jobs]),
        "missing_dates": any(role.months is None for role in counted),
        "approximate_dates": any((role.title, role.company) in by_year for role in counted),
        "component_not_applicable": any(
            item.score is None and getattr(weights, item.name) for item in components
        ),
    }
    return tuple(reason for reason, applies in found.items() if applies)


def _confidence(reasons: tuple[ConfidenceReason, ...]) -> Confidence:
    """How much there was to go on. A rule, not a probability."""
    if "empty_resume" in reasons or len(reasons) >= 3:
        return "low"
    return "medium" if reasons else "high"
