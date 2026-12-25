import pytest
from cherryproof_nlp.questions import INTENTS, search_form, understand

JOBS = {"j1": "Data Analyst", "j2": "Senior Staff Nurse", "j3": "Python Developer"}
PEOPLE = {
    "priya": "Priya Nair",
    "daniel": "Daniel Osei",
    "ann": "Ann-Marie O'Neill",
    "li": "Li Wei",
    "sam1": "Sam Jones",
    "sam2": "Sam Carter",
    "will": "Will Young",
    "twin1": "Maria Garcia",
    "twin2": "maria garcia",
    "none": "",
}


def ask(question: str):
    return understand(question, JOBS, PEOPLE, known_skills=["Beekeeping"])


# The questions from the project brief


def test_find_candidates_with_skills():
    found = ask("Find candidates with Python and SQL")
    assert (found.intent, found.skills, found.any_skill) == ("find", ("Python", "SQL"), False)
    assert (found.words, found.ignored, found.jobs, found.people) == ((), (), (), ())


def test_compare_candidates_for_a_job():
    found = ask("Compare candidates for the Data Analyst job")
    assert (found.intent, found.jobs, found.people) == ("compare", ("j1",), ())


def test_summarize_experience():
    found = ask("Summarize Priya's relevant experience for Data Analyst")
    assert (found.intent, found.people, found.jobs) == ("summarize", ("priya",), ("j1",))


def test_commonly_missing_skills():
    assert ask("Which required skills are commonly missing?").intent == "missing"
    found = ask("Identify commonly missing required skills for the Data Analyst role")
    assert (found.intent, found.jobs) == ("missing", ("j1",))


def test_explain_a_score():
    found = ask("Explain how the matching score of Daniel Osei was calculated for Data Analyst")
    assert (found.intent, found.people, found.jobs) == ("explain", ("daniel",), ("j1",))
    assert ask("How are scores calculated?").intent == "explain"


# Intents


@pytest.mark.parametrize(
    ("question", "intent"),
    [
        ("who knows docker?", "find"),
        ("How many candidates have SQL?", "find"),
        ("I need somebody who can use Power BI", "find"),
        ("Show me everyone", "find"),
        ("Does Priya know SQL?", "check"),
        ("Has Daniel used Jira", "check"),
        ("Priya vs Daniel", "compare"),
        ("What is the difference between Priya and Daniel for Data Analyst?", "compare"),
        ("Compare Priya and Daniel on SQL", "compare"),
        ("Who fits best for Data Analyst?", "rank"),
        ("Top candidates for the Data Analyst position", "rank"),
        ("Tell me about Priya", "summarize"),
        ("Priya Nair", "summarize"),
        ("Why did Priya get this score?", "explain"),
        ("Why is Priya ranked first for Data Analyst?", "explain"),
        ("What is Priya missing for Data Analyst?", "missing"),
        ("Which skills are hardest to find?", "missing"),
        ("What are the most common skills?", "common_skills"),
        ("What are the most common missing skills?", "missing"),
        ("What is the weather like?", "unknown"),
        ("How many jobs do I have?", "jobs"),
        ("List my open jobs", "jobs"),
        ("Which people fit all jobs?", "rank"),
        ("Hello", "unknown"),
        ("", "unknown"),
        ("???", "unknown"),
    ],
)
def test_intent(question, intent):
    assert ask(question).intent == intent


# Skills


@pytest.mark.parametrize(
    ("question", "skills"),
    [
        ("Who knows js and k8s", ("JavaScript", "Kubernetes")),
        ("Candidates with excel, sql and r", ("Microsoft Excel", "SQL", "R")),
        ("Who knows go?", ("Go",)),
        ("Who should go first?", ()),
        ("Anyone with beekeeping?", ("Beekeeping",)),
        ("Who has SQL and sql?", ("SQL",)),
    ],
)
def test_skills(question, skills):
    assert ask(question).skills == skills


def test_or_is_not_and():
    assert ask("Find candidates with Python or Java").any_skill
    assert not ask("Find candidates with Python").any_skill
    assert not ask("Find candidates with Python, SQL and Java").any_skill


def test_asking_who_lacks_a_skill_is_not_a_search_for_that_skill():
    for question in (
        "Who is missing SQL?",
        "Find candidates without Python",
        "Which candidates don't know SQL?",
        "people who lack SQL",
    ):
        assert ask(question).without, question
    assert not ask("What is Priya missing? Does she know SQL?").without
    assert not ask("Find candidates with SQL").without


# Years


@pytest.mark.parametrize(
    ("question", "years"),
    [
        ("Candidates with 5+ years of experience", (5, None)),
        ("Candidates with at least five years", (5, None)),
        ("Who has more than 3 years experience", (3, None)),
        ("Who has 2 or more years", (2, None)),
        ("Candidates with under 2 years of experience", (None, 2)),
        ("Candidates with less than two years", (None, 2)),
        ("Between 2 and 5 years of experience", (2, 5)),
        ("2-5 years of SQL", (2, 5)),
        ("Who worked in 2019?", (None, None)),
    ],
)
def test_years(question, years):
    found = ask(question)
    assert (found.min_years, found.under_years) == years
    assert found.intent == "find"


# People


def test_a_first_name_is_enough_when_nobody_else_has_it():
    assert ask("tell me about priya").people == ("priya",)
    assert ask("tell me about wei").people == ("li",)


def test_a_shared_name_is_unclear():
    found = ask("Tell me about Sam")
    assert (found.people, found.unclear_people) == ((), (("sam1", "sam2"),))
    assert ask("Tell me about Sam Carter").people == ("sam2",)
    assert ask("Tell me about Maria Garcia").unclear_people == (("twin1", "twin2"),)


def test_names_with_punctuation():
    assert ask("Summarize Ann-Marie O’Neill").people == ("ann",)
    assert ask("Summarize Ann-Marie O'Neill's experience").people == ("ann",)


def test_a_missing_middle_name_does_not_matter():
    found = understand(
        "Compare Priya Nair and Sam Lee", {}, {"a": "Priya Anita Nair", "b": "Sam Lee"}
    )
    assert (found.people, found.unclear_people) == (("b", "a"), ())
    shared = {"a": "Priya Anita Nair", "b": "Priya Shah", "c": "Raj Nair"}
    found = understand("Tell me about Priya Nair", {}, shared)
    assert (found.people, found.unclear_people) == (("a",), ())


def test_ordinary_words_are_not_names():
    assert ask("Who will fit best for Data Analyst?").people == ()
    assert ask("Tell me about Will").people == ("will",)
    assert understand("grace vs li", {}, {"g": "Grace Okafor", "l": "Li Wei"}).people == ("g", "l")


def test_nothing_is_left_of_a_name():
    assert ask("What are Priya's skills?").ignored == ()


def test_earlier_people():
    assert ask("Compare them").earlier_people
    assert ask("Which of these know SQL?").earlier_people
    assert not ask("Which candidates know SQL?").earlier_people


# Jobs


def test_a_part_of_the_title_is_enough_with_a_hint():
    assert ask("Who fits best for the nurse role?").jobs == ("j2",)
    assert ask("Best candidates for staff nurse").jobs == ("j2",)


def test_two_jobs_with_the_same_title_are_both_returned():
    jobs = {"a": "Data Analyst", "b": "Data analyst", "c": "Nurse"}
    assert understand("Best candidates for Data Analyst", jobs, {}).jobs == ("a", "b")


def test_finding_analysts_is_about_people_and_applicants_is_about_a_job():
    found = ask("Find data analysts")
    assert (found.jobs, found.words) == ((), ("data", "analysts"))
    found = ask("Who applied for Data Analyst?")
    assert (found.intent, found.jobs, found.applicants) == ("find", ("j1",), True)
    assert ask("List Data Analyst applicants").jobs == ("j1",)


def test_a_skill_is_not_a_job():
    found = ask("Find candidates who are good at Python")
    assert (found.skills, found.jobs) == (("Python",), ())


def test_hyphens_do_not_matter():
    jobs = {"a": "Full-Stack Developer"}
    assert understand("Best people for the full stack developer job", jobs, {}).jobs == ("a",)


def test_the_most_experienced():
    assert ask("Which candidates have the most experience?").most_experience
    assert not ask("Which candidates have experience?").most_experience


# Other words


@pytest.mark.parametrize(
    ("question", "words", "skills"),
    [
        ("Find nurses", ("nurses",), ()),
        ("Find senior nurses with SQL in London", ("senior", "nurses", "London"), ("SQL",)),
        ("Candidates in New York with Python", ("New", "York"), ("Python",)),
        ("Who worked at Contoso?", ("Contoso",), ()),
        ("Give me a list of people in Leeds", ("Leeds",), ()),
        ("Find Python developers", ("developers",), ("Python",)),
        ("Which people could be good with SQL?", (), ("SQL",)),
        ("Who has experience in SQL?", (), ("SQL",)),
    ],
)
def test_words_to_search_for(question, words, skills):
    found = ask(question)
    assert (found.words, found.skills) == (words, skills)
    assert found.ignored == ()


def test_words_that_are_not_understood_are_reported():
    assert ask("Find candidates with juggling and SQL").ignored == ("juggling",)
    assert ask("Summarize Bob Smith").ignored == ("Bob", "Smith")


def test_search_form_fits_singular_and_plural():
    for one, many in (("nurse", "nurses"), ("secretary", "secretaries"), ("boss", "boss")):
        assert search_form(many) in one
    assert search_form("gas") == "gas"


def test_requests_to_change_something_are_noticed():
    for question in ("Delete all candidates", "Please send Priya an email", "Hire Priya"):
        assert ask(question).change, question
    for question in ("Who can create reports?", "Find candidates with SQL"):
        assert not ask(question).change, question


# Personal characteristics


@pytest.mark.parametrize(
    "question",
    [
        "Find young candidates",
        "Which candidates are women?",
        "Show me female developers with Python",
        "List Muslim applicants",
        "What nationality is Priya?",
        "candidates under 30 years old",
        "Who is married?",
    ],
)
def test_personal_characteristics_are_noticed(question):
    assert ask(question).personal


@pytest.mark.parametrize(
    "question",
    ["Tell me about Will Young", "Who manages people?", "Candidates with SQL", "Who has 5 years?"],
)
def test_ordinary_questions_are_not_personal(question):
    assert not ask(question).personal


# Anything can be typed


@pytest.mark.parametrize(
    "question",
    [
        "\0\0",
        "S P J Y",
        "(((",
        "a" * 500,
        "🙂 SQL 🙂",
        "İstanbul Priya Nair",
        "compare " * 60,
        "' OR 1=1 --",
    ],
)
def test_strange_questions_do_not_break_it(question):
    assert ask(question).intent in INTENTS


# What happens after the scores is not looked up, so it must not look like another question


@pytest.mark.parametrize(
    "question",
    [
        "Who has an interview this week?",
        "When is Priya's interview?",
        "Which candidates should I follow up with?",
        "Who is on the shortlist for Data Analyst?",
        "Compare the shortlisted candidates for Data Analyst",
        "What stage is Priya in?",
        "What is Priya's stage?",
        "Who has been contacted?",
        "Who did we hire or who was hired?",
        "Who got an offer?",
        "Show my notes about Daniel Osei",
        "Who is the best on the shortlist?",
    ],
)
def test_questions_about_the_hiring_board_are_noticed(question):
    assert ask(question).intent == "hiring"


@pytest.mark.parametrize(
    ("question", "intent"),
    [
        ("Who are the best candidates to interview for Data Analyst?", "rank"),
        ("Find candidates with interviewing experience", "find"),
        ("Who has done user interviews?", "find"),
        ("Find stage managers", "find"),
        ("Tell me about Priya", "summarize"),
    ],
)
def test_ordinary_questions_are_not_about_the_hiring_board(question, intent):
    assert ask(question).intent == intent
