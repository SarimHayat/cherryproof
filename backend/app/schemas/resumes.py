import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models import ResumeStatus

MESSAGES = {
    "empty_file": "This file is empty.",
    "too_large": "This file is too large.",
    "unsupported_format": "This is not a PDF or Word (.docx) file.",
    "storage_full": "Your account has no room left. Delete resumes you no longer need.",
    "duplicate": "You have already uploaded this file.",
    "corrupted": "This file is damaged and could not be opened.",
    "password_protected": "This file has a password. Remove the password and upload it again.",
    "too_many_pages": "This file has too many pages for a resume.",
    "needs_ocr": "This is a scanned document. Reading it needs the Tesseract language file.",
    "no_text": "No text was found in this file.",
    "no_such_page": "This file does not have that page.",
    "timeout": "This file took too long to read.",
    "crashed": "This file could not be read after several tries.",
    "file_missing": "The stored file is missing. Delete this entry and upload it again.",
    "internal_error": "Something went wrong while reading this file.",
}


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID | None
    original_filename: str
    content_type: str
    size_bytes: int
    status: ResumeStatus
    error_code: str | None
    page_count: int | None
    used_ocr: bool
    created_at: datetime

    @computed_field
    @property
    def error_message(self) -> str | None:
        return MESSAGES.get(self.error_code) if self.error_code else None


class ResumeDetail(ResumeResponse):
    extracted_text: str | None = Field(description="The text that was read from the file")


class ResumeList(BaseModel):
    items: list[ResumeResponse]
    total: int


class UploadProblem(BaseModel):
    code: str
    message: str
    existing_resume_id: uuid.UUID | None = None


class UploadResult(BaseModel):
    """The outcome for one file: either a resume or a problem."""

    filename: str
    resume: ResumeResponse | None = None
    problem: UploadProblem | None = None
