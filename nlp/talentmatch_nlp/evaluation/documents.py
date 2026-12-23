"""Turns the benchmark's plain texts into the kinds of files that people upload."""

import io
from collections.abc import Callable, Iterator

import docx
import pymupdf

LEFT, RIGHT = "=== LEFT", "=== RIGHT"
SIZE = 10
TOP, BOTTOM = 60, 780


def text_of(source: str) -> str:
    """The text that a reader sees, without the markers for the columns."""
    return "\n".join(line for line in source.splitlines() if line not in (LEFT, RIGHT))


def one_column(source: str) -> bytes:
    with pymupdf.open() as document:
        _write(document, source, 60, 535, TOP)
        return document.tobytes()


def two_columns(source: str) -> bytes:
    """A header over the whole width, with two columns below it."""
    header, columns = source.split(LEFT)
    left, right = columns.split(RIGHT)
    with pymupdf.open() as document:
        below = _write(document, header.strip(), 60, 535, TOP) + 20
        _write(document, left.strip(), 60, 200, below)
        _write(document, right.strip(), 230, 535, below)
        return document.tobytes()


def scan(source: str) -> bytes:
    """Pictures of the pages, slightly turned, with no text inside the file."""
    with pymupdf.open("pdf", one_column(source)) as original, pymupdf.open() as document:
        for sheet in original:
            matrix = pymupdf.Matrix(200 / 72, 200 / 72).prerotate(0.4)
            picture = sheet.get_pixmap(matrix=matrix, colorspace=pymupdf.csGRAY)
            page = document.new_page()
            page.insert_image(page.rect, pixmap=picture)
        return document.tobytes(deflate=True)


def word(source: str) -> bytes:
    document = docx.Document()
    for line in source.splitlines():
        if line.startswith("- "):
            document.add_paragraph(line.removeprefix("- "), style="List Bullet")
        else:
            document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


LAYOUTS: dict[str, Callable[[str], bytes]] = {
    "one-column": one_column,
    "two-column": two_columns,
    "docx": word,
    "scan": scan,
}


def _write(document: pymupdf.Document, text: str, x: float, right: float, y: float) -> float:
    """Write lines below each other, on a new page when one is full. Returns the last height."""
    font = pymupdf.Font("helv")
    number = 0
    for line in text.splitlines():
        for piece in _wrap(line, font, right - x):
            if y > BOTTOM:
                number, y = number + 1, TOP
            while document.page_count <= number:
                document.new_page()
            page = document[number]
            writer = pymupdf.TextWriter(page.rect)
            writer.append((x, y), piece, font=font, fontsize=SIZE)
            writer.write_text(page)
            y += 14
        if not line:
            y += 10
    return y


def _wrap(line: str, font: pymupdf.Font, width: float) -> Iterator[str]:
    current = ""
    for part in line.split():
        longer = f"{current} {part}".strip()
        if current and font.text_length(longer, SIZE) > width:
            yield current
            longer = part
        current = longer
    if current:
        yield current
