from dataclasses import dataclass
from typing import Literal

from talentmatch_nlp.extraction.dates import DateRange

Confidence = Literal["high", "medium", "low"]


@dataclass(frozen=True)
class Found:
    value: str
    evidence: str
    confidence: Confidence


@dataclass(frozen=True)
class Job:
    title: str | None
    company: str | None
    dates: DateRange | None
    description: str | None
    evidence: str
    confidence: Confidence


@dataclass(frozen=True)
class Education:
    institution: str | None
    degree: str | None
    field_of_study: str | None
    dates: DateRange | None
    evidence: str
    confidence: Confidence
