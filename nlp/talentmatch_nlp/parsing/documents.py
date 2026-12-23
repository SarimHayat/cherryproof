"""One entry point for every supported file type."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from talentmatch_nlp.parsing.docx import is_docx, parse_docx
from talentmatch_nlp.parsing.errors import DocumentError
from talentmatch_nlp.parsing.pdf import parse_pdf
from talentmatch_nlp.parsing.text import normalize_text

DocumentKind = Literal["pdf", "docx"]


@dataclass(frozen=True)
class ParsedDocument:
    text: str
    page_count: int | None  # Word files do not record one
    used_ocr: bool


def detect_kind(data: bytes) -> DocumentKind | None:
    """Identify a file by its content. Its name can say anything."""
    if b"%PDF-" in data[:1024]:
        return "pdf"
    return "docx" if is_docx(data) else None


def parse_document(data: bytes, tessdata: Path | None = None) -> ParsedDocument:
    """Read a resume. Pass the Tesseract data folder to allow OCR on scanned pages."""
    if not data:
        raise DocumentError("empty_file")
    kind = detect_kind(data)
    if kind is None:
        raise DocumentError("unsupported_format")
    if kind == "pdf":
        raw, pages, used_ocr = parse_pdf(data, tessdata)
    else:
        raw, pages, used_ocr = parse_docx(data), None, False
    text = normalize_text(raw)
    if not text:
        raise DocumentError("no_text")
    return ParsedDocument(text, pages, used_ocr)
