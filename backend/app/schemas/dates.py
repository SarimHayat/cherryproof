"""Dates as people write them on resumes: "2021-03", or only "2021"."""

from datetime import date
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

from app.models import DatePrecision


def _check(value: str) -> str:
    year, _, month = value.partition("-")
    if not 1950 <= int(year) <= 2100 or (month and not 1 <= int(month) <= 12):
        raise ValueError("must be a year or a year and month, such as 2021 or 2021-03")
    return value


PartialDate = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^\d{4}(-\d{2})?$"),
    AfterValidator(_check),
]


def to_date(value: str | None) -> date | None:
    if value is None:
        return None
    year, _, month = value.partition("-")
    return date(int(year), int(month or 1), 1)


def precision_of(*values: str | None) -> DatePrecision | None:
    given = [value for value in values if value]
    if not given:
        return None
    return DatePrecision.MONTH if all("-" in value for value in given) else DatePrecision.YEAR


def to_partial(value: date | None, precision: DatePrecision | None) -> str | None:
    if value is None:
        return None
    # A row can mix "2019" with "Mar 2021". Any month but January must have been given.
    if precision == DatePrecision.YEAR and value.month == 1:
        return f"{value.year}"
    return f"{value.year}-{value.month:02d}"
