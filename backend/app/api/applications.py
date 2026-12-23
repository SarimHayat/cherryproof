import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.candidates import own_candidate
from app.api.deps import CurrentUser, DbSession
from app.api.jobs import own_job
from app.schemas.applications import ApplicantsAdd, ApplicantsAdded, CandidateJob, DecisionChange
from app.schemas.errors import ErrorResponse
from app.services import applications

router = APIRouter(tags=["applications"], responses={401: {"model": ErrorResponse}})
NOT_FOUND = {404: {"model": ErrorResponse}}


@router.post("/jobs/{job_id}/applicants", responses=NOT_FOUND)
def add_applicants(
    job_id: uuid.UUID, data: ApplicantsAdd, user: CurrentUser, db: DbSession
) -> ApplicantsAdded:
    """Record that candidates applied for a job. Either all of them are added, or none."""
    wanted = set(data.candidate_ids)
    try:
        added = applications.add(
            db, own_job(db, user, job_id, change=True), wanted, data.applied_on
        )
    except applications.CandidateGoneError:
        db.rollback()
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "A candidate was deleted since you opened this page. Reload and try again.",
        ) from None
    return ApplicantsAdded(added=added, already_there=len(wanted) - added)


@router.delete(
    "/jobs/{job_id}/applicants/{candidate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
)
def remove_applicant(
    job_id: uuid.UUID, candidate_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> None:
    """Undo an application. The candidate and their scores stay."""
    if not applications.remove(db, own_job(db, user, job_id, change=True), candidate_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This candidate did not apply for this job.")


@router.put(
    "/jobs/{job_id}/decisions/{candidate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
)
def decide(
    job_id: uuid.UUID,
    candidate_id: uuid.UUID,
    data: DecisionChange,
    user: CurrentUser,
    db: DbSession,
) -> None:
    """Shortlist a candidate for a job, or say maybe or no. Scores do not change."""
    job = own_job(db, user, job_id, change=True)
    applications.decide(db, job, own_candidate(db, user, candidate_id).id, data.decision)


@router.get("/candidates/{candidate_id}/matches", responses=NOT_FOUND)
def list_candidate_jobs(
    candidate_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[CandidateJob]:
    """The jobs a candidate applied for or was compared with, and every score they got."""
    return applications.history(db, own_candidate(db, user, candidate_id))
