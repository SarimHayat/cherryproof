"""Synthetic resumes for tests and demonstrations. Every person and company is invented."""

import io

import docx
import pymupdf

ANALYST = """Priya Nair
Data Analyst
Leeds, United Kingdom | priya.nair@example.com | +44 7700 900123

Profile
Data analyst who turns messy operational data into reports people use.

Experience

Senior Data Analyst\tMar 2021 - Present
Northwind Traders
- Built Python and pandas pipelines that replaced manual Excel reports
- Designed Power BI dashboards used by 40 store managers

Data Analyst\tJun 2018 - Feb 2021
Contoso Retail
- Wrote SQL queries against PostgreSQL for weekly sales analysis
- Ran A/B testing for the online store

Education

BSc in Statistics\t2015 - 2018
University of Leeds

Skills
Python, SQL, pandas, Power BI, Excel, R, Git, Communication
"""

ENGINEER_HEADER = "Tomas Herrera"
ENGINEER_LEFT = """CONTACT
tomas.herrera@example.com
(512) 555-0142
Austin, TX

SKILLS
JavaScript
TypeScript
React
Node.js
Docker
AWS

EDUCATION
University of Texas
Bachelor of Science in
Computer Science
2012 - 2016
"""
ENGINEER_RIGHT = """WORK EXPERIENCE

Fabrikam Software
Software Engineer | 2019 - 2023
- Built React front ends for a billing product
- Moved services to Docker and AWS

Tailspin Toys
Junior Developer | 2016 - 2019
- Maintained a Node.js order service
"""

SCANNED = """Daniel Osei
daniel.osei@example.com

Work History

Project Manager, Adventure Works
January 2017 - December 2019
- Led agile delivery of a Salesforce rollout

Skills
Project Management, Scrum, Jira, Salesforce
"""


def _write(page: pymupdf.Page, text: str, x: float, y: float, right: float) -> None:
    for line in text.splitlines():
        for index, piece in enumerate(line.split("\t")):
            width = pymupdf.get_text_length(piece, "helv", 10)
            page.insert_text((right - width if index else x, y), piece, fontsize=10)
        y += 14 if line else 10


def analyst_pdf() -> bytes:
    """One column, with dates pushed to the right margin."""
    with pymupdf.open() as document:
        _write(document.new_page(), ANALYST, 60, 60, right=535)
        return document.tobytes()


def engineer_pdf() -> bytes:
    """Two columns under a wide header."""
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((60, 60), ENGINEER_HEADER, fontsize=30)
        _write(page, ENGINEER_LEFT, 60, 110, right=200)
        _write(page, ENGINEER_RIGHT, 260, 110, right=535)
        return document.tobytes()


def scanned_pdf() -> bytes:
    """A picture of a page, with no text inside the file."""
    with pymupdf.open() as source, pymupdf.open() as document:
        _write(source.new_page(), SCANNED, 60, 60, right=535)
        picture = source[0].get_pixmap(dpi=200)
        page = document.new_page()
        page.insert_image(page.rect, pixmap=picture)
        return document.tobytes(deflate=True)


def nurse_docx() -> bytes:
    """A Word file with contact details in the page header and dates in a table."""
    document = docx.Document()
    document.sections[0].header.paragraphs[0].text = "Grace Okafor"
    document.add_paragraph("grace.okafor@example.com | 0113 496 0000 | Bristol, England")
    document.add_heading("Employment History", 1)
    for title, dates, employer, duty in (
        ("Ward Manager", "09/2020 - Present", "St Brannock Hospital", "Leadership of 18 nurses"),
        ("Staff Nurse", "02/2016 - 08/2020", "Riverside Clinic", "Patient care on two wards"),
    ):
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text, table.cell(0, 1).text = title, dates
        document.add_paragraph(employer)
        document.add_paragraph(duty, style="List Bullet")
        document.add_paragraph("")
    document.add_heading("Education", 1)
    document.add_paragraph("Bachelor of Nursing, University of Bristol, 2015")
    document.add_heading("Key Skills", 1)
    document.add_paragraph("Leadership, Patient Care, Microsoft Excel")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


SAMPLES = {
    "priya-nair.pdf": analyst_pdf,
    "tomas-herrera-two-columns.pdf": engineer_pdf,
    "daniel-osei-scanned.pdf": scanned_pdf,
    "grace-okafor.docx": nurse_docx,
}

ANALYST_JOB = """Data Analyst

About us
Northwind Traders runs 40 stores and has over 20 years of experience in retail. We use Salesforce.

What you'll do
- Build weekly sales dashboards in Power BI
- Explain results to store managers

Requirements
- 3+ years of experience in data analysis
- Strong SQL and Python skills
- Bachelor's degree in Statistics, Economics or a related field
- Clear written communication

Nice to have
- Experience with Tableau or Looker
- Knowledge of dbt

Benefits
- 28 days of holiday
- Free Excel training

We welcome applicants regardless of age, gender or nationality.
"""

ENGINEER_JOB = """Job Title: Full-Stack Developer
Location: Remote

Fabrikam Software is looking for a developer to join its billing team. You must have at least
two years of experience with React or Vue. Node.js is required, and TypeScript is a plus.

Our tech stack: Docker, AWS, PostgreSQL

Applicants must be under 35 years old.
"""

SAMPLE_JOBS = {
    "data-analyst-job.txt": ANALYST_JOB,
    "full-stack-developer-job.txt": ENGINEER_JOB,
}
