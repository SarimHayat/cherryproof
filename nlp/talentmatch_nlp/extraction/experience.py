"""Finds jobs. Every job is anchored on a line containing a date range."""

import re

from talentmatch_nlp.extraction.dates import RANGE, parse_range
from talentmatch_nlp.extraction.lines import (
    REGION_END,
    TITLE_WORD,
    is_bullet,
    looks_like_place,
    split_parts,
)
from talentmatch_nlp.extraction.records import Confidence, Job

_COMPANY_SUFFIX = re.compile(
    r"(?i)\b(?:inc|ltd|llc|llp|plc|corp|gmbh|co|pty|pte|s\.a|s\.l|s\.r\.l|b\.v|n\.v|a\.g)\.?$"
)
_ORGANISATION = re.compile(
    r"(?i)\b(?:hospital|clinic|infirmary|(?:nursing|care) home|university|college|school|council"
    r"|bank|company|group|agency|department|ministry|institute|foundation)\b"
)
_ONE_CITY = re.compile(r"[^\W\d_][^\W\d_'’-]*(?: [^\W\d_][^\W\d_'’-]*)?")
_ASIDE = re.compile(r"\s*\([^()]*\)?$")


def find_jobs(lines: list[str]) -> list[Job]:
    anchors = [index for index, line in enumerate(lines) if _is_anchor(line)]
    headers = []
    previous_end = 0
    for position, anchor in enumerate(anchors):
        following = anchors[position + 1] if position + 1 < len(anchors) else len(lines)
        first, last = _header(lines, anchor, previous_end, following)
        headers.append((first, last))
        previous_end = last + 1
    jobs = []
    for position, (first, last) in enumerate(headers):
        end = headers[position + 1][0] if position + 1 < len(headers) else len(lines)
        jobs.append(_job(lines[first : last + 1], lines[last + 1 : end]))
    return jobs


def _is_anchor(line: str) -> bool:
    match = RANGE.search(line)
    if not match or is_bullet(line):
        return False
    rest = line[: match.start()] + line[match.end() :]
    # A date range inside a sentence describes the work. It does not start a new job.
    return len(rest) <= 120 and not rest.rstrip().endswith(".")


def _is_header_text(line: str) -> bool:
    return (
        bool(line)
        and not is_bullet(line)
        and len(line) <= 80
        and (not line.endswith((".", ";", ",")) or _COMPANY_SUFFIX.search(line))
        and not line[0].islower()
        and not RANGE.search(line)
    )


def _header(lines: list[str], anchor: int, earliest: int, following: int) -> tuple[int, int]:
    """Find the lines that name the job and employer around a date line."""
    first = last = anchor
    title, company = _title_and_company(_header_parts([lines[anchor]]))[:2]
    if title and company:
        return first, last
    above = anchor - 1 >= earliest and _is_header_text(lines[anchor - 1])
    below = anchor + 1 < following and _is_header_text(lines[anchor + 1])
    if above and below and title:
        # "Title, dates / Employer / bullets" unless something follows that reads as prose.
        after = lines[anchor + 2] if anchor + 2 < len(lines) else ""
        starts_block = anchor - 2 < earliest or not lines[anchor - 2]
        above, below = (False, True) if is_bullet(after) and not starts_block else (True, False)
    if above:
        first -= 1
        title, company = _title_and_company(_header_parts(lines[first : last + 1]))[:2]
        if not (title and company) and first - 1 >= earliest and _is_header_text(lines[first - 1]):
            first -= 1
    elif below:
        last += 1
        title = _title_and_company(_header_parts(lines[first : last + 1]))[0]
        # "Dates / Employer / Title" on three lines.
        if not title and last + 1 < following and _is_header_text(lines[last + 1]):
            last += TITLE_WORD.search(lines[last + 1]) is not None
    return first, last


def _header_parts(lines: list[str]) -> list[str]:
    parts: list[str] = []
    for line in lines:
        for part in split_parts(RANGE.sub("\t", line)):
            if looks_like_place(part):
                continue
            part = re.sub(r"(?i), (?:remote|hybrid)$", "", REGION_END.sub("", part))
            pieces: list[str] = []
            for piece in (piece.strip() for piece in part.split(",")):
                if pieces and _COMPANY_SUFFIX.fullmatch(piece):
                    pieces[-1] += f", {piece}"
                elif piece:
                    pieces.append(piece)
            # Only a comma between a title and an employer separates two things.
            if len(pieces) > 1 and TITLE_WORD.search(part):
                parts += pieces
            else:
                parts.append(", ".join(pieces))
    return parts


def _title_and_company(parts: list[str]) -> tuple[str | None, str | None, bool]:
    """Return the title, the employer, and whether a known job word identified the title."""
    title = next((part for part in parts if TITLE_WORD.search(part)), None)
    others = [part for part in parts if part != title]
    if title:
        return title, others[0] if others else None, True
    if len(parts) >= 2:
        return parts[0], parts[1], False
    return None, parts[0] if parts else None, False


def _employer(header: list[str], title: str | None, company: str | None) -> str | None:
    """The employer's name without the city or a description behind it."""
    if company and not _ORGANISATION.search(company):
        # "Staff Nurse, Surgical Ward" above "Riverside Hospital": the ward is not the employer.
        others = [line for line in header if title is None or title not in line]
        named = (part for part in _header_parts(others) if _ORGANISATION.search(part))
        company = next(named, company)
    if not company:
        return None
    company = _ASIDE.sub("", company) or company
    name, comma, place = company.rpartition(", ")
    is_city = _ONE_CITY.fullmatch(place) and place[0].isupper()
    if comma and is_city and not _COMPANY_SUFFIX.search(place) and not _ORGANISATION.search(place):
        return name
    return company


def _job(header: list[str], body: list[str]) -> Job:
    text = "\n".join(header)
    match = RANGE.search(text)
    dates = parse_range(match) if match else None
    title, company, recognised = _title_and_company(_header_parts(header))
    company = _employer(header, title, company)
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
