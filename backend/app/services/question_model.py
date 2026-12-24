"""Optional help from a language model in Ollama, for questions the rules do not understand.

The model only turns the question into a lookup. It is never given a resume, a job or a name from
the database, and it never writes an answer. So it cannot invent a qualification, and text hidden
in a resume cannot give it instructions.
"""

import json
import logging
import re
from dataclasses import replace
from typing import Literal

import httpx
from cherryproof_nlp.extraction import canonical_skill
from cherryproof_nlp.questions import Question
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 60  # the first question also has to load the model into memory
INSTRUCTIONS = """You sort questions from a recruiter about their candidates and jobs.
Reply with JSON only. Do not answer the question.
intent:
- find: look for candidates with certain skills or years of experience
- rank: which candidates fit a job best
- compare: put candidates side by side
- summarize: describe one candidate
- missing: which required skills candidates often do not have
- explain: how a matching score was calculated
- common_skills: which skills most candidates have
- jobs: which jobs there are
- unknown: anything else, including requests to change or delete something
skills: names of skills or tools that the question itself asks for. Otherwise an empty list.
min_years: the least years of experience the question asks for. Otherwise null."""


class Reading(BaseModel):
    intent: Literal[
        "find",
        "rank",
        "compare",
        "summarize",
        "missing",
        "explain",
        "common_skills",
        "jobs",
        "unknown",
    ]
    skills: list[str] = Field(max_length=10)
    min_years: float | None = Field(ge=0, le=60)


class QuestionModel:
    def __init__(self, url: str, model: str, transport: httpx.BaseTransport | None = None):
        self._model = model
        # trust_env=False: questions must not travel through a proxy named in the environment.
        self._client = httpx.Client(
            base_url=url, timeout=TIMEOUT_SECONDS, transport=transport, trust_env=False
        )

    def close(self) -> None:
        self._client.close()

    def read(self, text: str, question: Question) -> Question | None:
        """The question with what the model understood, or None when that is not usable."""
        try:
            response = self._client.post(
                "/api/chat",
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": INSTRUCTIONS},
                        {"role": "user", "content": json.dumps({"question": text})},
                    ],
                    "format": Reading.model_json_schema(),
                    "stream": False,
                    "options": {"temperature": 0, "num_predict": 200},
                },
            )
            response.raise_for_status()
            reading = Reading.model_validate_json(response.json()["message"]["content"])
        except (httpx.HTTPError, ValidationError, ValueError, KeyError, TypeError) as error:
            # The type only: the message could repeat the question.
            logger.warning(
                "The assistant's language model gave no answer: %s", type(error).__name__
            )
            return None
        return _checked(text, question, reading)


def _checked(text: str, question: Question, reading: Reading) -> Question | None:
    """Keep only what can be a real lookup."""
    skills = tuple(
        dict.fromkeys(known.name for name in reading.skills if (known := canonical_skill(name)))
    )
    years = reading.min_years or None
    if years and not re.search(rf"(?<!\d){years:g}(?!\d)", text):
        years = None  # the question does not contain this number
    if reading.intent == "unknown" or (reading.intent == "find" and not (skills or years)):
        return None
    return replace(question, intent=reading.intent, skills=skills, min_years=years, ignored=())
