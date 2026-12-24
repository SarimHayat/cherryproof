import uuid
from datetime import datetime
from typing import Annotated

from cherryproof_nlp.extraction import mentions_protected_characteristic
from cherryproof_nlp.extraction.job import MAX_REQUIREMENTS
from pydantic import BaseModel, Field, model_validator

from app.models import Importance, JobStatus, RequirementKind
from app.schemas.candidates import Evidence
from app.schemas.matching import DecisionCounts
from app.schemas.text import line, paragraph

MAX_DESCRIPTION = 20_000


class RequirementResponse(Evidence):
    id: uuid.UUID
    kind: RequirementKind = Field(
        description="`technical` also holds requirements that fit no other kind"
    )
    importance: Importance
    text: str
    skills: list[str] = Field(description="Alternatives: having any one of them is enough")
    minimum_years: float | None


class JobSummary(BaseModel):
    id: uuid.UUID
    title: str
    status: JobStatus
    required_skills: list[str]
    decisions: DecisionCounts
    created_at: datetime


class JobList(BaseModel):
    items: list[JobSummary]
    total: int


class JobDetail(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    status: JobStatus
    requirements: list[RequirementResponse]
    requirements_outdated: bool = Field(
        description="True when the description changed after the requirements were read from it"
    )
    left_out: list[str] = Field(
        description="Sentences ignored because they ask for personal characteristics"
    )
    applicants: int
    created_at: datetime


class JobCreate(BaseModel):
    title: line(200) | None = Field(
        default=None, description="Leave out to read it from the description"
    )
    description: paragraph(MAX_DESCRIPTION)


class JobUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    title: line(200) | None = None
    description: paragraph(MAX_DESCRIPTION) | None = None
    status: JobStatus | None = None


class RequirementInput(BaseModel):
    id: uuid.UUID | None = Field(default=None, description="Leave out to add a new requirement")
    kind: RequirementKind
    importance: Importance = Importance.REQUIRED
    text: line(500) | None = Field(default=None, description="Not used for skills")
    skills: Annotated[list[line(120)], Field(max_length=20)] = []
    minimum_years: Annotated[float, Field(ge=0, le=60, multiple_of=0.5)] | None = None

    @model_validator(mode="after")
    def _consistent(self):
        if self.kind == RequirementKind.SKILL:
            if not self.skills:
                raise ValueError("Enter at least one skill.")
        elif not self.text:
            raise ValueError("Describe this requirement.")
        if self.skills and self.kind not in (RequirementKind.SKILL, RequirementKind.EXPERIENCE):
            raise ValueError("Only skill and experience requirements can list skills.")
        if self.minimum_years is not None and self.kind != RequirementKind.EXPERIENCE:
            raise ValueError("Only experience requirements can have a number of years.")
        if any(mentions_protected_characteristic(t) for t in (self.text or "", *self.skills)):
            raise ValueError(
                "This mentions a personal characteristic, such as age, gender or nationality. "
                "Cherryproof does not use those."
            )
        return self


class RequirementsUpdate(BaseModel):
    """The whole list, in order. Requirements that are missing from it are removed."""

    requirements: Annotated[list[RequirementInput], Field(max_length=MAX_REQUIREMENTS)]
