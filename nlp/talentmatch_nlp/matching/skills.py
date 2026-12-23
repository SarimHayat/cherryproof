"""How many of the skills a job asks for does the resume show?"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from talentmatch_nlp.extraction import JobProfile, ResumeProfile, canonical_skill

# When a job has both kinds, required skills decide three quarters of the score.
REQUIRED_SHARE = 0.75


# Holding one of these jobs shows the skill, even when the resume never names it.
_SHOWN_BY_TITLE = {
    "data analyst": "Data Analysis",
    "business analyst": "Business Analysis",
    "financial analyst": "Financial Analysis",
    "project manager": "Project Management",
    "product manager": "Product Management",
    "program manager": "Program Management",
    "programme manager": "Program Management",
    "account manager": "Account Management",
    "accountant": "Accounting",
    "bookkeeper": "Bookkeeping",
    "auditor": "Auditing",
    "recruiter": "Recruitment",
    "technical writer": "Technical Writing",
    "ux designer": "UX Design",
    "ui designer": "UI Design",
    "devops engineer": "DevOps",
    "machine learning engineer": "Machine Learning",
}


@dataclass(frozen=True)
class SkillCheck:
    requirement: str
    importance: Literal["required", "preferred"]
    found: str | None  # the skill that meets it
    evidence: str | None  # the resume line that shows it


@dataclass(frozen=True)
class SkillsDetail:
    checks: tuple[SkillCheck, ...]


def blend(scores: Iterable[tuple[str, float]]) -> float | None:
    """Average (importance, score) pairs. Required ones count for more. None without any pairs."""
    groups: dict[str, list[float]] = {}
    for importance, score in scores:
        groups.setdefault(importance, []).append(score)
    averages = {importance: sum(group) / len(group) for importance, group in groups.items()}
    if len(averages) < 2:
        return next(iter(averages.values()), None)
    return REQUIRED_SHARE * averages["required"] + (1 - REQUIRED_SHARE) * averages["preferred"]


def standard_name(skill: str) -> str:
    known = canonical_skill(skill)
    return (known.name if known else skill.strip()).lower()


def shown_by_title(skill: str, title: str | None) -> bool:
    name = standard_name(skill)
    return any(
        name == shown.lower() and phrase(job).search(title or "")
        for job, shown in _SHOWN_BY_TITLE.items()
    )


def phrase(skill: str) -> re.Pattern[str]:
    words = r"[\s-]+".join(re.escape(word) for word in skill.split())
    return re.compile(rf"(?<!\w){words}(?!\w)", re.IGNORECASE)


def _line_with(skill: str, text: str) -> str | None:
    """Look for a skill the dictionary does not know, such as one the recruiter typed."""
    if canonical_skill(skill):
        return None  # already looked for when the resume was read, with better rules
    pattern = phrase(skill)
    return next((line.strip()[:300] for line in text.splitlines() if pattern.search(line)), None)


def compare_skills(
    job: JobProfile, resume: ResumeProfile, resume_text: str = ""
) -> tuple[float | None, SkillsDetail]:
    held = {standard_name(skill.name): skill for skill in resume.skills}
    checks = []
    for item in job.requirements:
        if item.kind != "skill":
            continue
        found = evidence = None
        for name in item.skills:  # alternatives: the first one that is found is enough
            if skill := held.get(standard_name(name)):
                found, evidence = skill.name, skill.evidence or None
            elif title := next((r.title for r in resume.jobs if shown_by_title(name, r.title)), 0):
                found, evidence = name, title
            elif line := _line_with(name, resume_text):
                found, evidence = name, line
            if found:
                break
        checks.append(SkillCheck(item.text, item.importance, found, evidence))
    score = blend((check.importance, float(check.found is not None)) for check in checks)
    return score, SkillsDetail(tuple(checks))
