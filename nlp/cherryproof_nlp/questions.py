"""Turns a recruiter's question into something the application can look up.

This only reads the question. It never answers it, so it cannot invent anything about a candidate.
Words that were not understood are returned too, so that the recruiter can see what was ignored.
"""

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Literal, get_args

from cherryproof_nlp.extraction.protected import mentions_protected_characteristic
from cherryproof_nlp.extraction.skills import canonical_skill, skill_spans

Intent = Literal[
    "find",  # candidates with certain skills, experience or words
    "check",  # does this person have this skill
    "compare",
    "rank",  # who fits a job best
    "summarize",
    "missing",  # required skills that are often not found
    "explain",  # how a score was calculated
    "common_skills",
    "jobs",  # which jobs there are
    "hiring",  # what happened after the scores: decisions, stages, interviews and notes
    "unknown",
]
INTENTS: tuple[Intent, ...] = get_args(Intent)


@dataclass(frozen=True)
class Question:
    intent: Intent
    skills: tuple[str, ...] = ()
    any_skill: bool = False  # "Python or Java" instead of "Python and Java"
    min_years: float | None = None
    under_years: float | None = None
    words: tuple[str, ...] = ()  # to look for in job titles, companies and places
    people: tuple[str, ...] = ()
    unclear_people: tuple[tuple[str, ...], ...] = ()  # one group for each name several people have
    jobs: tuple[str, ...] = ()  # more than one when the question does not say which
    applicants: bool = False  # only people who applied for the job
    most_experience: bool = False  # the most experienced first
    earlier_people: bool = False  # "them", "these candidates"
    without: bool = False  # asks for people who do not have something
    change: bool = False  # wants something to be changed, sent or deleted
    personal: bool = False  # asks about age, gender, religion and so on
    ignored: tuple[str, ...] = ()


# Words that carry no meaning for a lookup, or that the rules below already understand.
_PLAIN_WORDS = """
a about across against all also am among an and any anybody anyone applicant applicants applied
apply are around as asked at background be been best between breakdown but by calculate
calculated calculation can candidate candidates check common commonly compare compared
comparison could count cv cvs describe did difference differences do does each everybody
everyone experience experienced explain find fit fits for frequently from gap gaps get give good
had hardest has have having he her him his how i in into is it its job jobs knew know knowing
knowledge known knows lack lacking lacks least list look longest looking made many match
matched matches
matching me missing most much my need needs no not of often on one or our out over overview
people person persons please popular position positions profile profiles qualified rank ranking
rate relevance relevant required requirement requirements resume resumes role roles score scored
scores scoring search she should show side skill skilled skills so some somebody someone
strongest such suitable suited summarise summarised summarize summarized summary tell than that
the their them there these they this those to together top up use used uses using vacancy versus
vs want was we well were what when where which who whom whose why will with work worked working
works would year years yes yet you your
"""
_PLAIN = frozenset(_PLAIN_WORDS.split())
# Also first or last names. They only count as a name when written with a capital letter.
_ALSO_NAMES = frozenset(("case", "chase", "mark", "may", "rich", "will"))
_NUMBER_WORDS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_NUMBERS = {word: value for value, word in enumerate(_NUMBER_WORDS, 1)}
_NUMBER = rf"(\d{{1,2}}(?:\.\d)?|{'|'.join(_NUMBERS)})"
_YEAR = r"\s*(?:years?|yrs?)\b(?:'? of\b)?"
_BETWEEN = re.compile(rf"\b(?:between )?{_NUMBER}\s*(?:-|–|to|and)\s*{_NUMBER}{_YEAR}", re.I)
_UNDER = re.compile(
    rf"\b(?:under|below|less than|fewer than|up to|at most|no more than)\s+{_NUMBER}{_YEAR}", re.I
)
_AT_LEAST = re.compile(
    rf"\b(?:(?:at least|more than|over|above|minimum(?: of)?|min)\s+)?{_NUMBER}"
    rf"(?:\s*\+|\s*(?:or more|plus))?{_YEAR}(?: or more\b)?",
    re.I,
)
_PERSONAL = re.compile(
    r"\b(?:young(?:er|est)?|old(?:er|est)?|age[ds]?|elderly|(?:fe)?males?|m[ae]n|wom[ae]n|girls?|boys?"
    r"|lad(?:y|ies)|gender|sex|married|unmarried|single mothers?|pregnan\w+|parents?|mothers?"
    r"|fathers?|religio\w+|christians?|muslims?|jews?|jewish|hindus?|sikhs?|buddhists?|atheists?"
    r"|nationalit\w+|citizen\w*|immigrants?|foreign\w*|ethnic\w*|race|racial|gay|lesbian|transgender"
    r"|disab\w+|handicap\w*|attractive|good[- ]looking|photos?|pregnancy)\b",
    re.I,
)
_CHANGE = re.compile(
    r"(?:please |kindly |can you |could you |you should )*"
    r"(?:delete|remove|erase|reject|hire|fire|edit|change|rename|update|add|create|upload|send"
    r"|e-?mail|invite|contact|move)\b"
)
# What happens after the scores. "Interviewing" and "user interviews" are skills.
_HIRING = re.compile(
    r"(?<!user )\binterview(?:s|ed)?\b|\bfollow(?:ed|ing)?[- ]?ups?\b|\bshort-?list\w*\b"
    r"|\bhiring (?:board|stages?)\b|(?:P|\b(?:which|what|whose|their|his|her|current)) stage\b"
    r"|\b(?:contacted|hired|rejected)\b|\b(?:job )?offers?\b|\bwaiting\b"
    r"|\bmy (?:notes?|decisions?)\b|\bnotes? (?:about|on|for|of)\b|\bdid (?:i|we) decide\b"
)
# "The best people to interview" asks for a ranking, not for what happened.
_PLANS = re.compile(r"\b(?:to|should (?:i|we)) (?:interview|short-?list|hire|invite|contact)\b")
_LACKING = r"(?:missing|lack\w*|without|don'?t|doesn'?t|do not|does not|not have|no)"
_BLANK = "\0"  # stands in for text that is already understood
_WORD = re.compile(r"[^\W_][\w'’.&+#-]*[\w+#]|[^\W_]")

# The first rule that fits decides. `S` is a skill and `P` a person in the simplified question.
_RULES: tuple[tuple[Intent, re.Pattern[str]], ...] = tuple(
    (intent, re.compile(pattern))
    for intent, pattern in (
        ("compare", r"\bcompar\w+|\bversus\b|\bvs\b|\bdifferences? between\b|\bside by side\b"),
        (
            "common_skills",
            r"\b(?:common|popular|frequent|typical)\w*\s+skills?\b(?!.*\bmissing\b)"
            r"|\bwhat skills do (?:my|the|our)\b",
        ),
        (
            "jobs",
            r"^(?!.*\b(?:candidates?|applicants?|people|who)\b).*\b(?:my|our|open|many|all) jobs\b",
        ),
        (
            "explain",
            r"\b(?:explain|why|breakdown|break down)\b.*"
            r"(?:\b(?:scor\w+|rank\w*|match\w*|calculat\w+)|P|J)"
            r"|\bhow\b.*\b(?:scor\w+|rank\w*|calculat\w+|weigh\w*)|P.*\bscored?\b",
        ),
        (
            "missing",
            r"\b(?:missing|lack\w*|gaps?|shortage|hard(?:est)? to find|rarest|not found)\b",
        ),
        ("check", r"P.*S|S.*P"),
        ("rank", r"\b(?:best|top|strongest|rank\w*|suit\w*|fits?|most relevant|most qualified)\b"),
        (
            "summarize",
            r"\bsummar\w+|\btell me about\b|\boverview\b|\bdescribe\b|\bbackground\b"
            r"|\bprofiles?\b|P",
        ),
        (
            "find",
            r"\b(?:find|show|list|who|which|how many|search|any\w*|candidates?|applicants?|people"
            r"|applied|give me|need|looking for)\b|S|Y",
        ),
    )
)


def understand(
    question: str,
    jobs: Mapping[str, str],
    people: Mapping[str, str],
    known_skills: Collection[str] = (),
) -> Question:
    """`jobs` and `people` give the title or name for each key. `known_skills` are the ones the
    recruiter added, which the dictionary does not have."""
    text = " ".join(question.replace("’", "'").replace(_BLANK, "").split())
    marks: list[tuple[int, int, str]] = []

    def take(start: int, end: int, mark: str) -> None:
        nonlocal text
        end += 2 * text.startswith("'s", end)
        marks.append((start, end, mark))
        text = text[:start] + _BLANK * (end - start) + text[end:]

    named, unclear = _full_names(text, people, take)
    titles, title_spans = _titles(text, jobs)
    for start, end in title_spans:
        take(start, end, "J")
    skills = _skills(text, known_skills, take)
    more_named, more_unclear = _parts_of_names(text, people, {*named, *sum(unclear, ())}, take)
    named += more_named
    unclear += more_unclear
    low, high = _years(text, take)

    simple = _simplified(text, marks)
    personal = bool(_PERSONAL.search(text)) or mentions_protected_characteristic(text)
    intent = next((name for name, rule in _RULES if rule.search(simple)), "unknown")
    without = bool(
        skills
        and not (named or unclear)
        and re.search(rf"\b{_LACKING}\b[^S]{{0,40}}S", simple)
        and re.search(r"\b(?:who|which|find|show|list|candidates?|people|anyone)\b", simple)
    )
    if without:
        intent = "find"
    if _HIRING.search(_PLANS.sub("", simple) if intent == "rank" else simple):
        intent = "hiring"
    words = _words_to_search(text) if intent == "find" else ()
    searched = {word.lower() for word in words}
    left = [word for word in _WORD.findall(text) if word.lower().removesuffix("'s") not in _PLAIN]
    if intent == "find" and not (words or skills or titles or low or high) and left:
        words = tuple(dict.fromkeys(left))  # "nurses" alone is enough to search for
        left = []
    return Question(
        intent=intent,
        skills=tuple(skills),
        any_skill=len(skills) > 1 and bool(re.search(r"S\s*,?\s*or\s*S", simple)),
        min_years=low,
        under_years=high,
        words=words,
        people=tuple(named),
        unclear_people=tuple(unclear),
        jobs=tuple(titles),
        most_experience=bool(re.search(r"\bmost (?:years|experience)|\blongest\b", simple)),
        applicants=bool(re.search(r"\b(?:applied|applicants?|apply)\b", simple)),
        earlier_people=bool(
            re.search(r"\b(?:them|these|those|they|their|him|her|his|he|she|both)\b", simple)
        ),
        without=without,
        change=bool(_CHANGE.match(simple)),
        personal=personal,
        ignored=tuple(dict.fromkeys(word for word in left if word.lower() not in searched)),
    )


def _phrase(words: str) -> re.Pattern[str]:
    spaced = r"[\s-]+".join(re.escape(word) for word in re.split(r"[\s-]+", words))
    return re.compile(rf"(?<![\w-]){spaced}(?:s|es)?(?![\w-])", re.IGNORECASE)


def _groups(entries: Mapping[str, str]) -> dict[str, list[str]]:
    """Keys by name, longest name first."""
    groups: dict[str, list[str]] = {}
    for key, name in entries.items():
        if plain := " ".join((name or "").lower().split()):
            groups.setdefault(plain, []).append(key)
    return dict(sorted(groups.items(), key=lambda item: -len(item[0])))


def _full_names(text, people, take) -> tuple[list[str], list[tuple[str, ...]]]:
    named, unclear = [], []
    lowered = text.lower()
    for name, keys in _groups(people).items():
        if name.split()[0] not in lowered or (" " not in name and _is_ordinary(name)):
            continue
        if match := re.search(rf"(?<!\w){re.escape(name)}(?!\w)", lowered):
            if len(lowered) != len(text):
                continue  # a letter that changes length in lower case, so positions differ
            take(*match.span(), "P")
            lowered = lowered[: match.start()] + _BLANK * len(match[0]) + lowered[match.end() :]
            named += keys if len(keys) == 1 else []
            unclear += [tuple(keys)] if len(keys) > 1 else []
    return named, unclear


def _is_ordinary(word: str) -> bool:
    return word in _PLAIN | _ALSO_NAMES or len(word) < 2 or bool(_PERSONAL.fullmatch(word))


def _parts_of_names(text, people, taken, take) -> tuple[list[str], list[tuple[str, ...]]]:
    """A first or last name is enough when only one candidate has it."""
    owners: dict[str, set[str]] = {}
    for key, name in people.items():
        for part in (name or "").lower().split():
            if key not in taken and len(part) > 1:
                owners.setdefault(part, set()).add(key)
    named, unclear = [], []
    previous: set[str] = set()
    end_of_previous = -1
    for index, match in enumerate(_WORD.finditer(text)):
        word = match[0].removesuffix("'s")
        found = owners.get(word.lower())
        if not found or (_is_ordinary(word.lower()) and (index == 0 or not word[0].isupper())):
            continue
        both = previous & found if match.start() == end_of_previous + 1 else set()
        if both:  # "Priya Nair" for "Priya Anita Nair": two words, one person
            (named if len(previous) == 1 else unclear).pop()
            found = both
        named += found if len(found) == 1 else []
        unclear += [tuple(sorted(found))] if len(found) > 1 else []
        previous, end_of_previous = found, match.end()
        take(match.start(), match.start() + len(word), "P")
    return list(dict.fromkeys(named)), unclear


_BEFORE_JOB = r"(?:for|against|to|in|at|of|as)\s+(?:(?:the|a|an|our|my|this)\s+)?"
_AFTER_JOB = (
    r"\s+(?:job|role|position|vacancy|opening|score|applicants?|requirements?|match(?:es)?)\b"
)


def _titles(text: str, jobs: Mapping[str, str]) -> tuple[list[str], list[tuple[int, int]]]:
    """Find job titles. "Data analysts" alone can also mean people, so a job needs a hint."""
    finding = re.match(r"(?:find|show|list|search|who are|which|how many|any)\b", text, re.I)
    asks_for_job = re.search(r"\b(?:appl(?:y|ied|icants?)|best|top|rank\w*|scor\w+)\b", text, re.I)
    for title, keys in _groups(jobs).items():
        for match in _phrase(title).finditer(text):
            hinted = re.search(_BEFORE_JOB + "$", text[: match.start()], re.I) or re.match(
                _AFTER_JOB, text[match.end() :], re.I
            )
            if hinted or asks_for_job or not finding:
                return keys, [match.span()]
    # Part of a title, such as "the analyst role" for "Senior Data Analyst".
    best: tuple[int, tuple[int, int]] | None = None
    keys = []
    for title, owners in _groups(jobs).items():
        words = title.split()
        for size in range(len(words), 0, -1):
            runs = (" ".join(words[i : i + size]) for i in range(len(words) - size + 1))
            span = next((s for run in runs if (s := _part_of_title(run, text))), None)
            if span:
                if best is None or size > best[0]:
                    best, keys = (size, span), [*owners]
                elif size == best[0]:
                    keys += owners
                break
    return keys, [best[1]] if best else []


def _part_of_title(run: str, text: str) -> tuple[int, int] | None:
    if all(word in _PLAIN or len(word) < 3 for word in run.split()):
        return None
    for match in _phrase(run).finditer(text):
        before = re.search(r"\b(?:for|against)\s+(?:the |a |an |our |my )?$", text[: match.start()])
        after = re.match(r"\s+(?:job|role|position|vacancy|opening|score)\b", text[match.end() :])
        # "Good at Python" is about a skill, even when there is a job called Python Developer.
        if after or (before and not canonical_skill(run)):
            return match.span()
    return None


def _skills(text: str, known: Collection[str], take) -> list[str]:
    found = [(span.start, span.end, span.skill.name) for span in skill_spans(text)]
    for name in known:
        if not canonical_skill(name):
            found += [(*match.span(), name) for match in _phrase(name).finditer(text)]
    # In a list of skills, "excel" and "go" are skills without a capital letter too.
    for match in re.finditer(r"(?:\b(?:with|knows?|knowing|using|and|or|in)|,)\s+([\w+#.]+)", text):
        word = match[1].rstrip(".")
        if (skill := canonical_skill(word)) and word.lower() not in _PLAIN:
            found.append((match.start(1), match.start(1) + len(word), skill.name))
    names: dict[str, None] = {}
    end = 0
    for start, stop, name in sorted(found, key=lambda item: (item[0], -item[1])):
        if start >= end:
            names[name] = None
            take(start, stop, "S")
            end = stop
    return list(names)


def _years(text: str, take) -> tuple[float | None, float | None]:
    def number(value: str) -> float:
        return float(_NUMBERS.get(value.lower(), 0) or value)

    if match := _BETWEEN.search(text):
        low, high = sorted((number(match[1]), number(match[2])))
        take(*match.span(), "Y")
        return low, high
    if match := _UNDER.search(text):
        take(*match.span(), "Y")
        return None, number(match[1])
    if match := _AT_LEAST.search(text):
        take(*match.span(), "Y")
        return number(match[1]), None
    return None, None


def _simplified(text: str, marks: list[tuple[int, int, str]]) -> str:
    """Lower case, with one capital letter for each skill, person, job title or number of years."""
    result = text.lower()
    for start, end, mark in sorted(marks, reverse=True):
        result = result[:start] + mark + result[end:]
    return result


def search_form(word: str) -> str:
    """The part of a word that its singular and plural share: "nurses" gives "nurse"."""
    word = word.removesuffix("'s")
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3]
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _words_to_search(text: str) -> tuple[str, ...]:
    """The kind of person ("senior nurses") and the place ("in London")."""
    kind = re.search(
        r"\b(?:find|show(?: me)?|list|search for|looking for|need|which|any|how many|get(?: me)?)"
        r"\s+(?P<kind>.*?)(?=$|[?,;.](?:\s|$)|\s(?:with|who|that|in|from|near|at|having|knowing"
        r"|have|has|had|know|are|is|was|were|do|does|did|can|could|will|would|should|might|must"
        r"|for|and|to)\b)",
        text,
        re.I,
    )
    place = re.search(
        r"\b(?:in|from|near|based in|living in|worked at|work at|works at)\s+(?:the\s+)?"
        r"(?P<place>[^\W\d_][\w.'-]*(?:\s+[A-Z][\w.'-]*)*)",
        text,
    )
    kinds = _WORD.findall(kind["kind"] if kind else "")
    places = _WORD.findall(place["place"] if place else "")
    return tuple(dict.fromkeys(w for w in kinds + places if w.lower() not in _PLAIN))
