import uuid
from typing import Annotated

from cherryproof_nlp.questions import Intent
from pydantic import BaseModel, Field

from app.schemas.text import line


class AssistantQuestion(BaseModel):
    question: line(500)
    # What the conversation is about, copied from the previous answer. Nothing is remembered here.
    job_id: uuid.UUID | None = None
    candidate_ids: Annotated[list[uuid.UUID], Field(max_length=10)] = []


class Fact(BaseModel):
    text: str
    quote: str | None = Field(default=None, description="The line in the resume that shows this")
    found: bool | None = Field(default=None, description="For a skill: is it in the resume?")


class Record(BaseModel):
    """One stored record that the answer is based on."""

    title: str
    detail: str | None = None
    share: float | None = Field(
        default=None, ge=0, le=1, description="The share that the detail gives in words, to draw"
    )
    facts: list[Fact] = []
    candidate_id: uuid.UUID | None = None
    match_id: uuid.UUID | None = None
    job_id: uuid.UUID | None = None


class Choice(BaseModel):
    """Something the question could mean. Ask again with its id to choose it."""

    label: str
    detail: str | None = None
    job_id: uuid.UUID | None = None
    candidate_id: uuid.UUID | None = None


class CandidateSearch(BaseModel):
    """The same search for the candidate list, when the list can show it."""

    q: str
    skills: list[str]
    job_id: uuid.UUID | None


class Answer(BaseModel):
    intent: Intent = Field(description="What the question was understood to ask for")
    text: str
    notes: list[str] = Field(default=[], description="What to keep in mind, or what was ignored")
    records: list[Record] = []
    choices: list[Choice] = []
    search: CandidateSearch | None = None
    job_id: uuid.UUID | None = Field(default=None, description="Send this with the next question")
    candidate_ids: list[uuid.UUID] = Field(default=[], description="Send these with the next one")
    read_by_model: bool = Field(
        default=False, description="True when a language model helped to understand the question"
    )
