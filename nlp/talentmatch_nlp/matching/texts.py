"""Chooses the text that is compared, and removes personal details from it.

Only structured details are used: job titles, duties, skills, degrees and the summary. Names,
contact details, location, employers, schools and education dates are never included. Free text can
still mention some of them, so it is cleaned as well. Hints about a person can remain in what is
left, such as a language they speak. That is a known limitation.
"""

import re

from talentmatch_nlp.extraction import (
    JobProfile,
    ResumeProfile,
    mentions_protected_characteristic,
)

_BULLET = re.compile(r"^\s*(?:[•\-*–▪◦·]|\d{1,2}[.)])\s+")
_SENTENCE = re.compile(r"(?<=[.!?;])\s+(?=[A-Z])")
_CONTACT = re.compile(r"\S+@\S+|(?:https?://|www\.)\S+|\+?\d[\d\s().-]{7,}\d")
_YEAR = re.compile(r"\b(?:19[5-9]\d|20\d\d)\b")
_PERSONAL_LINE = re.compile(
    r"\b(?:date of birth|d\.?o\.?b|nationality|citizenship|gender|sex|marital status|religion"
    r"|ethnicity|age|place of birth)\s*[:\-–]",
    re.IGNORECASE,
)
# The language model reads at most 256 word pieces, so longer paragraphs are split into sentences.
_LONG = 300


def _clean(text: str, name: str | None) -> str:
    text = _YEAR.sub(" ", _CONTACT.sub(" ", text))
    for part in re.findall(r"[^\W\d_]{2,}", name or ""):
        text = re.sub(rf"\b{re.escape(part)}\b", " ", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip(" ,;:|-–•")


def _pieces(text: str | None, name: str | None = None) -> list[str]:
    result = []
    for line in (text or "").splitlines():
        line = _BULLET.sub("", line)
        for piece in _SENTENCE.split(line) if len(line) > _LONG else [line]:
            if not _PERSONAL_LINE.search(piece) and not mentions_protected_characteristic(piece):
                result.append(_clean(piece, name))
    return result


def _unique(texts: list[str]) -> list[str]:
    """Keep the first of texts that differ only in case, spacing or punctuation."""
    seen: dict[str, str] = {}
    for text in texts:
        if re.search(r"[^\W\d_]", text):
            seen.setdefault(re.sub(r"[\s.,;:•]+", " ", text).strip().lower(), text)
    return list(seen.values())


def job_chunks(job: JobProfile) -> list[str]:
    """The job title, and one text for each thing the job asks for."""
    texts = [job.title.value] if job.title else []
    for item in job.requirements:
        # "Strong SQL and Python skills" says more than "SQL".
        texts += _pieces(item.evidence if item.kind == "skill" else item.text)
    return _unique(texts)


def resume_chunks(resume: ResumeProfile) -> list[str]:
    name = resume.full_name.value if resume.full_name else None
    texts = _pieces(resume.summary.value if resume.summary else None, name)
    for role in resume.jobs:
        texts += [role.title or "", *_pieces(role.description, name)]
    for item in resume.education:
        texts.append(" in ".join(filter(None, (item.degree, item.field_of_study))))
    for skill in resume.skills:
        texts += _pieces(skill.evidence, name)
    texts.append(", ".join(skill.name for skill in resume.skills if not skill.evidence))
    return _unique(texts)
