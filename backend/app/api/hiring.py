import uuid
from functools import cache
from typing import Annotated
from zoneinfo import ZoneInfo, available_timezones

from fastapi import APIRouter, HTTPException, Query, Request, Response, status

from app.api.candidates import own_candidate
from app.api.deps import CurrentUser, DbSession
from app.api.jobs import own_job
from app.schemas.errors import ErrorResponse
from app.schemas.hiring import (
    HiringBoard,
    HiringChange,
    HiringDetail,
    HiringEntryResponse,
    NoteAdd,
)
from app.services import hiring, sharing
from app.services.resumes import ReadTimeoutError
from app.services.sharing import FileKind
from app.services.shortlist_excel import write_excel

router = APIRouter(
    prefix="/jobs/{job_id}/hiring", tags=["hiring"], responses={401: {"model": ErrorResponse}}
)
NOT_FOUND = {404: {"model": ErrorResponse}}
CHANGES = NOT_FOUND | {409: {"model": ErrorResponse}}
# Download managers such as IDM take over anything that looks like a PDF, an Excel file or an
# attachment, and the page gets an empty answer. The page saves this file itself, under a name of
# its own, so the server does not have to say what is inside.
SHARED_FILE = "application/vnd.cherryproof.shortlist"


def _not_shortlisted(db: DbSession) -> HTTPException:
    db.rollback()
    return HTTPException(
        status.HTTP_409_CONFLICT, "This person is not on the shortlist for this job any more."
    )


@router.get("", responses=NOT_FOUND)
def get_board(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> HiringBoard:
    """Everyone on the shortlist for a job, and the stage they are at."""
    return HiringBoard(people=hiring.board(db, own_job(db, user, job_id)))


@cache
def _time_zones() -> set[str]:
    return available_timezones()


@router.get(
    "/file",
    response_class=Response,
    responses=CHANGES
    | {
        200: {"content": {SHARED_FILE: {"schema": {"type": "string", "format": "binary"}}}},
        503: {"model": ErrorResponse},
    },
)
def download_shortlist(
    job_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    kind: FileKind,
    time_zone: Annotated[
        str, Query(max_length=64, description='For interview times, such as "Asia/Karachi"')
    ] = "UTC",
    contact: Annotated[bool, Query(description="With email addresses and phone numbers")] = False,
    notes: Annotated[bool, Query(description="With everything written about them")] = False,
) -> Response:
    """The shortlist as a file for the hiring manager. People who were not selected are left out."""
    job = own_job(db, user, job_id)
    if time_zone not in _time_zones():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown time zone.")
    try:
        shortlist = sharing.shortlist(
            db, job, ZoneInfo(time_zone), with_contact=contact, with_notes=notes
        )
    except sharing.NobodyToShareError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "There is nobody on the shortlist to share."
        ) from None
    db.commit()  # do not keep a transaction open while the file is made
    try:
        if kind == FileKind.PDF:
            data = request.app.state.pdf_writer.run(shortlist)
        else:
            data = write_excel(shortlist)
    except ReadTimeoutError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Making this file took too long. Try again."
        ) from None
    return Response(
        data,
        media_type=SHARED_FILE,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/{candidate_id}", responses=NOT_FOUND)
def get_person(
    job_id: uuid.UUID, candidate_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> HiringDetail:
    """One person on the shortlist, with their contact details, notes and moves."""
    person = hiring.detail(db, own_job(db, user, job_id), candidate_id)
    if person is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "This person is not on the shortlist for this job."
        )
    return person


@router.patch("/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT, responses=CHANGES)
def change_progress(
    job_id: uuid.UUID,
    candidate_id: uuid.UUID,
    data: HiringChange,
    user: CurrentUser,
    db: DbSession,
) -> None:
    """Move someone to another stage, or set their interview date. Scores do not change."""
    job = own_job(db, user, job_id, change=True)
    try:
        hiring.change(db, job, own_candidate(db, user, candidate_id).id, data)
    except hiring.NotShortlistedError:
        raise _not_shortlisted(db) from None


@router.post("/{candidate_id}/notes", status_code=status.HTTP_201_CREATED, responses=CHANGES)
def add_note(
    job_id: uuid.UUID, candidate_id: uuid.UUID, data: NoteAdd, user: CurrentUser, db: DbSession
) -> HiringEntryResponse:
    """Write a note about someone for this job. Notes are never used for scores."""
    job = own_job(db, user, job_id, change=True)
    try:
        entry = hiring.add_note(db, job, own_candidate(db, user, candidate_id).id, data.text)
    except hiring.NotShortlistedError:
        raise _not_shortlisted(db) from None
    return HiringEntryResponse.model_validate(entry)


@router.delete(
    "/{candidate_id}/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
)
def delete_note(
    job_id: uuid.UUID,
    candidate_id: uuid.UUID,
    note_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> None:
    if not hiring.delete_note(db, own_job(db, user, job_id, change=True), candidate_id, note_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found.")
