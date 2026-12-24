import io
import pickle
import zipfile
from pathlib import Path

import docx
import pymupdf
import pytest
from cherryproof_nlp import samples
from cherryproof_nlp.parsing import DocumentError, detect_kind, parse_document, render_page
from cherryproof_nlp.parsing.text import normalize_text

TESSDATA = Path(__file__).parents[2] / ".local" / "tessdata"
needs_tesseract = pytest.mark.skipif(
    not (TESSDATA / "eng.traineddata").is_file(), reason="Tesseract language data not installed"
)


def pdf(*texts: str, **save) -> bytes:
    with pymupdf.open() as document:
        for text in texts:
            document.new_page().insert_text((60, 60), text)
        return document.tobytes(**save)


def word(build) -> bytes:
    document = docx.Document()
    build(document)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def error_code(data: bytes, tessdata=None) -> str:
    with pytest.raises(DocumentError) as caught:
        parse_document(data, tessdata)
    return caught.value.code


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "empty_file"),
        (b"Just some text", "unsupported_format"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 600, "unsupported_format"),  # old .doc
        (b"\x89PNG\r\n\x1a\n" + b"\0" * 100, "unsupported_format"),
        (b"%PDF-1.7\nthis is not really a pdf", "corrupted"),
        (pdf("x")[:200], "corrupted"),
        (pdf(""), "no_text"),
        (pdf(*["page"] * 31), "too_many_pages"),
        (pdf("x", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a"), "password_protected"),
        (word(lambda document: None), "no_text"),
    ],
)
def test_unreadable_files_are_explained(data, code):
    assert error_code(data) == code


def test_a_page_becomes_a_picture():
    picture = pymupdf.Pixmap(render_page(pdf("one", "two"), 2))
    assert picture.width == 1200


@pytest.mark.parametrize(
    ("data", "page", "code"),
    [
        (pdf("x"), 2, "no_such_page"),
        (pdf("x"), 0, "no_such_page"),
        (b"%PDF-1.7\nthis is not really a pdf", 1, "corrupted"),
        (pdf("x", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a"), 1, "password_protected"),
    ],
)
def test_a_page_that_cannot_be_drawn_is_explained(data, page, code):
    with pytest.raises(DocumentError) as caught:
        render_page(data, page)
    assert caught.value.code == code


def test_a_page_with_an_enormous_size_gives_a_normal_picture():
    with pymupdf.open() as document:
        document.new_page(width=14_000, height=14_000)
        document.new_page(width=10, height=14_000)
        data = document.tobytes()
    for number in (1, 2):
        picture = pymupdf.Pixmap(render_page(data, number))
        assert picture.width * picture.height <= 4_100_000


def test_damaged_word_file_is_reported():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", "<broken")
    assert error_code(buffer.getvalue()) == "corrupted"


def test_zip_bomb_is_refused_before_unpacking():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * (101 * 1024 * 1024))
    assert len(buffer.getvalue()) < 1_000_000
    assert error_code(buffer.getvalue()) == "corrupted"


def test_kind_comes_from_the_content():
    assert detect_kind(samples.analyst_pdf()) == "pdf"
    assert detect_kind(samples.nurse_docx()) == "docx"
    assert detect_kind(b"MZ\x90 renamed-program.pdf") is None


def test_scan_without_ocr_is_flagged_not_treated_as_empty():
    assert error_code(samples.scanned_pdf()) == "needs_ocr"
    assert error_code(samples.scanned_pdf(), Path("does-not-exist")) == "needs_ocr"


@needs_tesseract
def test_scan_is_read_with_ocr():
    document = parse_document(samples.scanned_pdf(), TESSDATA)
    assert document.used_ocr
    assert "Project Manager, Adventure Works" in document.text


@needs_tesseract
def test_huge_scanned_page_does_not_exhaust_memory():
    with pymupdf.open(stream=samples.scanned_pdf(), filetype="pdf") as source:
        picture = source[0].get_pixmap(dpi=100)
    with pymupdf.open() as document:
        page = document.new_page(width=14_000, height=14_000)
        page.insert_image(page.rect, pixmap=picture)
        data = document.tobytes()
    assert parse_document(data, TESSDATA).used_ocr


def test_two_columns_are_read_one_after_the_other():
    text = parse_document(samples.engineer_pdf()).text
    order = [
        text.index(word) for word in ("Tomas", "SKILLS", "AWS", "EDUCATION", "WORK", "Tailspin")
    ]
    assert order == sorted(order)


def test_right_aligned_dates_stay_on_their_line():
    text = parse_document(samples.analyst_pdf()).text
    assert "Senior Data Analyst\tMar 2021 - Present" in text


def test_word_tables_lists_and_page_header_are_read():
    text = parse_document(samples.nurse_docx()).text
    assert text.startswith("Grace Okafor")
    assert "Ward Manager\t09/2020 - Present" in text
    assert "• Leadership of 18 nurses" in text


def test_word_layout_table_reads_each_cell_in_full():
    def build(document):
        cells = document.add_table(rows=1, cols=2).rows[0].cells
        for cell, lines in zip(cells, (["Skills", "SQL"], ["Experience", "Analyst"]), strict=True):
            cell.text = lines[0]
            cell.add_paragraph(lines[1])

    assert parse_document(word(build)).text.split() == ["Skills", "SQL", "Experience", "Analyst"]


def test_normalizing_keeps_meaning():
    raw = (
        "Pyt\u200bhon\u00ad\x00  and   SQL\r\n\uf0b7 e\ufb03cient\n\n\n\n- led\n"
        "full-time\nC++ \t 2020"
    )
    assert normalize_text(raw) == "Python and SQL\n• efficient\n\n• led\nfull-time\nC++\t2020"


def test_errors_survive_the_trip_between_processes():
    assert pickle.loads(pickle.dumps(DocumentError("corrupted"))).code == "corrupted"  # noqa: S301
