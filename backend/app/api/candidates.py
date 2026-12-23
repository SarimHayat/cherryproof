import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models import Candidate
from app.schemas.candidates import CandidateDetail, CandidateList, CandidateUpdate
from app.schemas.errors import ErrorResponse
from app.services import candidates

router = APIRouter(
    prefix="/candidates", tags=["candidates"], responses={401: {"model": ErrorResponse}}
)
NOT_FOUND = {404: {"model": ErrorResponse}}


def _own_candidate(
    db: DbSession, user: CurrentUser, candidate_id: uuid.UUID, *, change: bool = False
) -> Candidate:
    query = select(Candidate).where(Candidate.id == candidate_id, Candidate.owner_id == user.id)
    # Changes wait for each other, and for a score that is being calculated.
    candidate = db.scalar(query.with_for_update() if change else query)
    if candidate is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidate not found.")
    return candidate


@router.get("")
def list_candidates(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CandidateList:
    items, total = candidates.list_page(db, user.id, limit, offset)
    return CandidateList(items=items, total=total)


@router.get("/{candidate_id}", responses=NOT_FOUND)
def get_candidate(candidate_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CandidateDetail:
    return candidates.detail(db, _own_candidate(db, user, candidate_id))


@router.patch("/{candidate_id}", responses=NOT_FOUND)
def edit_candidate(
    candidate_id: uuid.UUID, changes: CandidateUpdate, user: CurrentUser, db: DbSession
) -> CandidateDetail:
    """Correct a profile. Changed details are marked as edited; their evidence is kept."""
    candidate = _own_candidate(db, user, candidate_id, change=True)
    try:
        candidates.edit(db, candidate, changes)
    except candidates.UnknownEntryError:
        db.rollback()
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "An entry was removed since you opened this page. Reload and try again.",
        ) from None
    return candidates.detail(db, candidate)


@router.delete("/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def delete_candidate(candidate_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    """Permanently delete a candidate, their extracted details and their files."""
    candidates.delete(db, _own_candidate(db, user, candidate_id, change=True))
