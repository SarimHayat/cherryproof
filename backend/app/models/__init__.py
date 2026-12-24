"""All tables. Importing this package registers every model with Base.metadata."""

from app.models.base import Base, Confidence, DatePrecision, Source
from app.models.candidate import (
    Application,
    Candidate,
    CandidateDecision,
    CandidateSkill,
    Decision,
    Education,
    Resume,
    ResumeStatus,
    WorkExperience,
)
from app.models.hiring import HiringEntry, HiringProgress, HiringStage
from app.models.job import Importance, Job, JobRequirement, JobStatus, RequirementKind
from app.models.match import (
    ComponentName,
    Embedding,
    MatchComponent,
    MatchResult,
    ScoringSettings,
)
from app.models.message import MessageKind, MessageText
from app.models.skill import Skill, SkillAlias
from app.models.user import AuditLog, RefreshToken, User

__all__ = [
    "Application",
    "AuditLog",
    "Base",
    "Candidate",
    "CandidateDecision",
    "CandidateSkill",
    "ComponentName",
    "Confidence",
    "DatePrecision",
    "Decision",
    "Education",
    "Embedding",
    "HiringEntry",
    "HiringProgress",
    "HiringStage",
    "Importance",
    "Job",
    "JobRequirement",
    "JobStatus",
    "MatchComponent",
    "MatchResult",
    "MessageKind",
    "MessageText",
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
