"""The shortlist as a PDF file, to read and to print."""

from functools import cache
from html import escape
from io import BytesIO
from pathlib import Path

import pymupdf

from app.services.sharing import SharedPerson, SharedShortlist, day, long_day

FONTS = Path(__file__).parents[1] / "assets" / "fonts"
BOLD_FONT = "PlusJakartaSans-SemiBold.ttf"
A4 = pymupdf.paper_rect("a4")
LEFT, RIGHT, TOP, BOTTOM = 48, A4.width - 48, 48, A4.height - 58
WHO = (LEFT, LEFT + 172)
SKILLS = (LEFT + 186, RIGHT - 84)
FIT = (RIGHT - 70, RIGHT)
GAP = 12
PILL = 17
LINE, BAR, ACTION = "#e6e9e1", "#dde2d4", "#557a2b"
QUIET_PILL, GOOD_PILL = ("#f1f3ec", "#4d5347"), ("#e0edcf", "#365413")
STYLE = f"""
@font-face {{font-family: jakarta; src: url(PlusJakartaSans-Regular.ttf)}}
@font-face {{font-family: jakarta; src: url({BOLD_FONT}); font-weight: bold}}
body, p, h1, h2 {{font-family: jakarta; margin: 0; padding: 0; overflow-wrap: break-word}}
body {{font-size: 9.5pt; line-height: 1.45; color: #161a12}}
h1 {{font-size: 21pt; line-height: 1.2}}
h2 {{font-size: 12pt; line-height: 1.35}}
p.gap {{margin-top: 4pt}}
.muted {{color: #5f6558}}
.small {{font-size: 8.5pt}}
.label {{font-size: 8.5pt; line-height: 1.2}}
.right {{text-align: right}}
.good {{color: #365413; font-weight: bold}}
.fit {{font-size: 15pt; line-height: 1.2; font-weight: bold}}
"""
# Cherryproof's own mark: a cherry, and the tick that is its stalk.
MARK = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="16 4 212 252" width="212" height="252">
<path fill="{ACTION}" d="M118.44 157.67 65.6 104.83A80 80 0 1 0 148 98.56Z"/>
<path fill="#f3b43f" d="M115.7 140.79 62.86 87.95 81.95 68.86 108.3 95.21C118.73 76.37 155.16 33.35
199.53 14.17L208.47 33.83C164.84 54.65 141.27 87.63 115.7 140.79Z"/></svg>"""


@cache
def _archive() -> pymupdf.Archive:
    return pymupdf.Archive(str(FONTS))


def _story(html: str) -> pymupdf.Story:
    return pymupdf.Story(html, user_css=STYLE, archive=_archive())


def _p(text: str, look: str = "") -> str:
    """One paragraph. Everything that people wrote goes through here, so it is never markup."""
    return f'<p class="{look}">{escape(text)}</p>'


class _Paper:
    """Puts text on pages. Bars and lines come last, because they lie under the text."""

    def __init__(self) -> None:
        self._file = BytesIO()
        self._writer = pymupdf.DocumentWriter(self._file)
        self._device = None
        self._pages = 0
        self._shapes: list[tuple[int, pymupdf.Rect, str, float | None]] = []

    def new_page(self) -> None:
        if self._device:
            self._writer.end_page()
        self._device = self._writer.begin_page(A4)
        self._pages += 1

    def write(self, html: str, columns: tuple[float, float], y: float) -> float:
        """Write below `y` and return where the text ends. It must be short enough for the page."""
        story = _story(html)
        _, filled = story.place(pymupdf.Rect(columns[0], y, columns[1], A4.height))
        story.draw(self._device)
        return pymupdf.Rect(filled).y1

    def write_long(self, html: str, columns: tuple[float, float], y: float) -> float:
        """The same, but what does not fit continues on the next page."""
        story = _story(html)
        while True:
            more, filled = story.place(pymupdf.Rect(columns[0], y, columns[1], BOTTOM))
            story.draw(self._device)
            if not more:
                return pymupdf.Rect(filled).y1
            self.new_page()
            y = TOP

    def shape(self, colour: str, *corners: float, radius: float | None = None) -> None:
        self._shapes.append((self._pages - 1, pymupdf.Rect(*corners), colour, radius))

    def finish(self) -> pymupdf.Document:
        self._writer.end_page()
        self._writer.close()
        document = pymupdf.open("pdf", self._file.getvalue())
        for number, page in enumerate(document):
            under = page.new_shape()
            for on_page, rect, colour, radius in self._shapes:
                if on_page == number:
                    under.draw_rect(rect, radius=radius)
                    under.finish(width=0, color=None, fill=_colour(colour))
            under.commit(overlay=False)
        return document


def _colour(code: str) -> tuple[float, ...]:
    return tuple(int(code[i : i + 2], 16) / 255 for i in (1, 3, 5))


def _height(html: str, columns: tuple[float, float]) -> float:
    _, filled = _story(html).place(pymupdf.Rect(0, 0, columns[1] - columns[0], 100_000))
    return pymupdf.Rect(filled).y1


def write_pdf(shortlist: SharedShortlist) -> bytes:
    paper = _Paper()
    paper.new_page()
    paper.write('<p style="font-size: 11pt"><b>Cherryproof</b></p>', (LEFT + 20, LEFT + 200), 47)
    paper.write(_p(long_day(shortlist.made_on), "muted right"), (LEFT + 200, RIGHT), 49)
    y = paper.write(f"<h1>{escape(shortlist.title)}</h1>", (LEFT, RIGHT), TOP + 34)
    count = len(shortlist.people)
    who = "1 person" if count == 1 else f"{count} people, best fit first"
    y = paper.write(_p(f"{who}. Skills are read from each resume.", "muted"), (LEFT, RIGHT), y + 3)
    y += 16
    for person in shortlist.people:
        y = _person(paper, person, y)

    with paper.finish() as document, pymupdf.open("svg", MARK.encode()) as mark:
        with pymupdf.open("pdf", mark.convert_to_pdf()) as picture:
            document[0].show_pdf_page(pymupdf.Rect(LEFT, TOP - 2, LEFT + 15, TOP + 16), picture)
        for number, page in enumerate(document, start=1):
            top, bottom = A4.height - 42, A4.height - 22
            for html, columns in (
                (
                    _p(
                        "Fit compares the resume with the job description. "
                        "It is a starting point, not a decision.",
                        "small muted",
                    ),
                    (LEFT, RIGHT - 70),
                ),
                (_p(f"{number} of {len(document)}", "small muted right"), (RIGHT - 70, RIGHT)),
            ):
                where = pymupdf.Rect(columns[0], top, columns[1], bottom)
                page.insert_htmlbox(where, html, css=STYLE, archive=_archive())
        document.set_metadata({"title": shortlist.title, "creator": "Cherryproof"})
        document.subset_fonts()
        return document.tobytes(garbage=4, deflate=True)


def _person(paper: _Paper, person: SharedPerson, y: float) -> float:
    """Write about one person from `y` on, and return where the next one starts."""
    who = f"<h2>{escape(person.name)}</h2>" + _p(person.job_title or "No job title found", "muted")
    contact = [detail for detail in (person.email, person.phone) if detail]
    who += "".join(_p(text, "small" if i else "gap small") for i, text in enumerate(contact))
    about = _about(person)
    left_height = _height(who, WHO) + 7 + PILL
    height = GAP + max(left_height, _height(about, SKILLS), 48)
    # Someone with very many notes does not fit on any page. They start here and go on.
    is_long = height > BOTTOM - TOP
    if y + (GAP + max(left_height, 120) if is_long else height) > BOTTOM:
        paper.new_page()
        y = TOP

    paper.shape(LINE, LEFT, y, RIGHT, y + 0.7)
    top = y + GAP
    _fit(paper, person, top)
    under_name = paper.write(who, WHO, top) + 7
    _stage(paper, person, under_name)
    if is_long:
        return paper.write_long(about, SKILLS, top + 2) + GAP
    paper.write(about, SKILLS, top + 2)
    return y + height + GAP


def _about(person: SharedPerson) -> str:
    found, missing = person.skills_found, person.skills_missing
    total = len(found) + len(missing)
    if person.percent is None:
        html = _p("Not compared with this job yet", "muted")
    elif not total:
        html = _p("The job has no required skills", "muted")
    else:
        share = f"all {total}" if not missing and total > 1 else f"{len(found)} of {total}"
        html = _p(f"Has {share} required skills", "good") + _p(", ".join(found))
        if missing:
            html += _p(
                f"Not in the resume: {', '.join(missing)}", "gap muted" if found else "muted"
            )
    if person.notes:
        html += '<p class="gap"><b>Notes</b></p>'
    for note in person.notes:
        text = "<br/>".join(escape(line) for line in note.text.splitlines())
        date = f'<span class="muted">{day(note.written_on)}</span>'
        html += f'<p class="small">{date}&#160; {text}</p>'
    return html


def _stage(paper: _Paper, person: SharedPerson, y: float) -> None:
    reached = person.stage in ("Interview", "Offer", "Hired")
    background, ink = GOOD_PILL if reached else QUIET_PILL
    width = _bold_font().text_length(person.stage, 8.5) + 16
    paper.shape(background, LEFT, y, LEFT + width, y + PILL, radius=0.5)
    label = f'<p class="label" style="color: {ink}"><b>{person.stage}</b></p>'
    paper.write(label, (LEFT + 8, LEFT + width + 20), y + 3.4)
    if person.interview:
        weekday = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[person.interview.weekday()]
        when = f"{weekday} {day(person.interview)}, {person.interview:%H:%M}"
        paper.write(_p(when, "label"), (LEFT + width + 7, SKILLS[0]), y + 3.4)


@cache
def _bold_font() -> pymupdf.Font:
    return pymupdf.Font(fontfile=str(FONTS / BOLD_FONT))


def _fit(paper: _Paper, person: SharedPerson, y: float) -> None:
    if person.percent is None:
        paper.write(_p("No score yet", "muted small right"), FIT, y + 2)
        return
    paper.write(_p(f"{person.percent}%", "fit right"), FIT, y - 1)
    paper.shape(BAR, FIT[0], y + 21, FIT[1], y + 26, radius=0.5)
    if person.percent:
        # Never narrower than it is high, so that the round ends stay round.
        width = max(5, (FIT[1] - FIT[0]) * person.percent / 100)
        paper.shape(ACTION, FIT[0], y + 21, FIT[0] + width, y + 26, radius=0.5)
    paper.write(_p("fit", "muted small right"), FIT, y + 27)
