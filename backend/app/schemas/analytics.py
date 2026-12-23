import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.models import JobStatus
from app.schemas.candidates import SkillCount


class ExperienceBand(BaseModel):
    from_years: int
    to_years: int | None = Field(description="Not included in the band. Empty for the last band")
    candidates: int


class JobApplicants(BaseModel):
    job_id: uuid.UUID
    title: str
    status: JobStatus
    applicants: int


class JobCounts(BaseModel):
    draft: int
    open: int
    closed: int


class Period(BaseModel):
    start: date
    applications: int


class Overview(BaseModel):
    """Counts of what is in the database right now. Nothing is estimated."""

    candidates: int
    jobs: JobCounts
    applications: int
    skills: list[SkillCount] = Field(description="The most common ones, highest first")
    experience: list[ExperienceBand]
    unknown_experience: int = Field(description="Candidates without usable job dates")
    applicants_per_job: list[JobApplicants] = Field(description="Highest first")
    jobs_not_shown: int = Field(description="Jobs that did not fit in the list above")
    period: Literal["week", "month", "year"]
    trend: list[Period] = Field(description="Every period until today, also empty ones")


class ScoreBand(BaseModel):
    from_percent: int
    to_percent: int
    scores: int


class SkillCoverage(BaseModel):
    requirement: str
    found: int = Field(description="Scored candidates whose resume shows it")
    candidates: int = Field(description="Scored candidates it was looked for in")


class MatchingOverview(BaseModel):
    """Based on the newest score of each candidate for each job."""

    scores: int
    outdated: int = Field(description="How many of them are out of date")
    distribution: list[ScoreBand]
    coverage: list[SkillCoverage] = Field(description="Required skills, least covered first")
    requirements: int = Field(description="Number of different required skills")
