"""All tables. Importing this package registers every model with Base.metadata."""

from app.models.base import Base, Confidence, DatePrecision, Source
from app.models.candidate import (
    Application,
    Candidate,
    CandidateSkill,
    Education,
    Resume,
    ResumeStatus,
    WorkExperience,
)
from app.models.job import Importance, Job, JobRequirement, JobStatus, RequirementKind
from app.models.match import (
    ComponentName,
    Embedding,
    MatchComponent,
    MatchResult,
    ScoringSettings,
)
from app.models.skill import Skill, SkillAlias
from app.models.user import AuditLog, RefreshToken, User

__all__ = [
    "Application",
    "AuditLog",
    "Base",
    "Candidate",
    "CandidateSkill",
    "ComponentName",
    "Confidence",
    "DatePrecision",
    "Education",
    "Embedding",
    "Importance",
    "Job",
    "JobRequirement",
    "JobStatus",
    "MatchComponent",
    "MatchResult",
    "RefreshToken",
    "RequirementKind",
    "Resume",
    "ResumeStatus",
    "ScoringSettings",
    "Skill",
    "SkillAlias",
    "Source",
    "User",
    "WorkExperience",
]
