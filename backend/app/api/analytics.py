import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.api.jobs import own_job
from app.schemas.analytics import MatchingOverview, Overview
from app.schemas.errors import ErrorResponse
from app.services import analytics

router = APIRouter(
    prefix="/analytics", tags=["analytics"], responses={401: {"model": ErrorResponse}}
)


@router.get("")
def get_overview(user: CurrentUser, db: DbSession) -> Overview:
    """Your candidates, jobs and applications in numbers."""
    return analytics.overview(db, user.id)


@router.get("/matching", responses={404: {"model": ErrorResponse}})
def get_matching(
    user: CurrentUser, db: DbSession, job_id: uuid.UUID | None = None
) -> MatchingOverview:
    """How scores are spread, and how many scored candidates have each required skill."""
    if job_id:
        own_job(db, user, job_id)
    return analytics.matching_overview(db, user.id, job_id)
