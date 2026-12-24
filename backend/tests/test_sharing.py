"""The shortlist as a PDF or Excel file for the hiring manager."""

import re
import zipfile
from datetime import date, datetime
from html import unescape
from io import BytesIO

import pymupdf
import pytest
from app.models import Candidate, HiringEntry
from app.services.resumes import ReadTimeoutError
from app.services.sharing import Note, SharedPerson, SharedShortlist
from app.services.shortlist_excel import write_excel
from app.services.shortlist_pdf import write_pdf
from sqlalchemy import select, update

from .helpers import open_job, run, sign_in
from .test_hiring import SOON, add_note, change, decide

pytestmark = pytest.mark.usefixtures("model")


class Inline:
    """Makes the PDF without a second process, which takes a while to start."""

    def run(self, shortlist):
        return write_pdf(shortlist)

    def close(self):
        pass


@pytest.fixture(autouse=True)
def fast_pdf(client, request):
    if "real_helper" not in request.keywords:
        client.app.state.pdf_writer = Inline()


@pytest.fixture
def priya(client, ana, job, people):
    decide(client, ana, job, people["priya"], "shortlist")
    run(client, ana, job)
    return people["priya"]


def share(client, headers, job, status=200, **params):
    url = f"/api/v1/jobs/{job['id']}/hiring/file"
    response = client.get(url, headers=headers, params={"kind": "pdf"} | params)
    assert response.status_code == status, response.text
    return response


def pdf_text(data: bytes) -> str:
    with pymupdf.open("pdf", data) as document:
        return " ".join(" ".join(page.get_text() for page in document).split())


def excel_part(data: bytes, name: str) -> str:
    with zipfile.ZipFile(BytesIO(data)) as archive:
        return archive.read(f"xl/{name}.xml").decode()


def excel_text(data: bytes) -> list[str]:
    return [
        unescape(text)
        for text in re.findall(r"<t[^>]*>(.*?)</t>", excel_part(data, "sharedStrings"), re.S)
    ]


def both(client, headers, job, **params) -> tuple[str, str]:
    """The text of the two files."""
    pdf = share(client, headers, job, kind="pdf", **params).content
    excel = share(client, headers, job, kind="excel", **params).content
    return pdf_text(pdf), "\n".join(excel_text(excel))


def test_both_files_show_the_people_and_their_skills(client, ana, job, priya):
    [match] = [
        item
        for item in client.get(f"/api/v1/jobs/{job['id']}/matches", headers=ana).json()["items"]
        if item["candidate_id"] == priya["id"]
    ]
    pdf, excel = both(client, ana, job)
    assert f"Shortlist for {job['title']}" in pdf
    assert f"{int(match['score'] * 100 + 0.5)}%" in pdf
    found, total = match["required_skills_found"], match["required_skills"]
    assert f"{found} of {total}" in excel
    assert (f"all {total}" if found == total else f"{found} of {total}") in pdf
    for text in (pdf, excel):
        assert "Priya Nair" in text
        assert match["latest_title"] in text
        assert "Shortlisted" in text


def test_a_download_manager_does_not_recognise_the_file(client, ana, job, priya):
    """Such programs take over what looks like a download, and leave the page empty-handed."""
    for kind, start in (("pdf", b"%PDF"), ("excel", b"PK")):
        response = share(client, ana, job, kind=kind)
        assert response.content.startswith(start)
        assert response.headers["content-type"] == "application/vnd.cherryproof.shortlist"
        assert "content-disposition" not in response.headers
        assert "no-store" in response.headers["cache-control"]


def test_contact_details_and_notes_only_when_asked(client, db, ana, job, priya):
    db.execute(update(Candidate).values(email="priya@example.com", phone="+1 202 555 0142"))
    add_note(client, ana, job, priya, "Prefers calls after five.")
    contact, note = ("priya@example.com", "+1 202 555 0142"), "Prefers calls after five."
    for text in both(client, ana, job):
        assert not any(detail in text for detail in (*contact, note))
    for text in both(client, ana, job, contact=True):
        assert all(detail in text for detail in contact)
        assert note not in text
    for text in both(client, ana, job, notes=True):
        assert note in text
        assert not any(detail in text for detail in contact)


def test_notes_for_another_job_stay_there(client, ana, job, priya):
    other = open_job(client, ana)
    decide(client, ana, other, priya, "shortlist")
    add_note(client, ana, other, priya, "Only for the other job.")
    assert all("other job" not in text for text in both(client, ana, job, notes=True))


def test_only_people_who_are_still_in_the_running(client, ana, job, people, priya):
    decide(client, ana, job, people["grace"], "maybe")
    assert all("Grace" not in text for text in both(client, ana, job))
    decide(client, ana, job, people["grace"], "shortlist")
    assert all("Grace" in text for text in both(client, ana, job))
    change(client, ana, job, people["grace"], stage="not_selected")
    assert all("Grace" not in text for text in both(client, ana, job))


def test_best_fit_first(client, ana, job, people, priya):
    decide(client, ana, job, people["grace"], "shortlist")
    for text in both(client, ana, job):
        assert text.index("Priya Nair") < text.index("Grace")


def test_the_interview_is_in_the_time_zone_of_the_recruiter(client, ana, job, priya):
    change(client, ana, job, priya, stage="interview", interview_at=SOON)
    pdf = share(client, ana, job, time_zone="Asia/Karachi").content
    assert "Tue 29 Dec, 11:00" in pdf_text(pdf)
    pdf = share(client, ana, job, time_zone="America/New_York").content
    assert "Tue 29 Dec, 01:00" in pdf_text(pdf)
    # A date that belongs to an earlier stage says nothing any more.
    change(client, ana, job, priya, stage="offer")
    assert "29 Dec" not in pdf_text(share(client, ana, job).content)


def test_someone_without_a_score(client, ana, job, people):
    decide(client, ana, job, people["priya"], "shortlist")
    pdf, excel = both(client, ana, job)
    assert "No score yet" in pdf
    assert "Not compared with this job yet" in pdf
    assert "Priya Nair" in excel


def test_nobody_to_share(client, ana, job, people):
    share(client, ana, job, status=409)
    decide(client, ana, job, people["priya"], "shortlist")
    change(client, ana, job, people["priya"], stage="not_selected")
    share(client, ana, job, status=409)


def test_someone_elses_shortlist_cannot_be_downloaded(client, job, priya):
    share(client, sign_in(client, "ben@example.com"), job, status=404)
    share(client, {}, job, status=401)


@pytest.mark.parametrize("zone", ["Mars/Base", "Asia", "../secret", "", "x" * 65])
def test_an_unknown_time_zone_is_refused(client, ana, job, priya, zone):
    share(client, ana, job, status=422, time_zone=zone)


def test_an_unknown_kind_of_file_is_refused(client, ana, job, priya):
    share(client, ana, job, status=422, kind="word")


def test_a_file_that_takes_too_long(client, ana, job, priya):
    class Stuck(Inline):
        def run(self, shortlist):
            raise ReadTimeoutError

    client.app.state.pdf_writer = Stuck()
    share(client, ana, job, status=503)
    share(client, ana, job, kind="excel")


@pytest.mark.real_helper
def test_the_real_helper_process_makes_the_pdf(client, ana, job, priya):
    assert "Priya Nair" in pdf_text(share(client, ana, job).content)


def test_downloading_changes_nothing(client, db, ana, job, priya):
    both(client, ana, job, contact=True, notes=True)
    assert db.scalars(select(HiringEntry)).all() == []


def shortlist(*people: SharedPerson, title="Data Analyst") -> SharedShortlist:
    return SharedShortlist(title, date(2026, 12, 24), people, with_contact=True, with_notes=True)


def person(name="Priya Nair", **details) -> SharedPerson:
    known = {"job_title": "Analyst", "stage": "Contacted", "interview": None, "percent": 50}
    return SharedPerson(name, **known | details)


def test_text_from_a_resume_never_becomes_a_formula_a_link_or_markup():
    texts = ("=1+1", "+cmd|' /C calc'!A0", "@SUM(A1)", "https://example.com", "<b>bold</b> & more")
    risky = shortlist(
        *(
            person(text, job_title=text, email=text, notes=(Note(date(2026, 1, 2), text),))
            for text in texts
        ),
        title="R&D <Lead>",
    )
    excel, pdf = write_excel(risky), pdf_text(write_pdf(risky))
    sheet = excel_part(excel, "worksheets/sheet1")
    assert "<f>" not in sheet
    assert "hyperlink" not in sheet
    assert "Shortlist for R&amp;&amp;D" in sheet  # a single "&" is a command in a footer
    assert "Shortlist for R&D <Lead>" in pdf
    for text in texts:
        assert text in excel_text(excel)
        assert text in pdf


def test_an_interview_and_a_score_are_values_that_excel_can_sort():
    file = write_excel(shortlist(person(interview=datetime(2026, 12, 29, 11), percent=77)))
    sheet = excel_part(file, "worksheets/sheet1")
    assert re.search(r'<c r="C2" s="\d+"><v>0.77</v>', sheet)
    assert re.search(r'<c r="E2" s="\d+"><v>46385.458333', sheet)
    assert '<autoFilter ref="A1:L2"/>' in sheet


def test_very_long_notes_go_on_over_several_pages():
    notes = tuple(
        Note(date(2026, 1, n + 1), f"Start{n} " + "word " * 390 + f"End{n}") for n in range(20)
    )
    long = shortlist(person("Before"), person("Many Notes", notes=notes), person("After"))
    data = write_pdf(long)
    text = pdf_text(data)
    for n in range(20):
        assert f"Start{n} " in text
        assert f"End{n}" in text
    assert text.index("End19") < text.index("After")
    with pymupdf.open("pdf", data) as document:
        assert f"1 of {len(document)}" in document[0].get_text()
        for page in document:
            lowest = max(block[3] for block in page.get_text("blocks"))
            assert lowest < page.rect.height - 20
    # One cell of Excel has a limit, and the file stays valid.
    assert max(map(len, excel_text(write_excel(long)))) <= 32_767


def test_names_in_other_scripts():
    names = ("Łukasz Żółć", "Нина Петрова", "王小明", "Ελένη")
    assert all(name in pdf_text(write_pdf(shortlist(person(name)))) for name in names)


def test_text_can_be_searched_and_copied():
    """A font can draw "fi" as one shape that turns into something else when it is copied."""
    words = (
        "first fit after office shift ABCDEFGHIJKLM NOPQRSTUVWXYZ abcdefghijklm nopqrstuvwxyz 0123"
    )
    text = pdf_text(write_pdf(shortlist(person(notes=(Note(date(2026, 1, 2), words),)))))
    assert words in text
    assert "1 person. Skills are read from each resume." in text
