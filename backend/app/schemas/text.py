from typing import Annotated

from pydantic import AfterValidator, StringConstraints


def _single_line(value: str) -> str:
    if not value.isprintable():
        raise ValueError("must not contain control characters")
    return value


def _multi_line(value: str) -> str:
    if not all(character.isprintable() or character in "\n\t" for character in value):
        raise ValueError("must not contain control characters")
    return value


def line(max_length: int):
    """One line of text that is not blank."""
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length),
        AfterValidator(_single_line),
    ]


def paragraph(max_length: int):
    """Text that may have several lines."""
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length),
        AfterValidator(_multi_line),
    ]
