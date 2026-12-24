"""PDF text extraction that keeps the reading order of columns and right-aligned dates."""

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from cherryproof_nlp.parsing.errors import DocumentError

MAX_PAGES = 30
MAX_OCR_PAGES = 10
OCR_DPI = 300
MAX_OCR_PIXELS = 25_000_000
PICTURE_WIDTH = 1200
MAX_PICTURE_PIXELS = 4_000_000
# Below this, a page with pictures on it is almost certainly a scan.
MIN_PAGE_CHARACTERS = 30


@dataclass(frozen=True)
class Line:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str

    @property
    def height(self) -> float:
        return max(self.y1 - self.y0, 1.0)


def parse_pdf(data: bytes, tessdata: Path | None) -> tuple[str, int, bool]:
    """Return the text, the number of pages, and whether OCR was needed."""
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except (RuntimeError, ValueError) as error:
        raise DocumentError("corrupted") from error
    with document:
        if document.needs_pass:
            raise DocumentError("password_protected")
        if document.page_count == 0:
            raise DocumentError("corrupted")
        if document.page_count > MAX_PAGES:
            raise DocumentError("too_many_pages")
        texts, ocr_pages = [], 0
        for page in document:
            try:
                lines = _lines(page.get_text("dict"))
                if _looks_scanned(page, lines):
                    ocr_pages += 1
                    if tessdata is None or not (tessdata / "eng.traineddata").is_file():
                        raise DocumentError("needs_ocr")
                    if ocr_pages > MAX_OCR_PAGES:
                        raise DocumentError("too_many_pages")
                    lines = _ocr(page, tessdata)
            except (RuntimeError, ValueError) as error:
                raise DocumentError("corrupted") from error
            texts.append(layout_text(lines, page.rect.width))
        return "\n\n".join(texts), document.page_count, ocr_pages > 0


def render_page(data: bytes, number: int) -> bytes:
    """Draw one page, counted from 1, as a PNG picture."""
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise DocumentError("password_protected")
            if not 1 <= number <= document.page_count:
                raise DocumentError("no_such_page")
            page = document[number - 1]
            width, height = max(page.rect.width, 1), max(page.rect.height, 1)
            # A page can claim to be enormous, so limit the total size as well as the width.
            scale = min(PICTURE_WIDTH / width, (MAX_PICTURE_PIXELS / (width * height)) ** 0.5)
            return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")
    except (RuntimeError, ValueError) as error:
        raise DocumentError("corrupted") from error


def _looks_scanned(page: pymupdf.Page, lines: list[Line]) -> bool:
    characters = sum(len(line.text.replace(" ", "")) for line in lines)
    return characters < MIN_PAGE_CHARACTERS and bool(page.get_images())


def _ocr(page: pymupdf.Page, tessdata: Path) -> list[Line]:
    # A page can claim to be enormous. Lower the resolution instead of running out of memory.
    square_inches = page.rect.width * page.rect.height / 72**2
    dpi = min(OCR_DPI, int((MAX_OCR_PIXELS / max(square_inches, 1)) ** 0.5))
    textpage = page.get_textpage_ocr(dpi=dpi, full=True, language="eng", tessdata=str(tessdata))
    return _lines(page.get_text("dict", textpage=textpage))


def _lines(content: dict) -> list[Line]:
    lines = []
    for block in content["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text and abs(line["dir"][0]) > 0.9:  # skip text printed sideways
                lines.append(Line(*line["bbox"], text))
    return lines


def layout_text(lines: list[Line], page_width: float) -> str:
    gutter = _find_gutter(lines, page_width)
    if gutter is None:
        return _rows(lines)
    crossing = [line for line in lines if line.x0 < gutter < line.x1]
    left = [line for line in lines if line.x1 <= gutter]
    right = [line for line in lines if line.x0 >= gutter]
    top = max(min(line.y0 for line in left), min(line.y0 for line in right))
    header = [line for line in crossing if line.y0 < top]
    for line in crossing:
        if line not in header:
            (left if (line.x0 + line.x1) / 2 < gutter else right).append(line)
    return "\n\n".join(_rows(part) for part in (header, left, right) if part)


def _find_gutter(lines: list[Line], page_width: float) -> float | None:
    """Find the empty vertical strip between two columns, if the page has two."""
    best: tuple[int, float] | None = None
    for percent in range(25, 76):
        x = page_width * percent / 100
        left = [line for line in lines if line.x1 <= x]
        right = [line for line in lines if line.x0 >= x]
        crossing = len(lines) - len(left) - len(right)
        if len(left) < 4 or len(right) < 4 or crossing > 0.15 * len(lines):
            continue
        # Dates pushed to the right margin are not a column of their own.
        dates = sum(1 for line in right if _mostly_date(line.text))
        smaller = min(sum(len(line.text) for line in side) for side in (left, right))
        if dates > len(right) / 2 or smaller < 0.15 * sum(len(line.text) for line in lines):
            continue
        if best is None or crossing < best[0]:
            best = (crossing, x)
    return best[1] if best else None


def _mostly_date(text: str) -> bool:
    letters = re.sub(r"(?i)[a-z]*(?:19|20)\d\d|present|current|\b[a-z]{3,9}\b\.?(?= )", "", text)
    return bool(re.search(r"(?:19|20)\d\d", text)) and len(re.sub(r"[\W\d_]", "", letters)) < 4


def _rows(lines: list[Line]) -> str:
    """Join pieces that sit side by side, and mark larger vertical gaps with a blank line."""
    rows: list[list[Line]] = []
    for line in sorted(lines, key=lambda item: (item.y0, item.x0)):
        if rows:
            first = rows[-1][0]
            overlap = min(first.y1, line.y1) - max(first.y0, line.y0)
            if overlap > 0.5 * min(first.height, line.height):
                rows[-1].append(line)
                continue
        rows.append([line])
    output: list[str] = []
    bottom = None
    for row in rows:
        row.sort(key=lambda item: item.x0)
        if bottom is not None and row[0].y0 - bottom > 0.7 * row[0].height:
            output.append("")
        text = row[0].text
        for before, after in zip(row, row[1:], strict=False):
            text += ("\t" if after.x0 - before.x1 > after.height else " ") + after.text
        output.append(text)
        bottom = max(line.y1 for line in row)
    return "\n".join(output)
