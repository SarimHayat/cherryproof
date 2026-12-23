"""Small helpers for reading one resume line at a time."""

import re

TITLE_WORD = re.compile(
    r"\b(?:engineer|developer|programmer|analyst|scientist|manager|director|lead|head|architect"
    r"|consultant|designer|administrator|coordinator|specialist|officer|assistant|associate"
    r"|intern|trainee|apprentice|nurse|doctor|physician|surgeon|therapist|pharmacist|teacher"
    r"|lecturer|professor|tutor|researcher|technician|accountant|auditor|bookkeeper|clerk"
    r"|cashier|representative|executive|supervisor|president|vp|ceo|cto|cfo|coo|founder"
    r"|owner|recruiter|editor|writer|journalist|translator|strategist|planner|buyer|driver"
    r"|chef|barista|waiter|waitress|receptionist|secretary|attorney|lawyer|solicitor|paralegal"
    r"|advisor|adviser|agent|operator|mechanic|electrician|plumber|tester|fellow|partner"
    r"|instructor|trainer|librarian|volunteer|carer|caregiver|freelancer)s?\b",
    re.IGNORECASE,
)
_PLACE_WORD = r"[^\W\d_][\w.'’-]*"
PLACE = re.compile(rf"(?:{_PLACE_WORD} ?){{1,3}}, ?(?:{_PLACE_WORD} ?){{1,3}}(?:, ?[A-Z][\w ]+)?")
REGION_END = re.compile(rf",? (?:{_PLACE_WORD} )?{_PLACE_WORD}, [A-Z]{{2}}$")
_SEPARATOR = re.compile(r"\t|\s*[|•·]\s*|\s+[–—-]\s+|\s+(?:at|@)\s+")


def is_bullet(line: str) -> bool:
    return line.startswith("•")


def split_parts(line: str) -> list[str]:
    parts = [part.strip(" ,;:()-–—") for part in _SEPARATOR.split(line)]
    return [part for part in parts if part]


def looks_like_place(text: str) -> bool:
    """True for "Austin, TX" or "Remote", but not for "Acme, Inc"."""
    if text.lower() in {"remote", "hybrid", "on-site", "onsite"}:
        return True
    if re.search(r"(?i)\b(?:inc|ltd|llc|plc|corp|gmbh|co)\b", text) or TITLE_WORD.search(text):
        return False
    return bool(re.fullmatch(r"[A-Z][\w.'’ -]+, [A-Z]{2}(?: \d{5})?", text))
