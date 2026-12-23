"""Finds known skills in text, using a dictionary of names and other spellings."""

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

_FILE = Path(__file__).parents[1] / "data" / "skills.json"
_NEGATED = re.compile(
    r"\b(?:no|without|lack of)\s+(?:\w+\s+)?(?:experience|knowledge)\b[^.;]*$", re.I
)


@dataclass(frozen=True)
class Skill:
    name: str
    category: str


@dataclass(frozen=True)
class SkillHit:
    skill: Skill
    line: str


@dataclass(frozen=True)
class SkillSpan:
    skill: Skill
    start: int
    end: int
    ambiguous: bool


@dataclass(frozen=True)
class _Lexicon:
    by_spelling: dict[str, Skill]
    ambiguous: frozenset[str]
    pattern: re.Pattern[str]


@lru_cache
def _lexicon() -> _Lexicon:
    by_spelling: dict[str, Skill] = {}
    ambiguous = set()
    exact, loose = [], []
    for category, entries in json.loads(_FILE.read_text("utf-8")).items():
        for entry in entries:
            entry = {"name": entry} if isinstance(entry, str) else entry
            skill = Skill(entry["name"], category)
            if entry.get("ambiguous"):
                ambiguous.add(skill.name)
            for spelling in (skill.name, *entry.get("aliases", ())):
                key = spelling.lower()
                if by_spelling.setdefault(key, skill) != skill:
                    raise ValueError(f"{spelling!r} belongs to two skills")
                # Words like "Go" and "Excel" are only skills when capitalised.
                (exact if entry.get("exact") or entry.get("ambiguous") else loose).append(spelling)

    def alternatives(spellings: list[str]) -> str:
        ordered = sorted(spellings, key=len, reverse=True)
        return "|".join(re.escape(s).replace(r"\ ", r"[ -]") for s in ordered)

    # Longer spellings come first, so "SQL Server" is not read as SQL.
    pattern = re.compile(
        rf"(?<![\w.])(?:(?P<loose>(?i:{alternatives(loose)}))|(?P<exact>{alternatives(exact)}))"
        r"(?![\w+#&@])(?!\.\w)"
    )
    return _Lexicon(by_spelling, frozenset(ambiguous), pattern)


def canonical_skill(name: str) -> Skill | None:
    """Look up one skill by any known spelling: "js" gives JavaScript."""
    return _lexicon().by_spelling.get(re.sub(r"\s+", " ", name.strip().lower()))


def skill_spans(line: str) -> list[SkillSpan]:
    """Every mention of a known skill in one line, in order."""
    lexicon = _lexicon()
    spans = []
    for match in lexicon.pattern.finditer(line):
        spelling = match[0].lower()
        skill = lexicon.by_spelling.get(spelling) or lexicon.by_spelling[spelling.replace("-", " ")]
        if not _NEGATED.search(line[: match.start()]):
            ambiguous = skill.name in lexicon.ambiguous
            spans.append(SkillSpan(skill, match.start(), match.end(), ambiguous))
    return spans


def find_skills(lines: Iterable[str], in_skill_list: bool = False) -> list[SkillHit]:
    """Find each skill's first mention.

    One-letter names such as R and C are only accepted inside a list of skills. Elsewhere they
    are usually an initial or a grade.
    """
    found: dict[str, SkillHit] = {}
    for line in lines:
        for span in skill_spans(line):
            if in_skill_list or not span.ambiguous:
                found.setdefault(span.skill.name, SkillHit(span.skill, line))
    return list(found.values())
