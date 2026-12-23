"""Reads date ranges and adds up time worked."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Literal

Precision = Literal["month", "year"]

_NAMES = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?"
)
_YEAR = r"(?:19[5-9]\d|20\d\d)"
_SEASON = r"(?:spring|summer|autumn|fall|winter)"
_POINT = (
    rf"(?:{_SEASON}\s+{_YEAR}|{_MONTH},?\s*(?:{_YEAR}|['’]\d\d)|(?:0?[1-9]|1[0-2])\s?[/.]\s?{_YEAR}"
    rf"|{_YEAR}[-/.](?:0[1-9]|1[0-2])(?!\d)|{_YEAR})"
)
_NOW = r"(?:present|current(?:ly)?|now|ongoing|today|(?:to )?date)"
_DASH = r"\s*(?:-|–|—|\bto\b|\buntil\b|\bthrough\b)\s*"
RANGE = re.compile(
    rf"(?<![\w/])(?:(?P<start>{_POINT}|{_MONTH}){_DASH}(?P<end>{_POINT}|{_NOW})"
    rf"|since\s+(?P<since>{_POINT})|(?P<season>{_SEASON}\s+{_YEAR}))(?![\w/])",
    re.IGNORECASE,
)
SINGLE = re.compile(rf"(?<![\w/]){_POINT}(?![\w/])", re.IGNORECASE)


@dataclass(frozen=True)
class DateRange:
    """Dates are the first of the month. With "year" precision the month is not known."""

    start: date | None
    end: date | None
    is_current: bool
    precision: Precision


def parse_point(text: str) -> tuple[date, Precision]:
    text = text.lower().strip()
    if re.match(_SEASON, text):  # the months are not known
        return date(int(text[-4:]), 1, 1), "year"
    if match := re.match(r"[a-z]+", text):
        month = _NAMES.index(match[0][:3]) + 1
        digits = re.findall(r"\d+", text)[0]
        year = int(digits)
        if len(digits) == 2:
            year += 2000 if year <= date.today().year % 100 + 1 else 1900
        return date(year, month, 1), "month"
    numbers = [int(number) for number in re.findall(r"\d+", text)]
    if len(numbers) == 1:
        return date(numbers[0], 1, 1), "year"
    return date(max(numbers), min(numbers), 1), "month"


def parse_range(match: re.Match[str]) -> DateRange | None:
    """Turn a RANGE match into dates. Returns None if the dates are impossible."""
    if since := match["since"]:
        start, precision = parse_point(since)
        return DateRange(start, None, True, precision)
    if season := match["season"]:  # "Summer 2024" is a whole job, such as an internship
        start, precision = parse_point(season)
        return DateRange(start, start, False, precision)
    is_current = re.fullmatch(_NOW, match["end"], re.IGNORECASE) is not None
    end, end_precision = (None, "month") if is_current else parse_point(match["end"])
    start_text = match["start"]
    if not re.search(r"\d", start_text):  # "Jan - Mar 2020": both months share one year
        if end is None:
            return None
        start_text = f"{start_text} {end.year}"
    start, start_precision = parse_point(start_text)
    if end is not None and end < start:
        return None
    precision = "year" if "year" in (start_precision, end_precision) else "month"
    return DateRange(start, end, is_current, precision)


def _month_number(day: date) -> int:
    return day.year * 12 + day.month


def month_span(dates: DateRange, today: date) -> tuple[int, int] | None:
    """First month worked, and the month after the last one."""
    if dates.start is None or (dates.end is None and not dates.is_current):
        return None
    last = today if dates.is_current else dates.end
    start = _month_number(dates.start)
    # With months known, the final month counts. With years only, 2019 to 2021 means two years.
    end = _month_number(last) + (1 if dates.is_current or dates.precision == "month" else 0)
    return (start, end) if end > start else None


def role_months(dates: DateRange, today: date) -> int | None:
    """Length of one job in months, or None when the dates do not say."""
    span = month_span(dates, today)
    return span[1] - span[0] if span else None


def months_worked(ranges: Iterable[DateRange], today: date) -> int:
    """Total months across jobs, counting overlapping months once."""
    total, reached = 0, 0
    for start, end in sorted(span for dates in ranges if (span := month_span(dates, today))):
        total += max(0, end - max(start, reached))
        reached = max(reached, end)
    return total
