import uuid
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.models import Resume, ResumeStatus
from app.schemas.errors import ErrorResponse
from app.schemas.resumes import MESSAGES, ResumeList, ResumeResponse, UploadProblem, UploadResult
from app.services import resumes, storage

router = APIRouter(prefix="/resumes", tags=["resumes"], responses={401: {"model": ErrorResponse}})
NOT_FOUND = {404: {"model": ErrorResponse}}
CONFLICT = {409: {"model": ErrorResponse}}


def _own_resume(db: DbSession, user: CurrentUser, resume_id: uuid.UUID) -> Resume:
    resume = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.owner_id == user.id))
    if resume is None:
        # The same answer as for an unknown id, so it does not reveal that the record exists.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found.")
    return resume


@router.post("", status_code=status.HTTP_202_ACCEPTED, responses={400: {"model": ErrorResponse}})
def upload_resumes(
    request: Request, user: CurrentUser, db: DbSession, files: Annotated[list[UploadFile], File()]
) -> list[UploadResult]:
    """Store resumes and queue them for reading. Each file succeeds or fails on its own."""
    settings = get_settings()
    if len(files) > settings.max_files_per_upload:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Upload at most {settings.max_files_per_upload} files at a time.",
        )
    owner_id = user.id
    max_bytes = settings.max_upload_mb * 1024 * 1024
    results = []
    for file in files:
        name = resumes.clean_filename(file.filename)
        upload = resumes.Upload(name, file.file.read(max_bytes + 1))
        try:
            resume = resumes.receive(db, owner_id, upload, max_bytes)
            results.append(
                UploadResult(filename=name, resume=ResumeResponse.model_validate(resume))
            )
        except resumes.UploadError as error:
            message = MESSAGES[error.code]
            if error.code == "too_large":
                message = f"This file is larger than {settings.max_upload_mb} MB."
            problem = UploadProblem(
                code=error.code, message=message, existing_resume_id=error.resume_id
            )
            results.append(UploadResult(filename=name, problem=problem))
    request.app.state.worker.notify()
    return results


@router.get("")
def list_resumes(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ResumeList:
    mine = Resume.owner_id == user.id
    items = db.scalars(
        select(Resume)
        .where(mine)
        .order_by(Resume.created_at.desc(), Resume.id)
        .limit(limit)
        .offset(offset)
    )
    return ResumeList(
        items=[ResumeResponse.model_validate(item) for item in items],
        total=db.scalar(select(func.count()).select_from(Resume).where(mine)) or 0,
    )


@router.get("/{resume_id}", responses=NOT_FOUND)
def get_resume(resume_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ResumeResponse:
    return ResumeResponse.model_validate(_own_resume(db, user, resume_id))


@router.get("/{resume_id}/file", response_class=FileResponse, responses=NOT_FOUND)
def download_resume(resume_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FileResponse:
    """Send the original file, exactly as it was uploaded."""
    resume = _own_resume(db, user, resume_id)
    try:
        path = storage.locate(resume.storage_key)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, MESSAGES["file_missing"]) from None
    return FileResponse(
        path,
        media_type=resume.content_type,
        filename=resume.original_filename,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "sandbox; default-src 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{resume_id}/reprocess", responses=NOT_FOUND | CONFLICT)
def reprocess_resume(
    resume_id: uuid.UUID, request: Request, user: CurrentUser, db: DbSession
) -> ResumeResponse:
    """Try again after a failure, for example once OCR has been installed."""
    resume = _own_resume(db, user, resume_id)
    if resume.status not in (ResumeStatus.FAILED, ResumeStatus.NEEDS_OCR):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Only a resume that could not be read can be tried again."
        )
    resumes.requeue(db, resume)
    request.app.state.worker.notify()
    return ResumeResponse.model_validate(resume)


@router.delete(
    "/{resume_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND | CONFLICT
)
def delete_resume(resume_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    """Remove an upload that did not become a candidate."""
    resume = _own_resume(db, user, resume_id)
    if resume.candidate_id is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This resume belongs to a candidate. Delete the candidate."
        )
    resumes.delete(db, resume)
