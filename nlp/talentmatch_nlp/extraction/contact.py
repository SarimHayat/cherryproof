"""Finds the candidate's name and contact details at the top of a resume."""

import re

from talentmatch_nlp.extraction.dates import RANGE
from talentmatch_nlp.extraction.lines import PLACE, TITLE_WORD, looks_like_place, split_parts
from talentmatch_nlp.extraction.records import Found
from talentmatch_nlp.extraction.sections import Sections
from talentmatch_nlp.extraction.skills import find_skills

EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<![\w/@.])\+?\(?\d[\d\s().-]{7,18}\d(?![\w@])")
_LABEL = re.compile(r"(?i)^(?:full name|name|address|location|city)\s*:\s*")
_FORM_OF_ADDRESS = re.compile(r"(?i)^(?:(?:dr|prof(?:essor)?|mrs?|ms|miss|mx)\b\.?\s*)+")
_NOT_A_NAME = re.compile(
    r"(?i)\b(?:resume|résumé|curriculum|vitae|cv|street|road|avenue|address|phone|email|page"
    r"|confidential|university|college|school|portfolio|linkedin|github)\b"
)
_PARTICLES = {"de", "da", "del", "della", "di", "dos", "la", "le", "van", "von", "der", "den",
              "bin", "bint", "ibn", "al", "el", "y", "e"}  # fmt: skip


def find_contact(sections: Sections) -> dict[str, Found | None]:
    top = [line for line in sections.get("preamble", "contact") if line]
    name = _name(top)
    return {
        "full_name": name,
        "email": _email(top, sections),
        "phone": _phone(top),
        "location": _location(top, name.value if name else ""),
    }


def _evidence(line: str) -> str:
    return line.replace("\t", "  ")[:300]


def _name(lines: list[str]) -> Found | None:
    for line in lines[:8]:
        labelled = re.match(r"(?i)^(?:full )?name\s*:", line)
        for part in split_parts(_LABEL.sub("", line))[:1]:
            part = _FORM_OF_ADDRESS.sub("", part)
            if labelled or _is_name(part):
                return Found(part[:200], _evidence(line), "medium")
    return None


def _is_name(text: str) -> bool:
    words = text.split()
    if not 2 <= len(words) <= 5 or _NOT_A_NAME.search(text) or TITLE_WORD.search(text):
        return False
    for word in words:
        if not re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[.'’-])*", word):
            return False
        if word[0].islower() and word.lower() not in _PARTICLES:
            return False
    return not find_skills([text])


def _email(top: list[str], sections: Sections) -> Found | None:
    for line in top:
        if match := EMAIL.search(line):
            return Found(match[0][:320], _evidence(line), "high")
    # Elsewhere the address could be someone else's, so it needs checking.
    for name, lines in sections.lines.items():
        for line in lines if name != "references" else []:
            if match := EMAIL.search(line):
                return Found(match[0][:320], _evidence(line), "low")
    return None


def _phone(top: list[str]) -> Found | None:
    for line in top:
        for match in PHONE.finditer(RANGE.sub(" ", line)):
            if 9 <= sum(character.isdigit() for character in match[0]) <= 15:
                return Found(match[0].strip()[:50], _evidence(line), "high")
    return None


def _location(top: list[str], name: str) -> Found | None:
    for line in top:
        label = _LABEL.match(line)
        parts = split_parts(EMAIL.sub("\t", _LABEL.sub("", line)))
        for part in parts:
            if part == name or re.search(r"\d", part) and not label:
                continue
            is_place = len(part) <= 80 and (
                looks_like_place(part)
                or (PLACE.fullmatch(part) and part[0].isupper() and not TITLE_WORD.search(part))
            )
            if (label and not re.match(r"(?i)^(?:full )?name", line)) or (
                is_place and not find_skills([part], in_skill_list=True)
            ):
                return Found(part[:200], _evidence(line), "medium")
    return None
