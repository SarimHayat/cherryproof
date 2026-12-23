import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator
from talentmatch_nlp.matching.engine import ConfidenceReason
from talentmatch_nlp.matching.experience import ExperienceDetail
from talentmatch_nlp.matching.semantic import SemanticDetail
from talentmatch_nlp.matching.skills import SkillsDetail
from talentmatch_nlp.matching.tfidf import TfidfDetail

from app.models import ComponentName, Confidence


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


class MatchList(BaseModel):
    items: list[MatchSummary]
    total: int
    candidates: int = Field(description="How many candidates you have, scored or not")
    to_score: int = Field(description="Candidates whose score is missing or out of date")
    weights: ScoringWeights


class MatchDetail(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    candidate_id: uuid.UUID
    candidate_name: str | None
    score: float = Field(description="Relevance to the job description, from 0 to 1")
    components: list[ComponentScore]
    confidence: Confidence = Field(description="How much information there was. Not a probability")
    confidence_reasons: list[ConfidenceReason]
    weights: ScoringWeights = Field(description="The weights chosen when this was calculated")
    skills: SkillsDetail
    semantic: SemanticDetail
    experience: ExperienceDetail
    tfidf: TfidfDetail
    is_outdated: bool = Field(description="True when something changed since this was calculated")
    created_at: datetime
