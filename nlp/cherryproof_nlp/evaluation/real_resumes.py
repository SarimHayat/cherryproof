"""Real resumes, with the correct details entered by hand. The guide is in evaluation/README.md.

Each resume belongs to one of two groups. Mistakes in the practice group may be used to improve
the rules. The final group is only for measuring, so its mistakes are never listed.
"""

import json
import random
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from cherryproof_nlp.evaluation.reading import SkillTally, Tally, check_resume
from cherryproof_nlp.extraction import ResumeProfile, extract_profile
from cherryproof_nlp.parsing import DocumentError, parse_document

GROUPS = ("practice", "final")
MAX_TEXT = 300
MAX_ENTRIES = 100
EMPTY = {"name": None, "email": None, "phone": None, "jobs": [], "education": [], "skills": []}


@dataclass
class RealResumes:
    """`resumes` holds the documents, `answers` one file with the details for each of them."""

    folder: Path

    @property
    def documents(self) -> Path:
        return self.folder / "resumes"

    def prepare(self) -> None:
        self.documents.mkdir(parents=True, exist_ok=True)
        (self.folder / "answers").mkdir(exist_ok=True)

    def names(self) -> list[str]:
        if not self.documents.is_dir():
            return []
        kinds = {".pdf", ".docx"}
        # Word keeps a hidden "~$" file next to a document that is open.
        return sorted(
            file.name
            for file in self.documents.iterdir()
            if file.suffix.lower() in kinds and not file.name.startswith("~$")
        )

    def _file(self, name: str) -> Path:
        return self.folder / "answers" / f"{name}.json"

    def load(self) -> dict[str, dict]:
        """Every resume with its answers so far. New ones are put in a group by chance."""
        names = self.names()
        entries = {
            name: json.loads(self._file(name).read_text("utf-8"))
            for name in names
            if self._file(name).is_file()
        }
        sizes = Counter({group: 0 for group in GROUPS})
        sizes.update(entry["group"] for entry in entries.values())
        chance = random.SystemRandom()
        new = [name for name in names if name not in entries]
        for name in chance.sample(new, len(new)):
            smallest = min(sizes.values())
            group = chance.choice([group for group in GROUPS if sizes[group] == smallest])
            sizes[group] += 1
            entries[name] = {"group": group, "permission": False, "finished": False, **EMPTY}
            self._write(name, entries[name])
        return {name: entries[name] for name in names}

    def save(self, name: str, answer: object) -> None:
        entries = self.load()
        if name not in entries:
            raise ValueError("This resume is no longer in the folder.")
        self._write(name, {"group": entries[name]["group"], **clean(answer)})

    def _write(self, name: str, entry: dict) -> None:
        file = self._file(name)
        draft = file.with_suffix(".tmp")
        draft.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n", "utf-8")
        draft.replace(file)


def clean(answer: object) -> dict:
    """Check what was entered. A finished answer has to be complete enough to measure with."""
    if not isinstance(answer, dict):
        raise ValueError("This could not be read.")
    if answer.get("permission") is not True:
        raise ValueError("First confirm that this person agreed.")
    finished = answer.get("finished") is True
    result = {
        "permission": True,
        "finished": finished,
        **{name: _text(answer.get(name)) for name in ("name", "email", "phone")},
        "jobs": _entries(answer.get("jobs"), 4),
        "education": _entries(answer.get("education"), 2),
        "skills": [skill for skill in map(_text, _list(answer.get("skills"))) if skill],
    }
    if finished:
        if not any(result[name] for name in EMPTY):
            raise ValueError("Enter what the resume says before finishing it.")
        for number, (_, _, start, end) in enumerate(result["jobs"], 1):
            _check_dates(f"Job {number}", start, end)
    return result


def _text(value: object) -> str | None:
    if value is not None and not isinstance(value, str):
        raise ValueError("This could not be read.")
    text = " ".join((value or "").split())
    if len(text) > MAX_TEXT:
        raise ValueError(f"Use at most {MAX_TEXT} characters in one field.")
    return text or None


def _list(value: object) -> list:
    if not isinstance(value, list):
        raise ValueError("This could not be read.")
    if len(value) > MAX_ENTRIES:
        raise ValueError(f"Use at most {MAX_ENTRIES} entries in one list.")
    return value


def _entries(value: object, size: int) -> list[list[str | None]]:
    """Rows with nothing in them are dropped."""
    rows = [[_text(cell) for cell in _list(row)] for row in _list(value)]
    if any(len(row) != size for row in rows):
        raise ValueError("This could not be read.")
    return [row for row in rows if any(row)]


def _check_dates(where: str, start: str | None, end: str | None) -> None:
    for day in (start, end):
        if day and day != "present" and not re.fullmatch(r"(19|20)\d\d(-(0[1-9]|1[0-2]))?", day):
            raise ValueError(f"{where}: write dates like 2021-04, or 2021 if there is no month.")
    if start == "present":
        raise ValueError(f"{where}: the start has to be a date.")
    if start and end and end != "present" and end[: len(start)] < start[: len(end)]:
        raise ValueError(f"{where}: the end is before the start.")


@dataclass
class Measurement:
    resumes: int = 0
    details: Tally = field(default_factory=Tally)
    skills: SkillTally = field(default_factory=SkillTally)
    unreadable: list[str] = field(default_factory=list)


def measure(
    real: RealResumes, names: Iterable[str], entries: dict[str, dict], tessdata: Path
) -> Measurement:
    result = Measurement()
    for name in names:
        result.resumes += 1
        try:
            parsed = parse_document((real.documents / name).read_bytes(), tessdata)
            profile = extract_profile(parsed.text, parsed.used_ocr)
        except DocumentError as error:
            # A resume that cannot be read counts as one with every detail missing.
            result.unreadable.append(f"{name}: {error}")
            profile = ResumeProfile()
        check_resume(result.details, name, entries[name], profile)
        result.skills.add(entries[name]["skills"], [s.name for s in profile.skills], name)
    return result
