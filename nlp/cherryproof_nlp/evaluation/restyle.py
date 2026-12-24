"""Shows the jobs and degrees of a public resume in another layout.

All public resumes come from one website and look alike. A model that only saw those learns the
website and not resumes. Here the same titles and degrees are written the way other people do.
Some layouts are kept out of the training, to test the model on a layout that it never saw.
"""

import random
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from cherryproof_nlp.evaluation.public_resumes import _answer, _day, _degree
from cherryproof_nlp.evaluation.reading import UNKNOWN

# T title, C employer, P place, D dates. "/" starts a new line and "~" is a wide gap.
JOB_LAYOUTS = (
    "T, C ~ D", "T at C / D", "T | C | D", "T | C | P | D", "C ~ P / T ~ D", "C, P / T / D",
    "D / T / C, P", "D ~ T, C", "T (D) / C, P", "T / C | D", "C - T ~ D", "T - C, P ~ D",
    "T ~ D / C", "T ~ D / C, P", "C ~ D / T", "C / T | D", "D | T | C", "T, C, P (D)",
    "T – C / D | P", "C | P | D / T", "D: T, C", "T · C · D",
)  # fmt: skip
UNSEEN_JOB_LAYOUTS = ("T @ C ~ D", "C (D) / T", "D / C – T", "T / C / P / D", "T, D / C ~ P")
# G degree, F subject, S school, P place, Y year or years.
EDUCATION_LAYOUTS = (
    "G in F, S, Y", "G F ~ Y / S", "G in F ~ Y / S, P", "S ~ Y / G, F", "S, P / G in F / Y",
    "G, F / S ~ Y", "G F, S (Y)", "Y ~ G F, S", "S | G in F | Y", "G in F | S | Y", "G F / S, Y",
    "G / S / Y", "S / G F / Y", "Y / G in F / S", "S – G in F, Y", "G (F) / S ~ Y", "G F ~ S ~ Y",
    "G, S, Y", "S, G F, Y", "G – F / S, P / Y",
)  # fmt: skip
UNSEEN_EDUCATION_LAYOUTS = ("G F - S ~ Y", "S (Y) / G in F", "Y: G F, S", "G in F at S / Y")

DEGREES = (
    "BSc", "BSc (Hons)", "B.Sc.", "BA (Hons)", "BEng", "MEng", "B.Tech", "M.Tech", "MSc", "M.Sc.",
    "MA", "BA", "BBA", "MBA", "BCom", "LLB", "LLM", "PhD", "MPhil", "BFA", "MFA", "BS", "MS", "BEd",
    "Bachelor", "Bachelor's degree", "Master's degree", "Master", "Bachelor of Engineering",
    "Bachelor of Technology", "Bachelor of Commerce", "Master of Engineering", "Master of Research",
    "Licence", "Laurea", "Licenciatura", "Diplom", "Magister", "Vocational degree",
    "Higher National Diploma", "HND", "Diploma", "Advanced Diploma", "Postgraduate Diploma",
    "Foundation Degree", "Certificate", "Level 2 Certificate", "Associate degree", "A-levels",
    "BTEC National Diploma", "Apprenticeship", "Bootcamp Certificate", "Nursing Diploma",
)  # fmt: skip
_CITIES = (
    "Amsterdam Ankara Athens Auckland Bangalore Barcelona Belgrade Berlin Birmingham Bologna"
    " Bordeaux Brighton Bristol Brussels Bucharest Budapest Cairo Cardiff Chennai Copenhagen Delhi"
    " Dhaka Dublin Dundee Durban Edinburgh Florence Geneva Ghent Glasgow Granada Hamburg Helsinki"
    " Karachi Kent Kingston Krakow Lagos Lahore Leicester Lille Lima Lisbon Ljubljana London Lyon"
    " Madrid Manchester Manila Melbourne Milan Mumbai Munich Nairobi Naples Nice Osaka Oslo Ottawa"
    " Oxford Plymouth Prague Quebec Reading Rome Rotterdam Seville Sheffield Singapore Stockholm"
    " Sydney Tallinn Toronto Tunis Turin Utrecht Valencia Vienna Vilnius Warsaw Zagreb Zurich"
)
_SCHOOLS = (
    "University of {}", "University of {}", "{} University", "{} College", "{} Business School",
    "Technical University of {}", "{} Institute of Technology", "Universidad de {}", "{} Academy",
    "Universität {}", "Università di {}", "Université de {}", "{} School of Economics",
    "National University of {}", "{} Metropolitan University", "{} School of Art", "{} Polytechnic",
    "{} Code School", "City of {} College", "{} Technical College", "{} Community College",
)  # fmt: skip
_ASIDES = (
    "online shop", "small design agency", "family business", "250 employees", "retail chain",
    "software for hotels", "startup", "part-time", "contract", "remote", "logistics", "charity",
)  # fmt: skip
_REMARKS = ("Grade: 2:1", "GPA: 3.7", "Thesis on local history", "With honours", "Exchange: Spain")
_MONTHS = "January February March April May June July August September October November December"


@dataclass
class _Style:
    """The choices one writer makes for the whole resume."""

    chance: random.Random
    job: str
    education: str
    date: Callable[[int, int | None], str]
    dash: str
    now: str
    empty_line: bool


def restyle(
    entries: Sequence[dict[str, str]], chance: random.Random, unseen: bool = False
) -> tuple[str, dict]:
    """The text of a resume in one of the layouts, and its answers."""
    jobs, schools = (
        (UNSEEN_JOB_LAYOUTS, UNSEEN_EDUCATION_LAYOUTS)
        if unseen
        else (JOB_LAYOUTS, EDUCATION_LAYOUTS)
    )
    style = _Style(
        chance,
        chance.choice(jobs),
        chance.choice(schools),
        chance.choice(
            (
                lambda year, month: f"{_name(month)[:3]} {year}" if month else f"{year}",
                lambda year, month: f"{_name(month)} {year}" if month else f"{year}",
                lambda year, month: f"{month:02}/{year}" if month else f"{year}",
                lambda year, _: f"{year}",
            )
        ),
        chance.choice((" - ", " – ", "-", " to ")),
        chance.choice(("Present", "present", "Current", "now")),
        chance.random() < 0.8,
    )
    experience, education = [], []
    key: dict[str, list] = {"jobs": [], "education": []}
    for values in entries:
        if values.keys() & {"JTIT", "COMP"}:
            _add_job(values, style, experience, key["jobs"])
        elif values.keys() & {"DGRE", "SCHO"}:
            _add_education(values, style, education, key["education"])
    parts = [("Experience", experience), ("Education", education)]
    if chance.random() < 0.3:
        parts.reverse()
    between = "\n\n" if style.empty_line else "\n"
    return (
        "\n\n".join(f"{name}\n\n{between.join(blocks)}" for name, blocks in parts if blocks) + "\n",
        key,
    )


def _name(month: int) -> str:
    return _MONTHS.split()[month - 1]


def _add_job(values: dict[str, str], style: _Style, blocks: list[str], answers: list) -> None:
    chance = style.chance
    title, company = _answer(values.get("JTIT")), _answer(values.get("COMP"))
    start, end = _day(values.get("JSTD", "")), _day(values.get("EDDT", ""))
    if not (title and company and start and end) or UNKNOWN in (start, end) or start == "present":
        return
    if len(title) > 80:
        return
    dates = style.dash.join(
        style.now if day == "present" else _shown(day, style) for day in (start, end)
    )
    said = company
    if chance.random() < 0.12:
        aside = chance.choice(_ASIDES)
        said += chance.choice((f" ({aside})", f", {aside}"))
    header = _fill(style.job, {"T": title, "C": said, "P": _place(values, "J"), "D": dates})
    sentences = [part.strip() for part in re.split(r"(?<=[.;])\s", values.get("JDES", ""))]
    bullet = "• " if chance.random() < 0.8 else ""
    body = [f"{bullet}{part[:150]}" for part in sentences if len(part) > 20][: chance.randint(0, 4)]
    if body and not bullet:
        body = [part if part.endswith(".") else f"{part}." for part in body]
    blocks.append("\n".join([*header, *body]))
    answers.append([title, company, _day_of(start, style), _day_of(end, style)])


def _add_education(values: dict[str, str], style: _Style, blocks: list[str], answers: list) -> None:
    chance = style.chance
    degree, school = _degree(values.get("DGRE")), _answer(values.get("SCHO"))
    subject = _answer(values.get("STUY")) or ""
    if not (degree and school) or len(degree) > 60 or len(school) > 80 or len(subject) > 60:
        return
    if chance.random() < 0.4:
        degree = chance.choice(DEGREES)
    if chance.random() < 0.4:
        school = chance.choice(_SCHOOLS).format(chance.choice(_CITIES.split()))
    found = re.search(r"(?:19|20)\d\d", values.get("GRYR", ""))
    year = int(found[0]) if found else chance.randint(1985, 2023)
    years = (
        f"{year}" if chance.random() < 0.5 else f"{year - chance.randint(1, 5)}{style.dash}{year}"
    )
    lines = _fill(
        style.education,
        {"G": degree, "F": subject, "S": school, "P": _place(values, "S"), "Y": years},
    )
    if chance.random() < 0.25:
        lines.append(chance.choice(_REMARKS))
    blocks.append("\n".join(lines))
    answers.append([degree, school])


def _shown(day: str, style: _Style) -> str:
    year, _, month = day.partition("-")
    return style.date(int(year), int(month) if month else None)


def _day_of(day: str, style: _Style) -> str:
    """The answer cannot be more precise than what the text says."""
    if day == "present":
        return day
    return day[:4] if _shown(day, style) == day[:4] else day


def _place(values: dict[str, str], kind: str) -> str:
    city, state = values.get(f"{kind}CIT", ""), values.get(f"{kind}STA", "")
    return ", ".join(part for part in (city.strip(" ,"), state.strip(" ,")) if part)


def _fill(layout: str, values: dict[str, str]) -> list[str]:
    """The lines of a layout. The mark in front of an empty value is left out too."""
    lines = []
    for line in layout.split(" / "):
        parts = re.split(r"\b([A-Z])\b", line)
        text = ""
        for mark, letter in zip(parts[0::2], [*parts[1::2], ""], strict=True):
            if letter and not values[letter]:
                continue
            text += (mark if text or mark.strip() == "(" else "") + values.get(letter, "")
        text = text.replace(" ~ ", "\t").strip(" ,|·-–")
        if text.count("(") > text.count(")"):
            text += ")"
        if text:
            lines.append(text)
    return lines
