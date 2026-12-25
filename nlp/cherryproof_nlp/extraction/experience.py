"""Finds jobs. Every job is anchored on a line containing a date range."""

import re
from dataclasses import dataclass, replace
from functools import cached_property

from cherryproof_nlp.extraction.dates import RANGE, SINGLE, DateRange, parse_point, parse_range
from cherryproof_nlp.extraction.lines import (
    TITLE_WORD,
    is_bullet,
    looks_like_place,
    split_parts,
    split_place,
)
from cherryproof_nlp.extraction.records import Confidence, Job
from cherryproof_nlp.extraction.tagging import SURE, Piece, Span, Tagger, value

_COMPANY_SUFFIX = re.compile(
    r"(?i)\b(?:inc|ltd|llc|llp|plc|corp|gmbh|co|pty|pte|s\.a|s\.l|s\.r\.l|b\.v|n\.v|a\.g)\.?$"
)
# More words that name a job. Some are also surnames, so they only count in the work history.
_ROLE_WORD = re.compile(
    TITLE_WORD.pattern
    + r"|\b(?:actor|adjunct|adjuster|advocate|aide|ambassador|appraiser|archivist|artist"
    r"|assembler|assessor|attendant|baker|banker|barber|bartender|biller|butcher|butler|captain"
    r"|carpenter|chair|chairman|chairperson|chairwoman|coach|coder|collector|commander|composer"
    r"|comptroller|concierge|contractor|controller|cook|correspondent|cosmetologist|crew|curator"
    r"|custodian|dancer|dean|deputy|dermatologist|detective|dietitian|dispatcher|educator"
    r"|engineering|estimator|examiner|expert|fabricator|facilitator|farmer|firefighter|foreman"
    r"|gardener|groomer|guard|guide|handler|helper|hostess|housekeeper|hygienist|installer"
    r"|internship|interpreter|interviewer|janitor|keeper|labou?rer|liaison|lieutenant|lifeguard"
    r"|loader|machinist|maid|marshal|mason|mentor|merchandiser|messenger|model|moderator|musician"
    r"|nanny|negotiator|nutritionist|observer|organi[sz]er|packer|painter|patrolman|phlebotomist"
    r"|picker|pilot|practitioner|preceptor|presenter|principal|processor|producer|promoter"
    r"|proofreader|publicist|realtor|rep|reporter|reviewer|roofer|salesman|salesperson|saleswoman"
    r"|scheduler|scholar|seamstress|sergeant|server|sheriff|shopper|soldier|sommelier|stagehand"
    r"|steward|stewardess|stocker|student|stylist|superintendent|tailor|technologist|telemarketer"
    r"|teller|trader|treasurer|trustee|underwriter|usher|valet|veterinarian|warden|webmaster)s?\b",
    re.IGNORECASE,
)
_ORGANISATION = re.compile(
    r"(?i)\b(?:hospital|clinic|infirmary|(?:nursing|care) home|university|college|school|council"
    r"|bank|company|group|agency|department|ministry|institute|foundation)\b"
)
_ONE_CITY = re.compile(r"[^\W\d_][^\W\d_'’-]*(?: [^\W\d_][^\W\d_'’-]*)?")
_ASIDE = re.compile(r"\s*\([^()]*\)?$")


# A tagger also sees a few lines around the ones that the rules chose, in case those are wrong.
_AROUND = 2


def find_jobs(lines: list[str], tagger: Tagger | None = None) -> list[Job]:
    headers = _headers(lines)
    jobs = []
    for position, (first, last) in enumerate(headers):
        end = headers[position + 1][0] if position + 1 < len(headers) else len(lines)
        jobs.append(_job(lines[first : last + 1], lines[last + 1 : end]))
    if tagger and jobs:
        pieces = job_pieces(lines)
        tagged = tagger.tag([piece.text for piece in pieces])
        jobs = [_with_tags(*parts) for parts in zip(jobs, pieces, tagged, strict=True)]
    return jobs


def job_pieces(lines: list[str]) -> list[Piece]:
    """The lines around the dates of every job, without those that belong to another job."""
    headers = _headers(lines)
    pieces = []
    for position, (first, last) in enumerate(headers):
        earliest = headers[position - 1][1] + 1 if position else 0
        latest = headers[position + 1][0] if position + 1 < len(headers) else len(lines)
        before = [line[:200] for line in lines[max(earliest, first - _AROUND) : first]]
        after = [line[:200] for line in lines[last + 1 : min(latest, last + 1 + _AROUND)]]
        header = "\n".join(lines[first : last + 1])
        start = sum(len(line) + 1 for line in before)
        text = "\n".join([*before, header, *after])
        pieces.append(Piece(text, start, start + len(header)))
    return pieces


def _with_tags(job: Job, piece: Piece, spans: list[Span]) -> Job:
    """Use the title and employer that a tagger marked. Without a mark, the rules decide."""
    best: dict[str, Span] = {}
    for field in ("title", "company"):
        choices = [span for span in spans if span.field == field]
        if choices:
            best[field] = max(choices, key=lambda span: (_inside(piece, span), span.certainty))
    if not best:
        return job
    found = {field: value(piece.text, span)[:255] or None for field, span in best.items()}
    if "title" in best and "company" not in best:
        found |= _untangled(job, found["title"], best["title"].certainty)
    # The evidence has to show what was marked, also when that is just outside the header.
    start = min(piece.start, *(span.start for span in best.values()))
    end = max(piece.end, *(span.end for span in best.values()))
    rest_of_line = piece.text.find("\n", end)
    shown = piece.text[
        piece.text.rfind("\n", 0, start) + 1 : rest_of_line if rest_of_line >= 0 else None
    ]
    job = replace(job, **found, evidence=shown.strip().replace("\t", "  ")[:500])
    confidence: Confidence = "low"
    if job.dates and "title" in best and all(span.certainty >= SURE for span in best.values()):
        confidence = "high" if job.company and job.dates.precision == "month" else "medium"
    return replace(job, confidence=confidence)


def _untangled(job: Job, title: str | None, certainty: float) -> dict[str, str | None]:
    """Decide when a tagger marked a whole line as the title and the rules cut that line in two.

    "Data Analyst, Contoso Support" and "Director, Media Strategy" look the same. The same words
    are never both the title and the employer, so one of the two readings has to go.
    """
    if not (title and job.title and job.company):
        return {}
    between = title.replace(job.title, "", 1).replace(job.company, "", 1)
    if title == job.title or not re.fullmatch(r"[\s,@|–—-]*", between):
        return {}
    if certainty < SURE or "@" in between:
        return {"title": job.title}
    return {"company": None}


def _inside(piece: Piece, span: Span) -> bool:
    return span.start >= piece.start and span.end <= piece.end


def _headers(lines: list[str]) -> list[tuple[int, int]]:
    """The first and last line of every job's header."""
    anchors = [
        index
        for index, line in enumerate(lines)
        if _is_anchor(line) or _is_anchor_with_one_date(lines, index)
    ]
    headers = []
    previous_end = 0
    for position, anchor in enumerate(anchors):
        following = anchors[position + 1] if position + 1 < len(anchors) else len(lines)
        first, last = _header(lines, anchor, previous_end, following)
        headers.append((first, last))
        previous_end = last + 1
    return headers


def _is_anchor(line: str) -> bool:
    match = RANGE.search(line)
    if not match or is_bullet(line):
        return False
    rest = line[: match.start()] + line[match.end() :]
    # "... policy and training (2001 - 2003, 2005 - 2006). Led ..."
    if len(rest) > 40 and (line[0].islower() or RANGE.search(line, match.end())):
        return False
    # A date range inside a sentence describes the work. It does not start a new job.
    return len(rest) <= 120 and not rest.rstrip().endswith(".")


def _is_anchor_with_one_date(lines: list[str], index: int) -> bool:
    """True for a job that only says when it started, at the top of its own block."""
    line = lines[index]
    match = SINGLE.search(line)
    if not match or (index > 0 and lines[index - 1]) or is_bullet(line) or RANGE.search(line):
        return False
    rest = (line[: match.start()] + line[match.end() :]).strip(" ,()|-–—\t")
    beside = [rest] if rest else lines[index + 1 : index + 3]
    is_short = len(rest) <= 80 and not rest.endswith(".")
    return is_short and any(_ROLE_WORD.search(x) and _is_header_text(x) for x in beside)


def _is_header_text(line: str) -> bool:
    is_title = _ROLE_WORD.search(line) is not None
    return (
        bool(line)
        and not is_bullet(line)
        and len(line) <= (120 if is_title else 80)
        and (
            not line.endswith((".", ";", ","))
            or _COMPANY_SUFFIX.search(line) is not None
            or (is_title and len(line) <= 30 and line.endswith("."))
        )
        and not line[0].islower()
        and not RANGE.search(line)
    )


@dataclass(frozen=True)
class _Row:
    """One line of a job's header, without its dates and place."""

    line: str

    @cached_property
    def _parts_and_place(self) -> tuple[list[str], bool]:
        parts, placed = [], False
        for part in split_parts(SINGLE.sub("\t", RANGE.sub("\t", self.line))):
            part, found = split_place(part)
            placed |= found or looks_like_place(part)
            if looks_like_place(part):  # "Remote"
                continue
            part = re.sub(r"(?i), (?:remote|hybrid)$", "", part)
            if part:
                parts.append(part)
        return parts, placed

    @property
    def parts(self) -> list[str]:
        return self._parts_and_place[0]

    @property
    def placed(self) -> bool:
        return self._parts_and_place[1]

    @cached_property
    def whole(self) -> str:
        """Everything the line says, unless a wide gap or a mark like "|" divides it."""
        if len(self.parts) == 1:
            return self.parts[0]
        first, last = self.line.find(self.parts[0]), self.line.rfind(self.parts[-1])
        text = self.line[first : last + len(self.parts[-1])]
        divided = first < 0 or last < first or re.search(r"[\t|•·@]", text) or RANGE.search(text)
        if not divided:
            return text
        return next((part for part in self.parts if _ROLE_WORD.search(part)), self.parts[0])

    @cached_property
    def employer_signs(self) -> int:
        """How much this line looks like an employer and not like a job title."""
        return (
            2 * self.placed
            + 2 * bool(_ORGANISATION.search(self.whole))
            + 4 * bool(_COMPANY_SUFFIX.search(self.whole))
            - 3 * bool(_ROLE_WORD.search(self.whole))
        )

    @cached_property
    def says_both(self) -> bool:
        """True for "Data Analyst | Acme", but not for "Director, Media Strategy"."""
        title, company, _ = _title_and_company(_pieces([self]))
        if not (title and company):
            return False
        joined = f"{title}, {company}" in self.line or re.search(
            rf"{re.escape(title)} [-–—] {re.escape(company)}", self.line
        )
        return not joined or bool(_ORGANISATION.search(company) or _COMPANY_SUFFIX.search(company))


def _rows(lines: list[str]) -> list[_Row]:
    return [row for row in map(_Row, lines) if row.parts]


def _is_complete(lines: list[str]) -> bool:
    rows = _rows(lines)
    return len(rows) > 1 or (len(rows) == 1 and rows[0].says_both)


def _header(lines: list[str], anchor: int, earliest: int, following: int) -> tuple[int, int]:
    """Find the lines that name the job and employer around a date line."""
    first = last = anchor
    while first > earliest and anchor - first < 3 and _is_header_text(lines[first - 1]):
        first -= 1
    if first > 0 and lines[first - 1]:
        first, last = _header_in_running_text(lines, anchor, earliest, following)
    elif (
        first == anchor
        and not _rows([lines[anchor]])
        and not any(lines[anchor + 1 : anchor + 2])
        and anchor + 2 < following
        and _is_header_text(lines[anchor + 2])
    ):
        last += 2  # scans often gain an empty line between the dates and the rest
    while (
        last + 1 < following
        and _is_header_text(lines[last + 1])
        and not _is_complete(lines[first : last + 1])
    ):
        last += 1
    if last + 1 < following and lines[last + 1] and not _rows([lines[last + 1]]):
        last += 1  # only a place
    return first, last


def _header_in_running_text(
    lines: list[str], anchor: int, earliest: int, following: int
) -> tuple[int, int]:
    """Without an empty line above, the lines there may still describe the job before this one."""
    if _Row(lines[anchor]).parts and _Row(lines[anchor]).says_both:
        return anchor, anchor
    first = anchor
    title = any(_ROLE_WORD.search(part) for part in _Row(lines[anchor]).parts)
    above = anchor - 1 >= earliest and _is_header_text(lines[anchor - 1])
    below = anchor + 1 < following and _is_header_text(lines[anchor + 1])
    if above and below and title:
        # "Title, dates / Employer / bullets" unless something follows that reads as prose.
        after = lines[anchor + 2] if anchor + 2 < len(lines) else ""
        starts_block = anchor - 2 < earliest or not lines[anchor - 2]
        above = not is_bullet(after) or starts_block
    if above:
        first -= 1
        if (
            not _is_complete(lines[first : anchor + 1])
            and first - 1 >= earliest
            and _is_header_text(lines[first - 1])
        ):
            first -= 1
    return first, anchor


def _pieces(rows: list[_Row]) -> list[str]:
    parts: list[str] = []
    for part in (part for row in rows for part in row.parts):
        pieces: list[str] = []
        for piece in (piece.strip() for piece in part.split(",")):
            if pieces and _COMPANY_SUFFIX.fullmatch(piece):
                pieces[-1] += f", {piece}"
            elif piece:
                pieces.append(piece)
        # Only a comma between a title and an employer separates two things.
        if len(pieces) > 1 and _ROLE_WORD.search(part):
            parts += pieces
        else:
            parts.append(", ".join(pieces))
    return parts


def _title_and_company(parts: list[str]) -> tuple[str | None, str | None, bool]:
    """Return the title, the employer, and whether a known job word identified the title."""
    title = next((part for part in parts if _ROLE_WORD.search(part)), None)
    others = [part for part in parts if part != title]
    if title:
        return title, others[0] if others else None, True
    if len(parts) >= 2:
        return parts[0], parts[1], False
    return None, parts[0] if parts else None, False


def _roles(header: list[str]) -> tuple[str | None, str | None, bool]:
    rows = _rows(header)
    if len(rows) > 1:
        title = min(rows, key=lambda row: row.employer_signs)
        employer = max((row for row in rows if row is not title), key=lambda r: r.employer_signs)
        # "Staff Nurse, Riverside Hospital" above "Bath": the second line adds nothing.
        if employer.employer_signs > 0 or not title.says_both:
            recognised = _ROLE_WORD.search(title.whole) is not None
            return title.whole, _employer([], None, employer.parts[0]), recognised
        rows = [title]
    title, company, recognised = _title_and_company(_pieces(rows))
    return title, _employer(rows, title, company), recognised


def _employer(rows: list[_Row], title: str | None, company: str | None) -> str | None:
    """The employer's name without the city or a description behind it."""
    if company and not _ORGANISATION.search(company):
        # "Staff Nurse, Surgical Ward" above "Riverside Hospital": the ward is not the employer.
        named = (part for part in _pieces(rows) if part != title and _ORGANISATION.search(part))
        company = next(named, company)
    if not company:
        return None
    company = _ASIDE.sub("", company) or company
    name, comma, place = company.rpartition(", ")
    is_city = _ONE_CITY.fullmatch(place) and place[0].isupper()
    if comma and is_city and not _COMPANY_SUFFIX.search(place) and not _ORGANISATION.search(place):
        return name
    return company


def _dates(text: str) -> DateRange | None:
    if match := RANGE.search(text):
        return parse_range(match)
    if match := SINGLE.search(text):
        start, precision = parse_point(match[0])
        return DateRange(start, None, False, precision)
    return None


def _job(header: list[str], body: list[str]) -> Job:
    text = "\n".join(header)
    dates = _dates(text)
    title, company, recognised = _roles(header)
    confidence: Confidence = "low"
    if recognised and dates:
        confidence = "high" if company and dates.precision == "month" else "medium"
    description = "\n".join(line for line in body if line).strip()
    return Job(
        title=title and title[:255],
        company=company and company[:255],
        dates=dates,
        description=description[:5000] or None,
        evidence=text.replace("\t", "  ")[:500],
        confidence=confidence,
    )
