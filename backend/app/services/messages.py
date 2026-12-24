"""The wording of messages to candidates. Cherryproof never sends one: the recruiter does, from
their own email or WhatsApp."""

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import MessageKind, MessageText
from app.schemas.messages import MessageResponse, MessageWording
from app.services import audit


def _letter(subject: str, *paragraphs: str) -> MessageWording:
    body = "\n\n".join(["Hello [Name],", *paragraphs, "Kind regards,\n[My name]"])
    return MessageWording(subject=subject, body=body)


# Nothing in here may be untrue for some candidates. So no "thank you for applying", because a
# recruiter also writes to people who never applied, and no reasons in a rejection.
ORIGINALS = {
    MessageKind.FIRST_CONTACT: _letter(
        "[Job] role",
        "Your resume looks like a good match for our [Job] role. Would you like to talk about it?",
        "If so, please tell me which days and times suit you.",
    ),
    MessageKind.INTERVIEW: _letter(
        "Interview for the [Job] role",
        "We liked your resume and would like to invite you to an interview for the [Job] role on "
        "[Interview time].",
        "Does this time suit you? If not, please tell me which days are better.",
    ),
    MessageKind.INTERVIEW_NO_DATE: _letter(
        "Interview for the [Job] role",
        "We liked your resume and would like to invite you to an interview for the [Job] role.",
        "Which days and times suit you?",
    ),
    MessageKind.OFFER: _letter(
        "Offer for the [Job] role",
        "Good news: we would like to offer you the [Job] role.",
        "When can I call you to talk through the details?",
    ),
    MessageKind.REJECTION: _letter(
        "About the [Job] role",
        "Thank you for your interest in the [Job] role, and for your time.",
        "We have decided to go ahead with other candidates. This was not an easy choice, and we "
        "wish you all the best with your search.",
    ),
}


def _response(kind: MessageKind, wording: MessageWording) -> MessageResponse:
    return MessageResponse(kind=kind, original=ORIGINALS[kind], **wording.model_dump())


def get_all(db: Session, user_id: uuid.UUID) -> list[MessageResponse]:
    rows = db.scalars(select(MessageText).where(MessageText.user_id == user_id))
    own = {row.kind: MessageWording.model_validate(row) for row in rows}
    return [_response(kind, own.get(kind, original)) for kind, original in ORIGINALS.items()]


def save(
    db: Session, user_id: uuid.UUID, kind: MessageKind, wording: MessageWording
) -> MessageResponse:
    values = wording.model_dump()
    db.execute(
        insert(MessageText)
        .values(user_id=user_id, kind=kind, **values)
        .on_conflict_do_update(index_elements=["user_id", "kind"], set_=values)
    )
    audit.record(db, user_id, "messages.changed", user_id)
    db.commit()
    return _response(kind, wording)
