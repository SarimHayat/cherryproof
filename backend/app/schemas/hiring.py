import uuid
from datetime import datetime
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import HiringStage
from app.schemas.text import paragraph


class HiringPerson(BaseModel):
    """Someone on the shortlist for a job."""

    candidate_id: uuid.UUID
    candidate_name: str | None
    latest_title: str | None
    match_id: uuid.UUID | None = Field(description="Empty when there is no score for this job")
    score: float | None = Field(description="Relevance to the job description, from 0 to 1")
    stage: HiringStage
    since: datetime = Field(description="When they came to this stage")
    last_activity: datetime = Field(description="The newest note or move")
    interview_at: datetime | None
    latest_note: str | None


class HiringBoard(BaseModel):
    people: list[HiringPerson] = Field(
        description="Everyone on the shortlist: interviews by date, others with a high score first"
    )


class AgendaPerson(HiringPerson):
    job_id: uuid.UUID
    job_title: str


class Agenda(BaseModel):
    """What to look at today, from the boards of all jobs."""

    people: list[AgendaPerson] = Field(
        description="People with an interview that has been or is in the next eight days, "
        "and people for whom nothing was noted or moved for five days"
    )


class HiringEntryResponse(BaseModel):
    """A note, or a move to another stage."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    note: str | None
    stage: HiringStage | None = Field(description="Where they were moved to. Empty for a note")
    created_at: datetime


class HiringDetail(HiringPerson):
    email: str | None
    phone: str | None
    resume_id: uuid.UUID | None = Field(description="The newest resume")
    shortlisted_at: datetime
    entries: list[HiringEntryResponse] = Field(description="Newest first")


class HiringChange(BaseModel):
    """Leave out what should stay as it is."""

    stage: HiringStage | None = None
    interview_at: AwareDatetime | None = Field(
        default=None, description="With a time zone. Send null to remove the date"
    )

    @field_validator("interview_at")
    @classmethod
    def _plausible(cls, value: datetime | None) -> datetime | None:
        if value and not 2000 <= value.year <= 2100:
            raise ValueError("Enter a year from 2000 to 2100.")
        return value

    @model_validator(mode="after")
    def _something(self) -> Self:
        if not self.stage and "interview_at" not in self.model_fields_set:
            raise ValueError("Send a stage or an interview date.")
        return self


class NoteAdd(BaseModel):
    text: paragraph(2000)
