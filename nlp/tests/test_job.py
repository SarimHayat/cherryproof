import time

import pytest
from cherryproof_nlp import samples
from cherryproof_nlp.extraction import analyze_job, protected_lines


def skills(text: str) -> dict[str, str]:
    """{"React or Vue.js": "required"}"""
    return {r.text: r.importance for r in analyze_job(text).requirements if r.kind == "skill"}


def required(line: str) -> dict[str, str]:
    return skills(f"Requirements\n- {line}")


def of_kind(text: str, kind: str):
    return [r for r in analyze_job(text).requirements if r.kind == kind]


# Whole descriptions


def test_job_with_sections():
    job = analyze_job(samples.ANALYST_JOB)
    assert (job.title.value, job.title.confidence) == ("Data Analyst", "high")
    assert skills(samples.ANALYST_JOB) == {
        "Power BI": "preferred",  # only mentioned as part of the work
        "Data Analysis": "required",
        "SQL": "required",
        "Python": "required",
        "Statistics": "required",
        "Communication": "required",
        "Tableau or Looker": "preferred",
        "dbt": "preferred",
    }
    [experience] = of_kind(samples.ANALYST_JOB, "experience")
    assert (experience.minimum_years, experience.skills) == (3, ("Data Analysis",))
    [education] = of_kind(samples.ANALYST_JOB, "education")
    assert education.text == "Bachelor's degree in Statistics, Economics or a related field"
    assert [r.text for r in of_kind(samples.ANALYST_JOB, "responsibility")] == [
        "Build weekly sales dashboards in Power BI",
        "Explain results to store managers",
    ]


def test_job_written_as_sentences():
    job = analyze_job(samples.ENGINEER_JOB)
    assert job.title.value == "Full-Stack Developer"
    assert skills(samples.ENGINEER_JOB) == {
        "React or Vue.js": "required",
        "Node.js": "required",
        "TypeScript": "preferred",
        "Docker": "preferred",
        "AWS": "preferred",
        "PostgreSQL": "preferred",
    }
    [experience] = of_kind(samples.ENGINEER_JOB, "experience")
    assert (experience.minimum_years, experience.skills) == (2, ("React", "Vue.js"))
    assert protected_lines(samples.ENGINEER_JOB) == ["Applicants must be under 35 years old."]


def test_every_requirement_quotes_the_description():
    for text in samples.SAMPLE_JOBS.values():
        flat = " ".join(text.replace("- ", "").split())
        for requirement in analyze_job(text).requirements:
            assert " ".join(requirement.evidence.split()) in flat


def test_nothing_is_invented():
    job = analyze_job("We are a friendly bakery on the high street.")
    assert (job.title, job.requirements) == (None, [])
    assert analyze_job("") == analyze_job("  \n ")


# Titles


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("Senior Data Engineer\n\nAbout us\n...", "Senior Data Engineer"),
        ("Senior Data Engineer (m/f/d) - Berlin", "Senior Data Engineer"),
        ("Position: Ward Manager\nLocation: Leeds", "Ward Manager"),
        ("We're hiring: Product Designer", "Product Designer"),
        ("Acme Ltd | Payroll Officer | Full-time", "Payroll Officer"),
        ("Acme is looking for a passionate Backend Engineer to join us.", "Backend Engineer"),
        ("We are seeking an Office Manager with five years of experience.", "Office Manager"),
        ("Our client seeks a Marketing Manager to lead campaigns.", "Marketing Manager"),
        ("We are looking for someone who loves numbers.", None),
        ("About us\nWe sell bread.", None),
    ],
)
def test_title(text, title):
    found = analyze_job(text).title
    assert (found and found.value) == title


# Required or preferred


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Python and SQL", {"Python": "required", "SQL": "required"}),
        ("Python, SQL, and Docker", dict.fromkeys(["Python", "SQL", "Docker"], "required")),
        ("Python (Docker is a plus)", {"Python": "required", "Docker": "preferred"}),
        ("Python (required), Docker (preferred)", {"Python": "required", "Docker": "preferred"}),
        ("Python required; Docker is a plus", {"Python": "required", "Docker": "preferred"}),
        ("Python is required, Docker is a plus", {"Python": "required", "Docker": "preferred"}),
        ("Docker, Kubernetes and AWS are a plus",
         dict.fromkeys(["Docker", "Kubernetes", "AWS"], "preferred")),
        ("Cloud experience, ideally AWS", {"AWS": "preferred"}),
        ("Strong Python skills, preferably with Django",
         {"Python": "required", "Django": "preferred"}),
        ("Kubernetes experience is not required", {}),
        ("No prior experience with Salesforce required", {}),
        ("Knowledge of Jira is not essential but would be an advantage", {"Jira": "preferred"}),
    ],
)  # fmt: skip
def test_importance(line, expected):
    assert required(line) == expected


@pytest.mark.parametrize(
    "heading",
    ["Nice to have", "Preferred Qualifications:", "Bonus points", "Good to haves", "Desirable",
     "**Nice-to-have**", "Preferred skills & experience", "Bonus points if you have",
     "It would help if you know", "Helps if you have used"],
)  # fmt: skip
def test_preferred_headings(heading):
    text = f"Requirements\n- Python\n\n{heading}\n- Docker\n- Must have Git"
    assert skills(text) == {"Python": "required", "Docker": "preferred", "Git": "required"}


@pytest.mark.parametrize(
    "heading",
    ["Requirements", "What you’ll need", "Skills & Experience", "Who you are", "Must-haves:",
     "Minimum Qualifications", "What we're looking for", "Key skills", "About you",
     "Required Skills and Qualifications", "REQUIREMENTS:", "Technical requirements",
     "Essential criteria", "**You might be a fit if you**", "## Requirements", "You have",
     "What you bring", "You bring", "Your profile", "Essential", "What we expect from you"],
)  # fmt: skip
def test_required_headings(heading):
    assert skills(f"Nurse\n\n{heading}\n- Python") == {"Python": "required"}


@pytest.mark.parametrize(
    "heading", ["Benefits", "About us", "What we offer", "Perks & benefits", "How to apply",
                "Why you'll love it here", "Our promise:"]
)  # fmt: skip
def test_company_information_is_not_a_requirement(heading):
    text = f"Requirements\n- Python\n\n{heading}\n- Free lunch every Friday\n- Yoga"
    assert [r.text for r in analyze_job(text).requirements] == ["Python"]


def test_skills_mentioned_in_passing_are_only_suggested():
    [python, sql] = of_kind("Requirements\n- Python\n\nResponsibilities\n- Write SQL", "skill")
    assert (python.importance, python.confidence) == ("required", "high")
    assert (sql.importance, sql.confidence) == ("preferred", "low")


def test_the_stronger_mention_wins():
    text = "Responsibilities\n- Write SQL reports\n\nNice to have\n- SQL\n\nRequirements\n- SQL"
    assert skills(text) == {"SQL": "required"}


def test_inline_headings():
    text = "Skills: Python, R, SQL\nNice to have: Docker\nLocation: Leeds"
    assert skills(text) == {
        "Python": "required",
        "R": "required",
        "SQL": "required",
        "Docker": "preferred",
    }


# Alternatives


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("React or Vue", ["React or Vue.js"]),
        ("Python, Java or C++", ["Python or Java or C++"]),
        ("SQL and Python or R", ["SQL", "Python or R"]),
        ("Cloud platforms such as AWS, Azure and GCP",
         ["AWS or Microsoft Azure or Google Cloud"]),
        ("One of: Tableau, Looker", ["Tableau or Looker"]),
        ("React/Vue", ["React or Vue.js"]),
        ("HTML/CSS", ["HTML", "CSS"]),
        ("CI/CD", ["CI/CD"]),
        ("AWS (or Azure)", ["AWS or Microsoft Azure"]),
        ("Python and/or R", ["Python or R"]),
        ("Experience with R", ["R"]),
        ("Grade C in mathematics", []),
        ("Go the extra mile", []),
        ("JS and JavaScript", ["JavaScript"]),
    ],
)  # fmt: skip
def test_alternatives(line, expected):
    assert list(required(line)) == expected


def test_alternatives_are_dropped_when_one_is_needed_anyway():
    assert skills("Requirements\n- React or Vue\n- React") == {"React": "required"}
    text = "Requirements\n- React or Vue\n\nResponsibilities\n- Build React pages"
    assert skills(text) == {"React or Vue.js": "required"}


def test_a_slash_is_only_a_guess():
    [requirement] = of_kind("Requirements\n- React/Vue", "skill")
    assert requirement.confidence == "low"


# Experience


@pytest.mark.parametrize(
    ("line", "years"),
    [
        ("3+ years of experience", 3),
        ("3-5 years' experience in sales", 3),
        ("3 to 5 years of nursing", 3),
        ("Minimum of five years in a similar role", 5),
        ("At least 2 yrs experience", 2),
        ("three (3) years of experience", 3),
        ("1.5 years of experience", 1.5),
        ("Two or more years of experience", 2),
        ("10+ years’ experience", 10),
    ],
)
def test_minimum_years(line, years):
    [experience] = of_kind(f"Requirements\n- {line}", "experience")
    assert experience.minimum_years == years


@pytest.mark.parametrize(
    "text",
    [
        "Acme has over 20 years of experience in retail.",
        "We have 10 years of experience building software.",
        "This is a 2 year fixed-term contract.",
        "Requirements\n- Must be at least 18 years old",
    ],
)
def test_years_that_are_not_experience(text):
    assert of_kind(text, "experience") == []


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("5 years of Python; 2 years of SQL", [(5, ("Python",)), (2, ("SQL",))]),
        ("4+ years in industry, including 2+ years with Python", [(4, ()), (2, ("Python",))]),
        ("Python: 3 years", [(3, ("Python",))]),
        ("SQL (at least 2 years)", [(2, ("SQL",))]),
        ("Excellent SEO skills and a minimum of five years in a similar role", [(5, ())]),
    ],
)
def test_years_belong_to_their_own_skill(line, expected):
    found = of_kind(f"Requirements\n- {line}", "experience")
    assert [(r.minimum_years, r.skills) for r in found] == expected


def test_years_in_a_sentence():
    [experience] = of_kind("Python developer with 3+ years of experience in Django.", "experience")
    assert (experience.minimum_years, experience.skills) == (3, ("Django",))


def test_text_after_the_list_is_not_a_requirement():
    text = "Requirements\n1. Python\n2. A driving licence\n\nInterested? Send us your CV today."
    assert [r.text for r in analyze_job(text).requirements] == ["Python", "A driving licence"]


# Education and everything else


@pytest.mark.parametrize(
    "line",
    ["Bachelor's degree in Nursing", "BSc or MSc in Physics", "Degree in Law", "PhD preferred",
     "Master of Science", "University degree", "High school diploma"],
)  # fmt: skip
def test_education(line):
    assert len(of_kind(f"Requirements\n- {line}", "education")) == 1


@pytest.mark.parametrize(
    "line",
    ["A high degree of autonomy", "MS Office", "Scrum Master", "Sales associates",
     "Master data management"],
)  # fmt: skip
def test_not_education(line):
    assert of_kind(f"Requirements\n- {line}", "education") == []


def test_requirements_that_are_not_understood_are_kept():
    text = "Requirements\n- A full driving licence\n- Shift work is not required"
    [other] = analyze_job(text).requirements
    assert (other.kind, other.text) == ("technical", "A full driving licence")
    assert (other.importance, other.confidence) == ("required", "medium")


# Personal characteristics


@pytest.mark.parametrize(
    "line",
    [
        "Must be under 35 years old",
        "Age: 25-35",
        "Aged between 20 and 30",
        "Female candidates only",
        "Male applicants preferred",
        "Young professionals wanted",
        "Must be a US citizen",
        "Native English speaker",
        "Attach a recent photo to your resume",
        "Unmarried candidates preferred",
        "Christian candidates only",
    ],
)
def test_personal_characteristics_are_left_out(line):
    text = f"Requirements\n- {line}\n- Python"
    assert protected_lines(text) == [line]
    assert protected_lines(f"1. {line}") == [line]
    assert [r.text for r in analyze_job(text).requirements] == ["Python"]


@pytest.mark.parametrize(
    "line",
    [
        "We welcome applicants regardless of age, gender or nationality.",
        "Equal opportunity employer: all candidates considered whatever their religion or gender.",
        "5 years of experience in women's health",
        "Experience editing photos",
        "Fluent English",
        "Manage a young product",
        "Page layout and average handling of 12 cases",
    ],
)
def test_fair_wording_is_not_flagged(line):
    assert protected_lines(line) == []


def test_evidence_is_one_sentence_even_when_it_was_wrapped():
    text = (
        "Our small team in Leeds is growing quickly this year. You will need solid experience\n"
        "with Python for this. We have a garden."
    )
    [requirement] = analyze_job(text).requirements
    assert requirement.evidence == "You will need solid experience with Python for this."


# Robustness


@pytest.mark.parametrize(
    "text",
    [
        "a" * 200_000,
        "Python or " * 20_000,
        "Python, " * 20_000,
        "3 years " * 20_000,
        "Requirements\n" + "- Python or R / SQL and Go, ideally\n" * 5_000,
        "looking for a " * 15_000,
        "Requirements and " * 12_000,
        "key " * 14 + "x\n" * 5_000,
        "(m/" * 60_000,
        "young and " * 20_000,
        "male " * 40_000,
        ("word " * 14 + "\n") * 5_000,
    ],
    ids=range(12),
)
def test_hostile_text_is_read_quickly(text):
    # Seconds at most, also on a slow computer. A rule that grows with the square needs minutes.
    start = time.perf_counter()
    analyze_job(text)
    protected_lines(text)
    assert time.perf_counter() - start < 30
