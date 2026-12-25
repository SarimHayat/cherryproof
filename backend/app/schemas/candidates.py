import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.models import Confidence, Source
from app.schemas.auth import Email
from app.schemas.dates import PartialDate, to_date
from app.schemas.resumes import ResumeResponse
from app.schemas.text import line, paragraph


class Evidence(BaseModel):
    """Where a value came from. `evidence` is the matching text in the resume."""

    evidence: str | None
    confidence: Confidence | None
    source: Source


class SkillResponse(Evidence):
    id: uuid.UUID
    name: str
    category: str


class EducationResponse(Evidence):
    id: uuid.UUID
    institution: str | None
    degree: str | None
    field_of_study: str | None
    start: str | None
    end: str | None


class WorkResponse(Evidence):
    id: uuid.UUID
    title: str | None
    company: str | None
    start: str | None
    end: str | None
    is_current: bool
    description: str | None
    months: int | None = Field(description="Length of this job, if its dates allow it")


class CandidateSummary(BaseModel):
    id: uuid.UUID
    full_name: str | None
    location: str | None
    latest_title: str | None
    latest_company: str | None
    skills: list[str]
    total_months: int = Field(description="Time worked, counting overlapping jobs once")
    total_is_approximate: bool = Field(description="True when some dates give only a year")
    created_at: datetime


class CandidateList(BaseModel):
    items: list[CandidateSummary]
    total: int
    unknown_experience: int = Field(
        default=0,
        description="When filtering by experience: how many were left out because it is not known",
    )


class SkillCount(BaseModel):
    name: str
    candidates: int


class CandidateLink(BaseModel):
    id: uuid.UUID
    full_name: str | None


class CandidateDetail(BaseModel):
    id: uuid.UUID
    full_name: str | None
    email: str | None
    phone: str | None
    location: str | None
    summary: str | None
    field_evidence: dict[str, Evidence]
    skills: list[SkillResponse]
    education: list[EducationResponse]
    work_experience: list[WorkResponse]
    total_months: int = Field(description="Time worked, counting overlapping jobs once")
    total_is_approximate: bool = Field(description="True when some dates give only a year")
    resumes: list[ResumeResponse]
    same_email: list[CandidateLink] = Field(description="Other candidates with this address")
    created_at: datetime


class _Period(BaseModel):
    id: uuid.UUID | None = Field(default=None, description="Leave out to add a new entry")
    start: PartialDate | None = None
    end: PartialDate | None = None

    @model_validator(mode="after")
    def _in_order(self):
        if self.start and self.end and to_date(self.end) < to_date(self.start):
            raise ValueError("The end date is before the start date.")
        return self


class EducationInput(_Period):
    institution: line(255) | None = None
    degree: line(255) | None = None
    field_of_study: line(255) | None = None

    @model_validator(mode="after")
    def _not_empty(self):
        if not (self.institution or self.degree):
            raise ValueError("Enter a degree or an institution.")
        return self


class WorkInput(_Period):
    title: line(255) | None = None
    company: line(255) | None = None
    is_current: bool = False
    description: paragraph(5000) | None = None

    @model_validator(mode="after")
    def _consistent(self):
        if not (self.title or self.company):
            raise ValueError("Enter a job title or a company.")
        if self.is_current and self.end:
            raise ValueError("A current job cannot have an end date.")
        return self


class EntryConfirm(BaseModel):
    entry: uuid.UUID | Literal["full_name", "email", "phone", "location"] = Field(
        description="The id of a skill, job or education entry, or the name of a contact detail"
    )


class CandidateUpdate(BaseModel):
    """Only the fields that are sent are changed. A list replaces the whole list."""

    full_name: line(200) | None = None
    email: Email | None = None
    phone: line(50) | None = None
    location: line(200) | None = None
    summary: paragraph(5000) | None = None
    skills: Annotated[list[line(120)], Field(max_length=200)] = []
    education: Annotated[list[EducationInput], Field(max_length=50)] = []
    work_experience: Annotated[list[WorkInput], Field(max_length=100)] = []
