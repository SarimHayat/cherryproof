"""Turns resume text into structured details, each with the line it came from.

Everything here is rule-based. A detail the rules cannot find stays empty: nothing is guessed to
fill a gap. Age, gender, nationality and similar details are deliberately never extracted.
"""

import re
from dataclasses import dataclass, field, replace
from typing import Literal

from cherryproof_nlp.extraction.contact import find_contact
from cherryproof_nlp.extraction.dates import DateRange
from cherryproof_nlp.extraction.education import find_education
from cherryproof_nlp.extraction.experience import find_jobs
from cherryproof_nlp.extraction.lines import bounded_lines
from cherryproof_nlp.extraction.records import Education, Found, Job
from cherryproof_nlp.extraction.sections import Sections, split_sections
from cherryproof_nlp.extraction.skills import SkillHit, find_skills
from cherryproof_nlp.extraction.tagging import Tagger

__all__ = ["Education", "Found", "Job", "ResumeProfile", "SkillMention", "extract_profile"]

Confidence = Literal["high", "medium", "low"]


@dataclass(frozen=True)
class SkillMention:
    name: str
    category: str
    evidence: str
    confidence: Confidence


@dataclass(frozen=True)
class ResumeProfile:
    full_name: Found | None = None
    email: Found | None = None
    phone: Found | None = None
    location: Found | None = None
    summary: Found | None = None
    skills: list[SkillMention] = field(default_factory=list)
    education: list[Education] = field(default_factory=list)
    jobs: list[Job] = field(default_factory=list)

    @property
    def date_ranges(self) -> list[DateRange]:
        return [job.dates for job in self.jobs if job.dates]


def extract_profile(
    text: str, used_ocr: bool = False, tagger: Tagger | None = None
) -> ResumeProfile:
    sections = split_sections("\n".join(bounded_lines(text)))
    contact = find_contact(sections)
    summary = " ".join(" ".join(sections.get("summary")).split())
    profile = ResumeProfile(
        **contact,
        summary=Found(summary[:2000], summary[:300], "high") if summary else None,
        skills=_skills(sections),
        education=find_education(sections.get("education"), tagger),
        jobs=find_jobs(sections.get("experience"), tagger),
    )
    return _less_certain(profile) if used_ocr else profile


def _skills(sections: Sections) -> list[SkillMention]:
    """Prefer evidence of use at work over a bare list, and a list over a passing mention."""
    mentions: dict[str, SkillMention] = {}

    def add(hits: list[SkillHit], confidence: Confidence) -> None:
        for hit in hits:
            evidence = re.sub(r"^• ", "", hit.line).replace("\t", "  ")[:300]
            mentions.setdefault(
                hit.skill.name,
                SkillMention(hit.skill.name, hit.skill.category, evidence, confidence),
            )

    add(find_skills(sections.get("experience", "projects")), "high")
    add(find_skills(sections.get("skills"), in_skill_list=True), "high")
    add(find_skills(sections.get("certifications")), "high")
    add(find_skills(sections.get("summary", "education", "preamble")), "medium")
    return sorted(mentions.values(), key=lambda mention: mention.name.lower())


def _less_certain(profile: ResumeProfile) -> ResumeProfile:
    """OCR misreads characters, so nothing it produced is certain. Contact details suffer most."""

    def lower(item):
        return item and replace(item, confidence="medium" if item.confidence == "high" else "low")

    def low(item):
        return item and replace(item, confidence="low")

    return replace(
        profile,
        full_name=low(profile.full_name),
        email=low(profile.email),
        phone=low(profile.phone),
        location=low(profile.location),
        summary=lower(profile.summary),
        skills=[lower(item) for item in profile.skills],
        education=[lower(item) for item in profile.education],
        jobs=[lower(item) for item in profile.jobs],
    )
