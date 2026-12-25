import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models import Job
from app.schemas.errors import ErrorResponse
from app.schemas.jobs import JobCreate, JobDetail, JobList, JobUpdate, RequirementsUpdate
from app.services import jobs

router = APIRouter(prefix="/jobs", tags=["jobs"], responses={401: {"model": ErrorResponse}})
NOT_FOUND = {404: {"model": ErrorResponse}}
REQUIREMENT_GONE = "A requirement was removed since you opened this page. Reload and try again."


def own_job(db: DbSession, user: CurrentUser, job_id: uuid.UUID, *, change: bool = False) -> Job:
    query = select(Job).where(Job.id == job_id, Job.owner_id == user.id)
    # Changes wait for each other, so two at once cannot leave a mix of both.
    job = db.scalar(query.with_for_update() if change else query)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found.")
    return job


@router.get("")
def list_jobs(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JobList:
    items, total = jobs.list_page(db, user.id, limit, offset)
    return JobList(items=items, total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_job(data: JobCreate, user: CurrentUser, db: DbSession) -> JobDetail:
    """Save a job as a draft and read its requirements from the description."""
    try:
        job = jobs.create(db, user.id, data)
    except jobs.TitleNotFoundError:
        message = "No job title was found in the description. Enter one here."
        raise RequestValidationError(
            [{"type": "title_not_found", "loc": ("body", "title"), "msg": message}]
        ) from None
    return jobs.detail(db, job)


@router.get("/{job_id}", responses=NOT_FOUND)
def get_job(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> JobDetail:
    return jobs.detail(db, own_job(db, user, job_id))


@router.patch("/{job_id}", responses=NOT_FOUND)
def edit_job(job_id: uuid.UUID, changes: JobUpdate, user: CurrentUser, db: DbSession) -> JobDetail:
    """Change the title, description or status. Requirements stay as they are."""
    job = own_job(db, user, job_id, change=True)
    jobs.update(db, job, changes)
    return jobs.detail(db, job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def delete_job(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    jobs.delete(db, own_job(db, user, job_id, change=True))


@router.post("/{job_id}/analyze", responses=NOT_FOUND)
def analyze_job(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> JobDetail:
    """Read the description again. This replaces all requirements, including edited ones."""
    job = own_job(db, user, job_id, change=True)
    jobs.analyze(db, job)
    return jobs.detail(db, job)


@router.put("/{job_id}/requirements", responses=NOT_FOUND)
def replace_requirements(
    job_id: uuid.UUID, data: RequirementsUpdate, user: CurrentUser, db: DbSession
) -> JobDetail:
    """Correct the requirements. Changed ones are marked as edited; their evidence is kept."""
    job = own_job(db, user, job_id, change=True)
    try:
        jobs.replace_requirements(db, job, data.requirements)
    except jobs.UnknownRequirementError:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, REQUIREMENT_GONE) from None
    return jobs.detail(db, job)


@router.post("/{job_id}/requirements/{requirement_id}/confirm", responses=NOT_FOUND)
def confirm_requirement(
    job_id: uuid.UUID, requirement_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> JobDetail:
    """Say that a requirement was read correctly, so that it is no longer marked to be checked."""
    job = own_job(db, user, job_id, change=True)
    try:
        jobs.confirm_requirement(db, job, requirement_id)
    except jobs.UnknownRequirementError:
        db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, REQUIREMENT_GONE) from None
    return jobs.detail(db, job)
