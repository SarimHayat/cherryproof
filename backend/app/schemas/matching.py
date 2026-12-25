import uuid
from datetime import datetime

from cherryproof_nlp.matching.engine import ConfidenceReason
from cherryproof_nlp.matching.experience import ExperienceDetail
from cherryproof_nlp.matching.semantic import SemanticDetail
from cherryproof_nlp.matching.skills import SkillsDetail
from cherryproof_nlp.matching.tfidf import TfidfDetail
from pydantic import BaseModel, Field, model_validator

from app.models import ComponentName, Confidence, Decision, JobStatus


class ScoringWeights(BaseModel):
    """Percentages that add up to 100. A starting point, not validated hiring criteria."""

    skills: int = Field(ge=0, le=100)
    semantic: int = Field(ge=0, le=100)
    experience: int = Field(ge=0, le=100)
    tfidf: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def _complete(self):
        total = self.skills + self.semantic + self.experience + self.tfidf
        if total != 100:
            raise ValueError(f"The weights add up to {total}%. They must add up to 100%.")
        return self


class ScoringSettingsResponse(BaseModel):
    weights: ScoringWeights
    defaults: ScoringWeights


class ComponentScore(BaseModel):
    name: ComponentName
    score: float | None = Field(
        description="From 0 to 1, or empty when the job gives this part nothing to measure"
    )
    weight: float = Field(description="The share of the total this part had, from 0 to 1")


class MatchSummary(BaseModel):
    id: uuid.UUID
    candidate_id: uuid.UUID
    candidate_name: str | None
    latest_title: str | None
    score: float = Field(description="Relevance to the job description, from 0 to 1")
    components: list[ComponentScore]
    confidence: Confidence = Field(description="How much information there was. Not a probability")
    required_skills: int
    required_skills_found: int
    is_outdated: bool = Field(description="True when something changed since this was calculated")
    applied: bool = Field(description="True when this candidate applied for the job")
    decision: Decision | None = Field(description="What you decided. Empty until you do")


class DecisionCounts(BaseModel):
    """How many scored candidates are on each list. Search and list filters do not change these."""

    none: int = Field(description="Still to review")
    shortlist: int
    maybe: int
    no: int


class MatchList(BaseModel):
    items: list[MatchSummary]
    total: int
    candidates: int = Field(description="How many candidates you have, scored or not")
    applicants: int = Field(description="How many of them applied for this job, scored or not")
    decisions: DecisionCounts
    to_score: int = Field(description="Candidates whose score is missing or out of date")
    weights: ScoringWeights


class MatchDetail(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    candidate_id: uuid.UUID
    candidate_name: str | None
    latest_title: str | None
    decision: Decision | None = Field(description="What you decided. Empty until you do")
    score: float = Field(description="Relevance to the job description, from 0 to 1")
    components: list[ComponentScore]
    confidence: Confidence = Field(description="How much information there was. Not a probability")
    confidence_reasons: list[ConfidenceReason]
    weights: ScoringWeights = Field(description="The weights chosen when this was calculated")
    skills: SkillsDetail
    semantic: SemanticDetail
    experience: ExperienceDetail
    tfidf: TfidfDetail
    degrees: list[str] = Field(
        description="From the profile as it is now. Only their words count, in `semantic`"
    )
    is_newest: bool = Field(description="False once this candidate was scored again for this job")
    is_outdated: bool = Field(description="True when something changed since this was calculated")
    created_at: datetime


class ComparedCandidate(BaseModel):
    id: uuid.UUID
    full_name: str | None
    latest_title: str | None
    total_months: int = Field(description="Time worked, counting overlapping jobs once")
    total_is_approximate: bool
    degrees: list[str]
    match: MatchDetail | None = Field(
        description="Empty when there is no up-to-date score. Old scores would not be comparable"
    )


class Comparison(BaseModel):
    """Candidates measured against the same version of one job, with the same weights."""

    job_id: uuid.UUID
    job_title: str
    job_status: JobStatus
    candidates: list[ComparedCandidate] = Field(description="In the order they were asked for")
