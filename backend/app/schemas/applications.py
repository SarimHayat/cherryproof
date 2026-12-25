import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

from app.models import Confidence, Decision, HiringStage, JobStatus


class ApplicantsAdd(BaseModel):
    candidate_ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=100)]
    applied_on: date | None = Field(default=None, description="Leave out for today")

    @field_validator("applied_on")
    @classmethod
    def _plausible(cls, value: date | None) -> date | None:
        # One day of room, because it can already be tomorrow where the recruiter is.
        if value and value > datetime.now(UTC).date() + timedelta(days=1):
            raise ValueError("The date cannot be in the future.")
        if value and value.year < 2000:
            raise ValueError("Enter a date after 1999.")
        return value


class ApplicantsAdded(BaseModel):
    added: int
    already_there: int


class DecisionChange(BaseModel):
    decision: Decision | None = Field(description="Send null to take a decision back")


class DecisionsChange(DecisionChange):
    """The same decision about several people."""

    candidate_ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=500)]


class DecisionsChanged(BaseModel):
    changed: int = Field(description="How many had another decision, or none, before")
    off_the_shortlist: int = Field(
        description="How many of them left the hiring board. Their stage and notes are kept"
    )


class PastScore(BaseModel):
    id: uuid.UUID
    score: float = Field(description="Relevance to the job description, from 0 to 1")
    confidence: Confidence
    created_at: datetime


class CandidateJob(BaseModel):
    """One job this candidate applied for or was compared with."""

    job_id: uuid.UUID
    job_title: str
    job_status: JobStatus
    applied_on: date | None = Field(description="Empty when they did not apply")
    decision: Decision | None = Field(description="What you decided. Empty until you do")
    stage: HiringStage | None = Field(
        description="How far they are on the hiring board. Empty when they are not on it"
    )
    is_outdated: bool = Field(description="True when something changed since the newest score")
    scores: list[PastScore] = Field(description="Newest first")
