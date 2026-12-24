"""Word document text extraction, including tables, text boxes and the page header."""

import io
import zipfile
from collections.abc import Iterator

import docx
from docx.oxml.ns import qn

from cherryproof_nlp.parsing.errors import DocumentError

# A small zip can unpack to gigabytes, so check the declared sizes before unpacking.
MAX_UNPACKED_BYTES = 100 * 1024 * 1024
MAX_PARTS = 5_000

_P, _TABLE, _ROW, _CELL = qn("w:p"), qn("w:tbl"), qn("w:tr"), qn("w:tc")
_TEXTBOX = qn("w:txbxContent")
# Word stores each text box twice, once for old versions. Reading both would duplicate text.
_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
_CONTAINERS = {qn("w:sdt"), qn("w:sdtContent"), qn("w:ins"), qn("w:smartTag")}


def is_docx(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return "word/document.xml" in archive.namelist()
    except (zipfile.BadZipFile, ValueError, OSError):
        return False


def parse_docx(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            parts = archive.infolist()
            if len(parts) > MAX_PARTS or sum(p.file_size for p in parts) > MAX_UNPACKED_BYTES:
                raise DocumentError("corrupted")
        document = docx.Document(io.BytesIO(data))
        section = document.sections[0] if len(document.sections) else None
        lines: list[str] = []
        if section is not None:
            if section.different_first_page_header_footer:
                lines += _blocks(section.first_page_header._element)
            else:
                lines += _blocks(section.header._element)
        lines += _blocks(document.element.body)
        return "\n".join(lines)
    except DocumentError:
        raise
    except Exception as error:  # python-docx raises many unrelated types for damaged files
        raise DocumentError("corrupted") from error


def _blocks(parent) -> Iterator[str]:
    for child in parent:
        if child.tag == _P:
            yield _paragraph(child)
            for box in child.iter(_TEXTBOX):
                if not any(ancestor.tag == _FALLBACK for ancestor in box.iterancestors()):
                    yield from _blocks(box)
        elif child.tag == _TABLE:
            for row in child.iter(_ROW):
                if next(a for a in row.iterancestors() if a.tag == _TABLE) is child:
                    yield from _row(row)
        elif child.tag in _CONTAINERS:
            yield from _blocks(child)


def _row(row) -> Iterator[str]:
    cells = [[line for line in _blocks(cell)] for cell in row if cell.tag == _CELL]
    filled = [[line for line in cell if line.strip()] for cell in cells]
    if all(len(cell) <= 1 for cell in filled):
        # One line per cell reads as a single line, such as a job title and its dates.
        yield "\t".join(cell[0] for cell in filled if cell)
    else:
        for cell in cells:
            yield from cell
            yield ""


def _paragraph(paragraph) -> str:
    text = "".join(_runs(paragraph))
    is_list_item = paragraph.pPr is not None and paragraph.pPr.numPr is not None
    style = paragraph.style or ""
    if text.strip() and (is_list_item or style.startswith("ListBullet")):
        return f"• {text}"
    return text


def _runs(element) -> Iterator[str]:
    for child in element:
        if child.tag == qn("w:t"):
            yield child.text or ""
        elif child.tag == qn("w:tab"):
            yield "\t"
        elif child.tag in (qn("w:br"), qn("w:cr")):
            yield "\n"
        elif child.tag not in (_TEXTBOX, _FALLBACK, qn("w:pPr"), qn("w:rPr")):
            yield from _runs(child)
