from datetime import date
from pathlib import Path

import pytest
from cherryproof_nlp import samples
from cherryproof_nlp.extraction import (
    DateRange,
    canonical_skill,
    extract_profile,
    months_worked,
    role_months,
)
from cherryproof_nlp.extraction.dates import RANGE, parse_range
from cherryproof_nlp.extraction.sections import split_sections
from cherryproof_nlp.extraction.skills import find_skills
from cherryproof_nlp.parsing import parse_document

TODAY = date(2026, 12, 15)


def jobs(section: str):
    return [
        (job.title, job.company) for job in extract_profile(f"A B\n\nExperience\n{section}").jobs
    ]


def education(section: str):
    return extract_profile(f"A B\n\nEducation\n{section}").education


def names(line: str, in_skill_list: bool = False) -> set[str]:
    return {hit.skill.name for hit in find_skills([line], in_skill_list)}


# Dates


@pytest.mark.parametrize(
    ("text", "start", "end", "precision"),
    [
        ("Jan 2020 - Mar 2021", (2020, 1), (2021, 3), "month"),
        ("January 2020 – Present", (2020, 1), None, "month"),
        ("Sept. 2019 to Oct. 2020", (2019, 9), (2020, 10), "month"),
        ("01/2020 — 12/2020", (2020, 1), (2020, 12), "month"),
        ("2020-03 - 2021-04", (2020, 3), (2021, 4), "month"),
        ("Jan '19 - Feb '20", (2019, 1), (2020, 2), "month"),
        ("Jan - Mar 2020", (2020, 1), (2020, 3), "month"),
        ("2019-2021", (2019, 1), (2021, 1), "year"),
        ("2019 - current", (2019, 1), None, "year"),
        ("Since May 2022", (2022, 5), None, "month"),
        ("May 2022 to date", (2022, 5), None, "month"),
        ("Summer 2024", (2024, 1), (2024, 1), "year"),
        ("Fall 2019 - Spring 2021", (2019, 1), (2021, 1), "year"),
    ],
)
def test_date_ranges(text, start, end, precision):
    assert parse_range(RANGE.search(text)) == DateRange(
        date(*start, 1), end and date(*end, 1), end is None, precision
    )


def test_impossible_dates_are_not_corrected():
    assert parse_range(RANGE.search("2021 - 2019")) is None
    assert RANGE.search("13/2020 - 14/2020") is None


@pytest.mark.parametrize("text", ["555-0142", "maybe 2020", "3-5 years", "ISO 27001-2013"])
def test_other_numbers_are_not_date_ranges(text):
    assert RANGE.search(text) is None


def month_range(start, end, precision="month"):
    return DateRange(date(*start, 1), end and date(*end, 1), end is None, precision)


def test_role_length():
    assert role_months(month_range((2020, 1), (2020, 12)), TODAY) == 12
    assert role_months(month_range((2026, 11), None), TODAY) == 2
    assert role_months(month_range((2019, 1), (2021, 1), "year"), TODAY) == 24
    # "2020 - 2020" could be any length, so none is claimed.
    assert role_months(month_range((2020, 1), (2020, 1), "year"), TODAY) is None
    assert role_months(DateRange(None, date(2020, 1, 1), False, "month"), TODAY) is None


def test_overlapping_jobs_are_counted_once():
    first, second = month_range((2020, 1), (2020, 12)), month_range((2020, 7), (2021, 6))
    inside = month_range((2020, 3), (2020, 4))
    assert months_worked([second, inside, first], TODAY) == 18
    assert months_worked([], TODAY) == 0


# Jobs


@pytest.mark.parametrize(
    "section",
    [
        "Data Analyst, Contoso\tJan 2020 - Present\n• Did things",
        "Data Analyst | Contoso | Jan 2020 - Present\n• Did things",
        "Contoso\tJan 2020 - Present\nData Analyst\n• Did things",
        "Contoso\nData Analyst\tJan 2020 - Present\n• Did things",
        "Data Analyst\tJan 2020 - Present\nContoso\n• Did things",
        "Data Analyst\nContoso\nJan 2020 - Present\n• Did things",
        "Data Analyst at Contoso (Jan 2020 - Present)\nDid things for people.",
        "Contoso - Data Analyst\nJan 2020 - Present",
        "Jan 2020 - Present\tData Analyst\nContoso, Boston, MA\n• Did things",
        "Data Analyst\tJan 2020 - Present\nContoso\tAustin, TX\n• Did things",
        "Jan 2020 - Present\nContoso\nData Analyst\nDid things for people.",
        "Contoso, Remote\nData Analyst\tJan 2020 - Present\n• Did things",
        "Data Analyst\nContoso, Lyon\nJan 2020 - Present\n• Did things",
        "Data Analyst\nContoso (garden furniture)\nJan 2020 - Present\n• Did things",
        "Jan 2020 - Present: Data Analyst at Contoso\nDid things for people.",
    ],
)
def test_common_job_layouts(section):
    assert jobs(section) == [("Data Analyst", "Contoso")]


def test_consecutive_jobs_do_not_swallow_each_other():
    section = """Contoso
Data Analyst\tJan 2020 - Present
• Built reports
Fabrikam, Inc.
Junior Developer\tJan 2018 - Dec 2019
• Fixed bugs"""
    found = extract_profile(f"A B\nExperience\n{section}").jobs
    assert [(job.title, job.company) for job in found] == [
        ("Data Analyst", "Contoso"),
        ("Junior Developer", "Fabrikam, Inc."),
    ]
    assert [job.description for job in found] == ["• Built reports", "• Fixed bugs"]


@pytest.mark.parametrize(
    ("header", "company"),
    [
        ("Staff Nurse, Children's Ward\nLakeside Hospital, Bath", "Lakeside Hospital"),
        ("Staff Nurse, Lakeside Hospital\nBath", "Lakeside Hospital"),
        ("Data Analyst, Grupo Azul S.A.", "Grupo Azul S.A."),
        ("Data Analyst\nHart, Stone & Lee", "Hart, Stone & Lee"),
        ("Data Analyst\nHart, Inc.", "Hart, Inc."),
    ],
)
def test_the_employer_is_not_the_ward_or_the_city(header, company):
    [job] = extract_profile(f"A B\nExperience\n{header}\nJan 2020 - Present\n• Did things").jobs
    assert job.company == company


@pytest.mark.parametrize("heading", ["Work", "Career", "Positions held"])
def test_other_headings_for_work(heading):
    text = f"A B\n{heading}\n\nWarehouse Worker, Contoso, May 2019 to date"
    [job] = extract_profile(text).jobs
    assert (job.title, job.company, job.dates.is_current) == ("Warehouse Worker", "Contoso", True)


def test_dates_inside_a_bullet_do_not_create_a_job():
    section = "Data Analyst, Contoso\tJan 2020 - Present\n• Ran the 2021 - 2022 migration"
    assert len(jobs(section)) == 1


def test_unknown_job_title_is_kept_with_low_confidence():
    [job] = extract_profile("A B\nExperience\nChief Happiness Hero | Contoso | 2019 - 2020").jobs
    assert (job.title, job.confidence) == ("Chief Happiness Hero", "low")


def test_job_without_dates_is_not_invented():
    assert jobs("I have done many things over the years.") == []


# Education


@pytest.mark.parametrize(
    ("section", "degree", "field", "institution"),
    [
        ("BS in Data Science, MIT University, 2020", "BS", "Data Science", "MIT University"),
        (
            "Boston College, Boston, MA\nB.A. Economics\t2014 - 2018",
            "B.A.",
            "Economics",
            "Boston College",
        ),
        (
            "Master of Science in Physics\nUniversity of California, Berkeley\n2019",
            "Master of Science",
            "Physics",
            "University of California, Berkeley",
        ),
        ("BSc Maths, York University (Expected May 2027)", "BSc", "Maths", "York University"),
        ("Bachelor's degree, Oslo University", "Bachelor's degree", None, "Oslo University"),
        ("MBA\nLondon Business School\nGPA 3.9", "MBA", None, "London Business School"),
        ("B.B.A. in Marketing, Ohio College", "B.B.A.", "Marketing", "Ohio College"),
        (
            "Bachelor of Economics, Oslo University",
            "Bachelor of Economics",
            None,
            "Oslo University",
        ),
        (
            "Bachelor's degree in Business Administration\nOslo University",
            "Bachelor's degree",
            "Business Administration",
            "Oslo University",
        ),
        ("Politecnico di Torino\nMSc in Physics", "MSc", "Physics", "Politecnico di Torino"),
        ("Level 2 Certificate in Plumbing", "Level 2 Certificate", "Plumbing", None),
        ("High school diploma, 2015", "High school diploma", None, None),
    ],
)
def test_education_layouts(section, degree, field, institution):
    [entry] = education(section)
    assert (entry.degree, entry.field_of_study, entry.institution) == (degree, field, institution)


def test_state_abbreviation_is_not_a_degree():
    [entry] = education("Boston College, Boston, MA")
    assert entry.degree is None


def test_two_degrees_stay_separate():
    entries = education("Leeds University\nMSc Statistics\t2019\nYork University\nBSc Maths\t2018")
    assert [(e.institution, e.degree) for e in entries] == [
        ("Leeds University", "MSc"),
        ("York University", "BSc"),
    ]


def test_single_date_is_when_the_course_finished():
    [entry] = education("BSc Maths, York University, June 2018")
    assert (entry.dates.start, entry.dates.end) == (None, date(2018, 6, 1))


# Skills


@pytest.mark.parametrize(
    ("alias", "name"),
    [("js", "JavaScript"), (" K8S ", "Kubernetes"), ("Postgres", "PostgreSQL"), ("c++", "C++")],
)
def test_aliases_become_one_name(alias, name):
    assert canonical_skill(alias).name == name


def test_unknown_skill_is_not_matched_to_something_similar():
    assert canonical_skill("Javanese") is None


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Python/SQL, C++ and C#.", {"Python", "SQL", "C++", "C#"}),
        ("JavaScript developer", {"JavaScript"}),
        ("Microsoft SQL Server", {"Microsoft SQL Server"}),
        ("React Native apps", {"React Native"}),
        ("Node.js, Vue.js", {"Node.js", "Vue.js"}),
        ("Ready to go and excel at rust removal", set()),
        ("R. Smith scored a C in R&D", set()),
        ("contact me at sql@example.com", set()),
        ("No prior experience with Docker", set()),
        ("problem-solving", {"Problem Solving"}),
    ],
)
def test_skill_recognition(line, expected):
    assert names(line) == expected


def test_one_letter_languages_count_only_in_a_skill_list():
    assert names("Python, R, C, Go", in_skill_list=True) == {"Python", "R", "C", "Go"}
    assert names("Python, R, C, Go") == {"Python"}


def test_evidence_prefers_use_at_work():
    text = "A B\nSkills\nPython\nExperience\nAnalyst, Contoso\t2019 - 2020\n• Built Python tools"
    [skill] = extract_profile(text).skills
    assert skill.evidence == "Built Python tools"


def test_skills_of_referees_are_ignored():
    assert extract_profile("A B\nReferences\nJo Li, Python lead, jo@example.com").skills == []


# Contact details


@pytest.mark.parametrize(
    "name", ["Ana Silva", "JOHN SMITH", "Ludwig van der Berg", "Seán O'Brien-Łukasz", "J. R. Patel"]
)
def test_names(name):
    assert extract_profile(f"{name}\nana@example.com").full_name.value == name


@pytest.mark.parametrize("form", ["Dr.", "Prof. Dr.", "Mrs", "Mr."])
def test_forms_of_address_are_left_out(form):
    """They are not part of the name, and most of them reveal gender or marital status."""
    found = extract_profile(f"{form} Ana Silva\nana@example.com").full_name
    assert found.value == "Ana Silva"


@pytest.mark.parametrize(
    "first_line", ["Curriculum Vitae", "Data Analyst", "Machine Learning", "12 Main Street", "Ana"]
)
def test_a_first_line_that_is_not_a_name_is_not_used(first_line):
    assert extract_profile(first_line).full_name is None


def test_contact_line():
    profile = extract_profile(
        "Ana Silva | ana+jobs@mail.example.co.uk | +1 (212) 555-0188 | Remote"
    )
    assert profile.email.value == "ana+jobs@mail.example.co.uk"
    assert profile.phone.value == "+1 (212) 555-0188"
    assert profile.location.value == "Remote"


def test_a_referees_contact_details_are_not_the_candidates():
    text = "Ana Silva\n\nReferences\nJo Li, jo@example.com, +44 7700 900999"
    profile = extract_profile(text)
    assert profile.email is None
    assert profile.phone is None


def test_years_are_not_a_phone_number():
    assert extract_profile("Ana Silva\n2015 - 2019 2020 - 2021").phone is None


# Whole documents


def test_missing_information_stays_empty():
    profile = extract_profile("A short note about nothing in particular.")
    assert (profile.full_name, profile.email, profile.phone, profile.location) == (None,) * 4
    assert (profile.skills, profile.education, profile.jobs) == ([], [], [])


def test_every_detail_is_backed_by_text_in_the_document():
    for build in (samples.analyst_pdf, samples.engineer_pdf, samples.nurse_docx):
        text = parse_document(build()).text
        flat = " ".join(text.split())
        profile = extract_profile(text)
        contact = [profile.full_name, profile.email, profile.phone, profile.location]
        found = [item for item in contact if item]
        assert all(item.value in item.evidence for item in found)
        for item in (*found, *profile.skills, *profile.education, *profile.jobs):
            assert " ".join(item.evidence.split()) in flat


def test_ocr_results_are_never_marked_high_confidence():
    profile = extract_profile(samples.SCANNED, used_ocr=True)
    assert profile.email.confidence == "low"
    assert {item.confidence for item in (*profile.skills, *profile.jobs)} == {"medium"}


def test_protected_details_are_not_extracted():
    text = "Ana Silva\nAge: 29\nGender: Female\nNationality: Brazilian\nMarried"
    values = str(extract_profile(text))
    assert not any(word in values for word in ("29", "Female", "Brazilian", "Married"))


@pytest.mark.parametrize("text", ["a" * 200_000, "2020 - " * 20_000, "A, " * 50_000, "@." * 50_000])
def test_hostile_text_does_not_hang(text):
    import time

    # The time grows with the length of the text: seconds, also on a slow computer. A rule that
    # grows with its square would need many minutes. The app itself allows 120 seconds.
    started = time.perf_counter()
    extract_profile(f"Experience\n{text}\nEducation\n{text}\nSkills\n{text}")
    extract_profile(text)
    assert time.perf_counter() - started < 60


def test_samples_need_no_real_people():
    assert all("example.com" in text for text in (samples.ANALYST, samples.ENGINEER_LEFT))
    assert Path(samples.__file__).is_file()


# Layouts and wordings that are common in real resumes. The examples are invented.


@pytest.mark.parametrize(
    ("section", "title", "company"),
    [
        # The dates stand between the title and the employer.
        ("Risk Analyst\nMay 2010 to June 2011\nBluepine - Tampa, FL\n• Did things",
         "Risk Analyst", "Bluepine"),
        ("Crew Member\nMay 2010 to June 2011\nBluepine\n• Did things", "Crew Member", "Bluepine"),
        # A title with a comma or a dash in it stays whole.
        ("Vice President, Business Development 05/2010 to 06/2011\nBluepine Tampa, FL\n• Sold",
         "Vice President, Business Development", "Bluepine"),
        ("05/2010 to 06/2011\nVICE PRESIDENT - Retail\nBluepine LLC - Newark, NJ\n• Did things",
         "VICE PRESIDENT - Retail", "Bluepine LLC"),
        # The city is not part of the employer's name.
        ("Home Health Aide 05/2010 to 06/2011\nBluepine San Diego, CA\n• Did things",
         "Home Health Aide", "Bluepine"),
        ("Bluepine Foods Salt Lake City, UT May 2010 to June 2011\nReporter\n• Did things",
         "Reporter", "Bluepine Foods"),
        ("Bluepine\nSan Luis Obispo, CA\nReporter May 2010 to June 2011\n• Did things",
         "Reporter", "Bluepine"),
        ("May 2010 to June 2011\nBluepine Foods, Boise, Idaho\nPetty Officer\n• Did things",
         "Petty Officer", "Bluepine Foods"),
        # An employer may have a job word in its name.
        ("Billing Department/Front Desk 03/2001 to 05/2004\nHart Partners LLC Austin, TX\n• Sold",
         "Billing Department/Front Desk", "Hart Partners LLC"),
        # The title is not a known job word, but the place shows which line is the employer.
        ("May 2010 to June 2011\nShipping and Receiving\nBluepine - Tampa, FL\n• Did things",
         "Shipping and Receiving", "Bluepine"),
    ],
)  # fmt: skip
def test_job_layouts_of_real_resumes(section, title, company):
    assert jobs(section) == [(title, company)]


def test_a_job_with_only_a_start_date_has_no_known_length():
    text = "A B\nExperience\nBartender 10/2017\nBluepine\n• Served drinks"
    [job] = extract_profile(text).jobs
    assert (job.title, job.company) == ("Bartender", "Bluepine")
    assert (job.dates.start, job.dates.end, job.dates.is_current) == (
        date(2017, 10, 1),
        None,
        False,
    )
    assert role_months(job.dates, date(2026, 1, 1)) is None


def test_periods_inside_running_text_are_not_jobs():
    section = """Operations Officer, Bluepine\tJan 2000 - Dec 2009
managed training for all of the operational units of the base (2001 - 2003, 2005 - 2006) and
planned the yearly exercises of the whole organisation together with others (2004 - 2006)."""
    assert len(jobs(section)) == 1


@pytest.mark.parametrize(
    ("section", "degree", "institution"),
    [
        ("A.S. Degree : Business\nOslo College", "A.S. Degree", "Oslo College"),
        ("Oslo High School Columbus, OH\nH.S. Diploma", "H.S. Diploma", "Oslo High School"),
        ("M.D. : Medicine 2001\nOslo Medical School San Diego, CA", "M.D.", "Oslo Medical School"),
        ("Bachelor of Music, 2001\nOslo College, Tampa, FL, United States",
         "Bachelor of Music", "Oslo College"),
        ("BSN\nOslo University Portland, OR, USA", "BSN", "Oslo University"),
        ("Certificate : Welding 2012\nOslo Institute", "Certificate", "Oslo Institute"),
        # No word says that this is a school, but it stands beside a place below a degree.
        ("Associate of Arts\nPenn Hart - Austin, TX", "Associate of Arts", "Penn Hart"),
        ("MBA\nUniversity of Nebraska - Lincoln", "MBA", "University of Nebraska - Lincoln"),
        # The entry is repeated on one more line.
        ("Master of Science : Media\nOslo University\nMaster of Science, Media Oslo University",
         "Master of Science", "Oslo University"),
    ],
)  # fmt: skip
def test_education_of_real_resumes(section, degree, institution):
    [entry] = education(section)
    assert (entry.degree, entry.institution) == (degree, institution)


def test_an_entry_without_a_known_degree_does_not_take_the_next_one():
    entries = education(
        "Harbour Training, 2013\nHarbour Officer School\n\nBSc : Biology, 2008\nOslo College"
    )
    assert [(e.degree, e.institution) for e in entries] == [
        (None, "Harbour Officer School"),
        ("BSc", "Oslo College"),
    ]


def test_sentences_and_states_are_not_education():
    entries = education("BA, Oslo University\n\nhelped at the school book fair\nPortland, ME")
    assert [(e.degree, e.institution) for e in entries] == [("BA", "Oslo University")]


@pytest.mark.parametrize(
    ("heading", "section"),
    [
        ("Career Overview", "summary"),
        ("Core Qualifications", "skills"),
        ("Highlights", "skills"),
        ("Military Experience", "experience"),
        ("Professional Affiliations", "other"),
    ],
)
def test_headings_of_real_resumes(heading, section):
    assert split_sections(f"A B\n{heading}\nSome text").get(section) == ["Some text"]


def test_highlights_inside_a_job_belong_to_that_job():
    text = "A B\nExperience\nAnalyst, Contoso\tJan 2020 - Present\nHighlights:\n• Wrote reports"
    assert "Wrote reports" in extract_profile(text).jobs[0].description


def test_qualifications_are_degrees_only_without_an_education_section():
    assert split_sections("A B\nQualifications\nBSc").get("education") == ["BSc"]
    both = split_sections("A B\nQualifications\nTeamwork\nEducation\nBSc")
    assert (both.get("skills"), both.get("education")) == (["Teamwork"], ["BSc"])


def test_surnames_that_are_also_jobs_are_still_names():
    assert extract_profile("Alison Cook\nSummary\nHelpful").full_name.value == "Alison Cook"


@pytest.mark.parametrize("piece", ["San ", "University of A - ", "A Certificate ", "A, TX ", "of "])
@pytest.mark.parametrize("heading", ["Experience", "Education"])
def test_hostile_places_and_schools_do_not_hang(heading, piece):
    line = piece * (900 // len(piece))
    extract_profile("\n".join(["A B", heading, *[f"{line} 2019 - 2020", line, ""] * 60]))
