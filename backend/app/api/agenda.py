from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.errors import ErrorResponse
from app.schemas.hiring import Agenda
from app.services import hiring

router = APIRouter(tags=["hiring"], responses={401: {"model": ErrorResponse}})


@router.get("/agenda")
def get_agenda(user: CurrentUser, db: DbSession) -> Agenda:
    """Interviews that are near or over, and people who have waited for days, for all jobs."""
    return Agenda(people=hiring.agenda(db, user.id))
