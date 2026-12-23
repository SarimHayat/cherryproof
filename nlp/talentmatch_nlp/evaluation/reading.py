"""Compares what was read from a document with the answer key."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher

from talentmatch_nlp.extraction import DateRange, JobProfile, ResumeProfile, canonical_skill

UNKNOWN = "?"  # in an answer key: this detail is not clear, so it is not counted


@dataclass
class Tally:
    """Counts right answers, and answers that should not have been given."""

    asked: Counter[str] = field(default_factory=Counter)
    right: Counter[str] = field(default_factory=Counter)
    extra: Counter[str] = field(default_factory=Counter)
    mistakes: list[str] = field(default_factory=list)

    def check(self, what: str, wanted: object, got: object, where: str) -> None:
        if wanted == UNKNOWN:
            return
        self.asked[what] += 1
        if wanted == got:
            self.right[what] += 1
        else:
            self.mistakes.append(f"{where}: {what} should be {wanted!r}, but was {got!r}")


@dataclass
class SkillTally:
    right: int = 0
    missed: list[str] = field(default_factory=list)
    invented: list[str] = field(default_factory=list)

    @property
    def precision(self) -> float | None:
        reported = self.right + len(self.invented)
        return self.right / reported if reported else None

    @property
    def recall(self) -> float | None:
        wanted = self.right + len(self.missed)
        return self.right / wanted if wanted else None

    def add(self, wanted: Iterable[str], got: Iterable[str], where: str) -> None:
        truth, found = _standard(wanted), _standard(got)
        self.right += len(truth.keys() & found.keys())
        self.missed += [f"{where}: {truth[key]}" for key in sorted(truth.keys() - found.keys())]
        self.invented += [f"{where}: {found[key]}" for key in sorted(found.keys() - truth.keys())]


def _standard(names: Iterable[str]) -> dict[str, str]:
    """One entry per skill, however it is spelled."""
    result = {}
    for name in names:
        known = canonical_skill(name)
        result[(known.name if known else name).casefold()] = known.name if known else name
    return result


def plain(text: str | None) -> str | None:
    """Without case, spaces and punctuation. Only letters and digits have to be right."""
    return "".join(c for c in (text or "").casefold() if c.isalnum()) or None


def words_in_order(wanted: str, got: str) -> float:
    """The share of the words that were read, in the right order."""

    def words(text: str) -> list[str]:
        return [word for word in map(plain, text.split()) if word]

    truth, found = words(wanted), words(got)
    blocks = SequenceMatcher(None, truth, found, autojunk=False).get_matching_blocks()
    return sum(block.size for block in blocks) / len(truth) if truth else 1.0


def check_resume(tally: Tally, where: str, key: dict, profile: ResumeProfile) -> None:
    for name, attribute in (("Name", "full_name"), ("Email", "email"), ("Phone", "phone")):
        if attribute.removeprefix("full_") not in key:
            continue
        found = getattr(profile, attribute)
        wanted = plain(key[attribute.removeprefix("full_")])
        tally.check(name, wanted, plain(found.value) if found else None, where)

    jobs = [
        (plain(job.title), plain(job.company), _start(job.dates), _end(job.dates))
        for job in profile.jobs
    ]
    wanted = [(plain(title), plain(company), *dates) for title, company, *dates in key["jobs"]]
    _check_entries(tally, where, ("Job title", "Company", "Start", "End"), wanted, jobs)

    degrees = [(plain(item.degree), plain(item.institution)) for item in profile.education]
    wanted = [(plain(degree), plain(place)) for degree, place in key["education"]]
    _check_entries(tally, where, ("Degree", "Institution"), wanted, degrees)


def _check_entries(
    tally: Tally,
    where: str,
    names: tuple[str, ...],
    wanted: list[tuple],
    got: list[tuple],
) -> None:
    """Pair every expected entry with the most similar one that was found."""
    left = list(got)
    for entry in wanted:
        nothing = (None,) * len(names)
        best = max(left, key=lambda other: _same(entry, other), default=nothing)
        if _same(entry, best):
            left.remove(best)
        else:
            best = nothing
        for name, a, b in zip(names, entry, best, strict=True):
            tally.check(name, a, _as_precise(b, a), where)
    tally.extra[names[0]] += len(left)
    tally.mistakes += [f"{where}: not in the answer key: {entry!r}" for entry in left]


def _same(entry: tuple, other: tuple) -> int:
    return sum(a is not None and a == _as_precise(b, a) for a, b in zip(entry, other, strict=True))


def _as_precise(got: str | None, wanted: str | None) -> str | None:
    """The answer "2018-01" is right when the document only says "2018"."""
    if got and wanted and len(wanted) == 4 and wanted.isdigit() and got == f"{wanted}-01":
        return wanted
    return got


def _month(day: date | None) -> str | None:
    return f"{day:%Y-%m}" if day else None


def _start(dates: DateRange | None) -> str | None:
    return _month(dates.start) if dates else None


def _end(dates: DateRange | None) -> str | None:
    if dates is None:
        return None
    return "present" if dates.is_current else _month(dates.end)


def check_job(tally: Tally, skills: SkillTally, where: str, key: dict, job: JobProfile) -> None:
    tally.check("Title", plain(key["title"]), plain(job.title.value) if job.title else None, where)
    years = {item.minimum_years for item in job.requirements if item.minimum_years}
    tally.check("Years asked for", {float(key["years"])}, {float(year) for year in years}, where)

    importance = {
        name: kind
        for kind in ("preferred", "required")
        for group in key[kind]
        for name in _standard(group)
    }
    found = {
        name: item.importance
        for item in job.requirements
        if item.kind == "skill"
        for name in _standard(item.skills)
    }
    skills.add(importance, found, where)
    for name in sorted(importance.keys() & found.keys()):
        tally.check("Required or preferred", importance[name], found[name], f"{where}, {name}")
