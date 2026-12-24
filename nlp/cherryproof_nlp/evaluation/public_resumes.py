"""Real resumes from a public collection. Their web pages mark every job title, date and degree.

The people who wrote the resumes filled in those fields themselves, so the fields are the correct
answers. The pages are turned back into documents, because the collection's own PDF files lost
their layout. Nothing here uses the rules that are being measured. The guide is in
evaluation/README.md.
"""
# ruff: noqa: S311 (the choices have to be the same every time, not secret)

import random
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser

from cherryproof_nlp.evaluation.documents import LAYOUTS
from cherryproof_nlp.evaluation.reading import UNKNOWN

GROUP_SIZE = 300
SEED = 20261223
# How often each kind of file is used. Scans are slow to read, so there are few of them.
KINDS = {"one-column": 6, "docx": 3, "scan": 1}

# The collection replaced employers and cities with "Company Name" and "City , State". No real
# resume says that, so invented ones take their place.
COMPANIES = (
    "Alder & Finch", "Bluepine Logistics", "Brightwater Health", "Calloway Group",
    "Corvid Analytics", "Dunmore Foods Inc", "Eastgate Hospital", "Fernhill Partners LLC",
    "Graniteworks", "Harborline Bank", "Ironbridge Systems", "Juniper Lane Media",
    "Kestrel Insurance", "Larkfield Schools", "Maplecrest Hotels", "Northgate Energy",
    "Orchard Row", "Pinnacle Freight Co.", "Quillstone", "Redwood Retail Corp",
    "Silverbrook", "Tidewater Construction", "Umberfield Farms", "Westmere University",
)  # fmt: skip
PLACES = (
    ("Austin", "TX"), ("Denver", "CO"), ("Columbus", "OH"), ("Portland", "OR"),
    ("San Diego", "CA"), ("Tampa", "FL"), ("Kansas City", "MO"), ("Raleigh", "NC"),
    ("Salt Lake City", "UT"), ("Newark", "NJ"), ("Boise", "Idaho"), ("Atlanta", "Georgia"),
)  # fmt: skip

_FIELD = re.compile(r"(?:\d+|[0-9a-f]{8}-[0-9a-f-]{27})([A-Z]{4})\d+")
_ON_ONE_LINE = {"jobdates", "datesWrapper", "dates_wrapper"}
_NEW_LINE = {"div", "p", "ul", "ol", "table", "tr", "td", "br", "li", "h1", "h2", "h3", "h4"}
_NEVER_CLOSED = {"br", "hr", "img", "input", "meta", "link", "wbr"}
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


@dataclass
class PublicResume:
    """`text` is what the document says, and `key` has the same form as in answer_key.json.

    `entries` has every marked field of each job and degree, for showing them in another layout.
    """

    text: str
    key: dict
    entries: list[dict[str, str]] = field(default_factory=list)


def choose(names: Iterable[str], group: str) -> list[str]:
    """The resumes in "practice", "final-1", "final-2" and so on. Always the same ones."""
    order = sorted(names)
    random.Random(SEED).shuffle(order)
    number = 0 if group == "practice" else int(group.removeprefix("final-"))
    return order[number * GROUP_SIZE : (number + 1) * GROUP_SIZE]


def document(name: str, text: str) -> tuple[str, bytes]:
    kind = random.Random(f"{SEED} {name}").choices(list(KINDS), list(KINDS.values()))[0]
    return kind, LAYOUTS[kind](text)


def read_page(
    name: str,
    html: str,
    companies: Sequence[str] = COMPANIES,
    places: Sequence[tuple[str, str]] = PLACES,
) -> PublicResume:
    page = _Page(random.Random(f"{SEED} {name}"), companies, places)
    page.feed(html)
    page.close()
    jobs, education = [], []
    entries = [
        {code: _tidy("".join(parts)) for code, parts in entry.items()} for entry in page.entries
    ]
    for values in entries:
        if values.keys() & {"JTIT", "COMP"}:
            start, end = _dates(values.get("JSTD", ""), values.get("EDDT", ""))
            title = _answer(values.get("JTIT"))
            if title or start or end:
                jobs.append([title, _answer(values.get("COMP")), start, end])
        elif values.keys() & {"DGRE", "SCHO"}:
            degree, school = _degree(values.get("DGRE")), _answer(values.get("SCHO"))
            if degree or school:
                education.append([degree, school])
    return PublicResume(page.text(), {"jobs": jobs, "education": education}, entries)


@dataclass
class _Open:
    tag: str
    code: str | None
    breaks: bool
    entry: bool


@dataclass
class _Page(HTMLParser):
    """Collects the visible lines, and the marked fields of every job and degree."""

    chance: random.Random
    companies: Sequence[str]
    places: Sequence[tuple[str, str]]
    entries: list[dict[str, list[str]]] = field(default_factory=list)

    def __post_init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines = [""]
        self.open: list[_Open] = []
        self.place = self.places[0]

    def text(self) -> str:
        lines = [_tidy(line) for line in self.lines]
        # Empty table cells and list items leave a lone mark behind.
        text = "\n".join("" if line == "-" else line for line in lines)
        return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        values = dict(attributes)
        names = set((values.get("class") or "").split())
        name = values.get("id") or ""
        match = _FIELD.fullmatch(name)
        inside_dates = any(item.tag == "dates" for item in self.open)
        breaks = (tag in _NEW_LINE and not inside_dates and "jobdates" not in names) or bool(
            names & {"paddedline", "jobline"}
        )
        if re.search(r"display:\s*inline", values.get("style") or ""):
            breaks = False
        entry = name.startswith("PARAGRAPH_")
        if breaks:
            self._new_line()
        if entry or name.startswith("SECTION_"):
            self.lines += ["", ""]
        if entry:
            self.entries.append({})
        if tag == "li" or (tag == "td" and "field" in names):
            self.lines[-1] = "- "
        if tag in _NEVER_CLOSED:
            return
        kind = "dates" if names & (_ON_ONE_LINE - {"jobdates"}) else tag
        self.open.append(_Open(kind, match[1] if match else None, breaks, entry))

    def handle_endtag(self, tag: str) -> None:
        wanted = [
            index
            for index, item in enumerate(self.open)
            if item.tag == tag or (item.tag == "dates" and tag == "div")
        ]
        if not wanted:
            return
        closed = self.open[wanted[-1] :]
        del self.open[wanted[-1] :]
        if any(item.breaks for item in closed):
            self._new_line()

    def handle_data(self, data: str) -> None:
        data = re.sub(r"\s+", " ", data)
        code = next((item.code for item in reversed(self.open) if item.code), None)
        if code:
            data = self._filled(code, data)
        self.lines[-1] += data
        if code and self.entries:
            self.entries[-1].setdefault(code, []).append(data)

    def _filled(self, code: str, data: str) -> str:
        said = data.strip()
        if code in {"COMP", "SCHO"} and said in {"Company Name", "CompanyName"}:
            return data.replace(said, self.chance.choice(self.companies))
        if code in {"JCIT", "SCIT"} and said == "City":
            self.place = self.chance.choice(self.places)
            return data.replace(said, self.place[0])
        if code in {"JSTA", "SSTA"} and said == "State":
            return data.replace(said, self.place[1])
        return data

    def _new_line(self) -> None:
        if self.lines[-1].strip() not in {"", "-"}:
            self.lines.append("")


def _tidy(text: str) -> str:
    text = " ".join(text.replace("\u200b", "").split())
    # The pages were saved with a space before every comma that separates two fields.
    return re.sub(r" ,(?= |$)", ",", text)


def _answer(text: str | None) -> str | None:
    """What a field says, or None when it holds nothing that a reader would see as an answer."""
    text = (text or "").strip(" ,:;-")
    return text if any(c.isalnum() for c in text) and text != "Select One" else None


def _degree(text: str | None) -> str | None:
    """Only the degree. Some people also wrote the subject in this field."""
    text = _answer(text)
    return _answer(re.split(r"(?i)\s+in\s+|\s+[-–—]\s+|[,:;(]", text)[0]) if text else None


def _dates(start: str, end: str) -> tuple[str | None, str | None]:
    first, last = _day(start), _day(end)
    if first == "present" or UNKNOWN in (first, last):
        return UNKNOWN, UNKNOWN
    if first and last and last != "present" and last[: len(first)] < first[: len(last)]:
        return UNKNOWN, UNKNOWN  # a typing mistake by the writer
    return first, last


def _day(text: str) -> str | None:
    """A date like in the answer key, or UNKNOWN when it is not clear what was meant."""
    text = text.lower().strip(" ,.-")
    if not text:
        return None
    if text in {"current", "present"}:
        return "present"
    if match := re.fullmatch(r"(?:(\d\d?)[ /])?((?:19|20)\d\d)", text):
        month, year = match.groups()
        if month is None:
            return year
        return f"{year}-{int(month):02}" if 1 <= int(month) <= 12 else UNKNOWN
    match = re.fullmatch(r"([a-z]{3,9})[., ]+((?:19|20)\d\d)", text)
    if match and match[1][:3] in _MONTHS:
        return f"{match[2]}-{_MONTHS.index(match[1][:3]) + 1:02}"
    return UNKNOWN
