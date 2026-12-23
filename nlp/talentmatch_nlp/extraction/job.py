"""Turns a job description into requirements, each with the line it came from.

The rules prefer to ask for too little rather than too much. A skill is only "required" when it
appears in a requirements section or a sentence that asks for it. A skill mentioned anywhere else
is suggested as preferred, with low confidence, so that the recruiter decides.
"""
# ruff: noqa: E501 (the wording patterns are easier to read unbroken)

import re
from dataclasses import dataclass, field
from typing import Literal

from talentmatch_nlp.extraction.lines import (
    MAX_LINE,
    TITLE_WORD,
    bounded_lines,
    is_bullet,
    split_parts,
)
from talentmatch_nlp.extraction.protected import mentions_protected_characteristic
from talentmatch_nlp.extraction.records import Confidence, Found
from talentmatch_nlp.extraction.skills import SkillSpan, skill_spans
from talentmatch_nlp.parsing.text import normalize_text

# A real job has a few dozen at most.
MAX_REQUIREMENTS = 500

Kind = Literal["skill", "experience", "education", "responsibility", "technical"]
Importance = Literal["required", "preferred"]


@dataclass(frozen=True)
class Requirement:
    """`skills` are alternatives: having any one of them is enough."""

    kind: Kind
    importance: Importance
    text: str
    evidence: str
    confidence: Confidence
    skills: tuple[str, ...] = ()
    minimum_years: float | None = None


@dataclass(frozen=True)
class JobProfile:
    title: Found | None = None
    requirements: list[Requirement] = field(default_factory=list)


# Sections

_HEADINGS = (
    ("preferred", r"(?:preferred|desired|desirable|additional|bonus|optional)(?: \w+){0,3}"
                  r"|(?:nice|good) to haves?|nice-to-haves?|bonus(?: points)?(?: if you(?: have)?)?"
                  r"|(?:it |it would |what )?(?:helps?|would help)(?: if you(?: \w+){0,2})?|(?:big )?pluses"
                  r"|(?:it's |it is )?(?:a )?plus(?:es)?(?: if you have)?|extra credit"),
    ("responsibilities", r"(?:(?:key|main|core|primary|your|job|role|the) )*"
                         r"(?:responsibilities|duties|accountabilities|tasks)(?: and duties)?"
                         r"|(?:the )?roles? and responsibilities|duties and responsibilities"
                         r"|what (?:you'll|you will|you'll be|you will be) (?:do|doing|work(?:ing)? on)"
                         r"|what you do|your (?:role|impact|mission)|(?:about )?the (?:role|job|position)"
                         r"|in this role,? you will|you will|job (?:description|summary)"
                         r"|(?:a |your )?(?:typical )?day(?: to |-to-)day|day in the life"),
    ("stack", r"(?:our |the |your )?(?:tech(?:nology|nical)? stack|technologies(?: we use)?|tools we use)"),
    ("required", r"(?:(?:key|minimum|basic|required|essential|mandatory|job|role|technical|general"
                 r"|professional|core|your|the) )*"
                 r"(?:requirements?|qualifications?|skills?|competenc(?:y|ies)|experience|criteria"
                 r"|education|knowledge)"
                 r"(?:(?: and |, )(?:requirements?|qualifications?|skills?|competencies|experience"
                 r"|abilities|knowledge|education))*(?: required| needed)?"
                 r"|must[ -]haves?|essentials?|your (?:profile|background|strengths)|you(?:'ll| will)? bring"
                 r"|(?:what )?we (?:expect|ask for|need)(?: from you)?|(?:what |who )?(?:we're|we are) looking for|who you are|about you"
                 r"|what (?:you'll|you will|you) (?:need|bring|have)(?: to (?:succeed|have))?"
                 r"|you(?: should)? have|what we(?: expect| need|'re looking for)|(?:the )?ideal candidate"
                 r"|you(?:'ll| will| might| may| could| would)? (?:might |may )?be a (?:good |great |strong )?fit(?: if)?(?: you)?"
                 r"|to be successful(?: in this role)?(?:,? you(?:'ll| will)? (?:need|have))?"),
    ("about", r"about (?:us|the (?:company|team))|who we are|(?:our |the )?(?:company|team|mission|values"
              r"|culture)(?: overview| description)?|(?:our |employee |company )?(?:benefits|perks)"
              r"(?: and (?:perks|benefits))?|what we offer|we offer|why (?:join us|work (?:with|for) us|us)"
              r"|compensation(?: and benefits)?|salary(?: range)?|pay(?: range)?|location|how to apply"
              r"|to apply|application process|(?:the )?(?:interview|hiring) process"
              r"|equal opportunit(?:y|ies)(?: employer| statement)?|job type|employment type|contract"
              r"|working hours|hours|schedule|department|start date|closing date|contact(?: us)?"),
)  # fmt: skip
_SECTION = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in _HEADINGS))


@dataclass(frozen=True)
class _Line:
    text: str
    section: str  # one of _HEADINGS, "intro" before the first heading, or "unknown"


_ITEM = re.compile(r"^(?:• ?|\d{1,2}[.)] )")


def _section_of(heading: str) -> str | None:
    text = heading.lower().replace("’", "'").replace("&", "and").strip(" :-–—_•\t*#?!.")
    match = _SECTION.fullmatch(re.sub(r"\s+", " ", text)) if len(text) <= 60 else None
    return match.lastgroup if match else None


# Two lower-case letters before the full stop, so "e.g. AWS" and "Ph.D. Physics" stay whole.
_SENTENCE = re.compile(r"(?<=[a-z\d)%][a-z\d)%][.!?])\s+(?=[A-Z])")


def _unwrap(lines: list[str]) -> list[str]:
    """Rejoin sentences that were broken to fit a page width."""
    result: list[str] = []
    for line in lines:
        previous = result[-1] if result else ""
        if (
            line
            and 60 <= len(previous) <= MAX_LINE
            and previous[-1] not in ".:;!?"
            and not _ITEM.match(line)
            and not _section_of(line)
        ):
            result[-1] = f"{previous} {line}"
        else:
            result.append(line)
    return result


def _read_lines(lines: list[str]) -> list[_Line]:
    result = []
    section = "intro"
    in_list = False
    for index, line in enumerate(lines):
        if not line:
            continue
        if name := _section_of(line):
            section, in_list = name, False
            continue
        before, colon, after = line.partition(":")
        name = _section_of(before) if colon else None
        if name and after.strip() and not is_bullet(line):
            # "Skills: Python" starts a section. "Location: Leeds" only describes one line.
            if name != "about":
                section = name
            result.append(_Line(after.strip(), name))
        elif _looks_like_heading(lines, index):
            section = "unknown"  # better than reading "Free lunch" as a requirement
        else:
            text = _ITEM.sub("", line)
            if text != line:
                in_list = True
            elif in_list and not lines[index - 1]:
                # A paragraph after the list, such as "Interested? Send us your CV."
                section, in_list = "unknown", False
            result += [_Line(sentence, section) for sentence in _SENTENCE.split(text)]
    return result


def _looks_like_heading(lines: list[str], index: int) -> bool:
    line = lines[index]
    if index == 0 or lines[index - 1] or is_bullet(line):
        return False
    if len(line) > 60 or len(line.split()) > 8 or line[-1] in ".;," or skill_spans(line):
        return False
    following = next((other for other in lines[index + 1 :] if other), "")
    return line.endswith((":", "?", "!")) or is_bullet(following)


# Importance

_PREFERRED = re.compile(
    r"\b(?:prefer(?:red|ably|ence)|nice[ -]to[ -]have|good to have|bonus|desirable|desired|ideally"
    r"|advantage(?:ous)?|beneficial|optional|a plus|an asset|would be great|(?:is|are) welcome)\b",
    re.IGNORECASE,
)
_REQUIRED = re.compile(
    r"\b(?:must|required?|requires|essential|mandatory|necessary|minimum|at least)\b", re.I
)
_NOT_NEEDED = re.compile(
    r"\b(?:not|never|isn't|aren't) (?:\w+ )?(?:required|necessary|needed|essential|mandatory)\b"
    r"|\bno (?:\w+ ){1,4}(?:required|necessary|needed)\b",
    re.IGNORECASE,
)
# Outside a requirements section, a sentence must ask for something to count.
_ASKS = re.compile(
    r"\b(?:must|required?|requires|looking for|seek(?:s|ing)?|you have|you'll have|you will have|you need"
    r"|you'll need|should have|experienced? (?:in|with|of|using)|proficien\w+|fluen\w+ (?:in|with)"
    r"|knowledge of|familiar\w* with|background in|skilled in|expertise in|degree in)\b",
    re.IGNORECASE,
)
_CLAUSE = re.compile(
    r";\s*|(?<=[a-z\d)+#])\.\s+(?=[A-Z])|,?\s+(?=\(?(?:ideally|preferably)\b)"
    r"|,\s+(?=(?:but|with|while|including)\b)",
)


def _clauses(line: str) -> list[str]:
    """Split where the importance can change, as in "Python required; Docker is a plus"."""
    result = []
    for aside in re.findall(r"\(([^()]{1,100})\)", line):
        # "Python (Docker is a plus)" says something of its own. "Python (required)" does not.
        if (_PREFERRED.search(aside) or _REQUIRED.search(aside)) and skill_spans(aside):
            line = line.replace(f"({aside})", "")
            result.append(aside)
    for clause in _CLAUSE.split(line):
        both = _PREFERRED.search(clause) and _REQUIRED.search(clause)
        result += re.split(r",\s+", clause) if both else [clause]
    return [clause for piece in result if (clause := piece.strip(" ,."))]


# Skills

_GAP = re.compile(r"[\s,/()&]*(?:(?:and/or|or|and)\b[\s,(]*)?", re.IGNORECASE)
_OR = re.compile(r"\bor\b", re.IGNORECASE)
_AND = re.compile(r"\band\b(?!/or)|&", re.IGNORECASE)
_EXAMPLES = re.compile(
    r"\b(?:such as|like|one of|any of|either|e\.?g\.?|for example)[\s,:(]*(?:the following[\s:]*)?$",
    re.I,
)
_USES = re.compile(r"\b(?:in|with|using|knowledge of|experience of|as)\s+$", re.IGNORECASE)


def _skill_groups(clause: str) -> list[tuple[tuple[str, ...], bool]]:
    """Skills in a clause, as groups of alternatives. The flag is false when it is a guess.

    "SQL and Python or R" gives [SQL] and [Python, R].
    """
    spans = skill_spans(clause)

    def linked(left: SkillSpan, right: SkillSpan) -> bool:
        return bool(_GAP.fullmatch(clause, left.end, right.start))

    runs: list[list[SkillSpan]] = []
    for index, span in enumerate(spans):
        after_previous = index > 0 and linked(spans[index - 1], span)
        before_next = index + 1 < len(spans) and linked(span, spans[index + 1])
        # "R" and "Go" need a hint: another skill beside them, or "experience with R".
        hinted = after_previous or before_next or _USES.search(clause[: span.start])
        if span.ambiguous and not hinted and clause.strip() != clause[span.start : span.end]:
            continue
        if after_previous and runs and runs[-1][-1] is spans[index - 1]:
            runs[-1].append(span)
        else:
            runs.append([span])

    groups = []
    for run in runs:
        gaps = [clause[left.end : right.start] for left, right in zip(run, run[1:], strict=False)]
        examples = bool(_EXAMPLES.search(clause[: run[0].start]))
        part = [run[0]]
        part_gaps: list[str] = []
        for gap, span in zip([*gaps, None], [*run[1:], None], strict=True):
            if gap is not None and (examples or not _AND.search(gap)):
                part.append(span)
                part_gaps.append(gap)
                continue
            names = tuple(dict.fromkeys(item.skill.name for item in part))
            slash = any("/" in g and not _OR.search(g) for g in part_gaps)
            if len(names) > 1 and (examples or any(_OR.search(g) for g in part_gaps)):
                groups.append((names, True))
            elif len(names) > 1 and slash and set(names) != {"HTML", "CSS"}:
                groups.append((names, False))  # "React/Vue" usually means either
            else:
                groups += [((name,), True) for name in names]
            part, part_gaps = [span], []
    return groups


# Experience and education

_NUMBERS = {
    word: number
    for number, word in enumerate(
        [
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
        ],
        start=1,
    )
}
_NUMBER = rf"\d{{1,2}}(?:\.\d)?|{'|'.join(_NUMBERS)}"
_YEARS = re.compile(
    rf"\b(?P<low>{_NUMBER})\s?(?:\(\d{{1,2}}\)\s?)?\+?"
    rf"(?:\s?(?:-|–|—|to|or)\s?(?:{_NUMBER}|more)\s?\+?)?\s?(?:years?|yrs?)\b(?!\s*-?\s*old|\s+of\s+age)",
    re.IGNORECASE,
)
# In prose, "20 years of experience" may describe the company.
_ASKS_YEARS = re.compile(
    r"\b(?:must|required?|requires|needs?|looking for|seek(?:s|ing)?|hiring|candidates?|applicants?"
    r"|you have|you'll have|you will have|should have|minimum|at least)\b",
    re.IGNORECASE,
)
_YEARS_LABEL = re.compile(r"[\s:(,–—-]*(?:experience\b)?[\s:(,–—-]*(?:minimum|at least)?\s*", re.I)
_DEGREE = re.compile(
    r"(?i:\b(?:bachelor|master|doctor)['’]?s\b|\bassociate['’]s\b|\bdoctorate\b"
    r"|\b(?:bachelor|master|doctor|associate) (?:degree|of (?:science|arts|engineering|technology"
    r"|business|laws?|education|commerce|nursing|medicine|philosophy)\b)"
    r"|\b(?:degree|diploma)\b(?! of)|\bdegree-level\b|\bhigh school\b)"
    r"|(?<!, )\b(?:Ph\.?D|MBA|MPhil|M\.?Eng|B\.?Eng|M\.?Tech|B\.?Tech|M\.?Sc|B\.?Sc|B\.?Com|LL\.?[BM]"
    r"|BBA|BCA|MCA|GED|B\.A|M\.A|B\.S|M\.S|B[AS]|M[AS](?! (?:Office|Excel|Word|SQL|Project|Teams"
    r"|Access|PowerPoint|Dynamics|Azure|Windows)))\b"
)


def _years(clause: str) -> tuple[float, tuple[str, ...]] | None:
    """The minimum years asked for, and the skills those years belong to."""
    match = _YEARS.search(clause)
    if not match:
        return None
    low = match["low"].lower()
    years = float(_NUMBERS.get(low) or low)
    if years > 60:
        return None
    names = [name for group, _ in _skill_groups(clause[match.end() :]) for name in group]
    if not names:  # "Python: 3 years"
        before = [span for span in skill_spans(clause) if span.end <= match.start()]
        if before and _YEARS_LABEL.fullmatch(clause, before[-1].end, match.start()):
            names = [before[-1].skill.name]
    return years, tuple(dict.fromkeys(names))


# Title

_LABEL = re.compile(r"(?i)^(?:job title|position title|position|role|title|vacancy)\s*:\s*(.+)$")
_SEEKING = re.compile(
    r"(?i)\b(?:looking for|seek(?:s|ing)?|hiring|recruiting|searching for)\s+(?:an?|our|the)?\s*"
    r"(?P<title>[^.,;:!?\n]{3,80}?)(?=\s+(?:to|who|with|for|in|at|that|based|on|and|joining)\b|[.,;:!?]|$)"
)
_NOISE = re.compile(
    r"(?i)\s*\((?:[mfwdxh]\s?/\s?)+[mfwdxh]\)|\s*\((?:remote|hybrid|on-?site|full[ -]time"
    r"|part[ -]time|contract)[^)]*\)|^(?:we are |we're |now )?hiring:?\s+(?:an? )?"
)


def _title(lines: list[str]) -> Found | None:
    for line in lines[:30]:
        if match := _LABEL.match(line):
            return Found(match[1].strip()[:200], line[:300], "high")
    first = next((line for line in lines if line), "")
    if len(first) <= 120 and len(first.split()) <= 14 and first[-1:] not in {".", "?", "!"}:
        for part in split_parts(_NOISE.sub("", first)):
            if TITLE_WORD.search(part) and not _SEEKING.search(part):
                return Found(part, first, "high")
    for line in (sentence for text in lines[:30] for sentence in _SENTENCE.split(text)):
        match = _SEEKING.search(line)
        if match and TITLE_WORD.search(match["title"]):
            title = re.sub(r"(?i)^(?:(?:talented|passionate|motivated|enthusiastic|experienced"
                           r"|skilled|dedicated|highly|and|driven|new)\s+)+", "", match["title"])  # fmt: skip
            return Found(title[:1].upper() + title[1:], line[:300], "medium")
    return None


# All together


def _plain_lines(description: str) -> list[str]:
    """Job descriptions are often pasted with Markdown headings and bold text."""
    plain = re.sub(r"\*\*|__|^[ \t]{0,3}#{1,6}[ \t]+", "", description, flags=re.M)
    return _unwrap(bounded_lines(normalize_text(plain)))


def analyze_job(description: str) -> JobProfile:
    text_lines = _plain_lines(description)
    lines = _read_lines(text_lines)
    has_requirements = any(line.section in {"required", "preferred"} for line in lines)
    found = [
        requirement
        for line in lines
        if line.section != "about" and not mentions_protected_characteristic(line.text)
        for requirement in _requirements(line, has_requirements)
    ]
    return JobProfile(_title(text_lines), _merge(found)[:MAX_REQUIREMENTS])


def protected_lines(description: str) -> list[str]:
    """Lines left out because they ask for personal characteristics."""
    return [
        sentence
        for line in _plain_lines(description)
        for sentence in _SENTENCE.split(_ITEM.sub("", line))
        if mentions_protected_characteristic(sentence)
    ]


def _requirements(line: _Line, has_requirements: bool) -> list[Requirement]:
    evidence = line.text.replace("\t", "  ")[:500]
    result: list[Requirement] = []
    in_requirements = line.section in {"required", "preferred"}
    if line.section == "responsibilities" and len(line.text.split()) > 1:
        result.append(Requirement("responsibility", "required", evidence, evidence, "high"))

    for clause in _clauses(line.text):
        preferred = _PREFERRED.search(clause)
        if _NOT_NEEDED.search(clause) and not preferred:
            continue
        asked = in_requirements or bool(_ASKS.search(clause) or preferred)
        period = _years(clause)
        if period and not in_requirements:
            if re.search(r"(?i)\bexperience\b", clause) and (
                _ASKS_YEARS.search(clause)
                or re.search(rf"{TITLE_WORD.pattern} with\b", clause, re.I)
            ):
                asked = True
            else:
                period = None

        importance: Importance = "required"
        if preferred or (line.section == "preferred" and not _REQUIRED.search(clause)):
            importance = "preferred"
        confidence: Confidence = "high" if in_requirements else "medium"
        shown = clause.replace("\t", "  ")[:500]

        groups = _skill_groups(clause)
        if asked:
            for names, certain in groups:
                level = confidence if certain else "low"
                text = " or ".join(names)
                result.append(Requirement("skill", importance, text, evidence, level, names))
            if period:
                years, names = period
                result.append(
                    Requirement("experience", importance, shown, evidence, confidence, names, years)
                )
            if _DEGREE.search(clause):
                result.append(Requirement("education", importance, shown, evidence, confidence))
        elif not has_requirements or line.section in {"responsibilities", "stack", "unknown"}:
            # Mentioned, but nobody asked for it. Let the recruiter decide.
            result += [
                Requirement("skill", "preferred", " or ".join(names), evidence, "low", names)
                for names, _ in groups
            ]

    if in_requirements and not result and len(evidence.split()) > 1:
        # Nothing the rules understand. Keep it, so no requirement disappears unnoticed.
        if _NOT_NEEDED.search(line.text):
            return []
        importance = "preferred" if line.section == "preferred" else "required"
        if _PREFERRED.search(line.text):
            importance = "preferred"
        result.append(Requirement("technical", importance, evidence, evidence, "medium"))
    return result


def _merge(found: list[Requirement]) -> list[Requirement]:
    """Remove repeats. The stronger and more certain mention wins."""
    order = {"high": 0, "medium": 1, "low": 2}

    def rank(item: Requirement) -> tuple[bool, int]:
        return item.importance == "preferred", order[item.confidence]

    best: dict[tuple, Requirement] = {}
    for item in found:
        subject = frozenset(item.skills) if item.kind == "skill" else item.text.lower()
        key = (item.kind, subject)
        if key not in best or rank(item) < rank(best[key]):
            best[key] = item

    choices = [set(i.skills) for i in best.values() if i.kind == "skill" and len(i.skills) > 1]
    # A passing mention of React adds nothing to "React or Vue".
    kept = [
        item
        for item in best.values()
        if not (
            item.kind == "skill"
            and item.confidence == "low"
            and len(item.skills) == 1
            and any(item.skills[0] in choice for choice in choices)
        )
    ]
    # "React or Vue" adds nothing when React is needed anyway.
    alone = {i.skills[0]: i.importance for i in kept if i.kind == "skill" and len(i.skills) == 1}
    return [
        item
        for item in kept
        if not (
            item.kind == "skill"
            and len(item.skills) > 1
            and any(alone.get(name) in {"required", item.importance} for name in item.skills)
        )
    ]
