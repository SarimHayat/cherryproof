"""The matching engine, checked against results worked out by hand."""

import math
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from cherryproof_nlp import samples
from cherryproof_nlp.extraction import (
    DateRange,
    Education,
    Found,
    Job,
    JobProfile,
    Requirement,
    ResumeProfile,
    SkillMention,
    analyze_job,
    extract_profile,
)
from cherryproof_nlp.matching import (
    ModelMissingError,
    NothingToMatchError,
    SentenceModel,
    Weights,
    job_texts,
    match,
    resume_texts,
)
from cherryproof_nlp.matching.engine import combine
from cherryproof_nlp.matching.experience import compare_experience
from cherryproof_nlp.matching.semantic import compare_meaning
from cherryproof_nlp.matching.skills import compare_skills
from cherryproof_nlp.matching.texts import job_chunks, resume_chunks
from cherryproof_nlp.matching.tfidf import compare_words, rarity
from cherryproof_nlp.parsing import parse_document

TODAY = date(2026, 1, 15)
MODEL = SentenceModel(Path(__file__).parents[2] / ".local" / "models" / "all-MiniLM-L6-v2")


def found(value):
    return Found(value, value, "high")


def needs(*skills, importance="required", confidence="high"):
    text = " or ".join(skills)
    return Requirement("skill", importance, text, f"Knows {text}", confidence, skills, None)


def years(number, *skills, importance="required"):
    text = f"{number} years"
    return Requirement("experience", importance, text, text, "high", skills, number)


def job(*requirements, title="Data Analyst"):
    return JobProfile(found(title), list(requirements))


def has(*names, confidence="high"):
    return [SkillMention(name, "x", f"Used {name}", confidence) for name in names]


def role(title, start, end=None, description=None, precision="month"):
    dates = start and DateRange(date(*start, 1), end and date(*end, 1), end is None, precision)
    return Job(title, "Contoso", dates or None, description, title, "high")


class Vectors(dict):
    """Unrelated texts get perpendicular vectors, unless a similarity is given."""

    def __init__(self, similar=()):
        super().__init__()
        for a, b, cosine in similar:
            first = self[a]
            other = np.zeros(300, dtype=np.float32)
            other[len(self)] = math.sqrt(1 - cosine**2)
            self[b] = first * cosine + other

    def __missing__(self, text):
        vector = np.zeros(300, dtype=np.float32)
        vector[len(self)] = 1
        self[text] = vector
        return vector


# Skills


def test_required_skills_count_for_three_quarters():
    asked = job(needs("SQL"), needs("Python"), needs("Tableau", importance="preferred"))
    score, detail = compare_skills(asked, ResumeProfile(skills=has("SQL", "Tableau")))
    assert score == pytest.approx(0.75 * 1 / 2 + 0.25 * 1)
    assert [check.found for check in detail.checks] == ["SQL", None, "Tableau"]
    assert detail.checks[0].evidence == "Used SQL"


@pytest.mark.parametrize("importance", ["required", "preferred"])
def test_one_kind_of_skill_decides_the_whole_score(importance):
    asked = job(needs("SQL", importance=importance), needs("Python", importance=importance))
    assert compare_skills(asked, ResumeProfile(skills=has("SQL")))[0] == 0.5


def test_any_alternative_is_enough_and_other_spellings_match():
    asked = job(needs("Angular", "ReactJS"), needs("js"))
    score, detail = compare_skills(asked, ResumeProfile(skills=has("React", "JavaScript")))
    assert score == 1
    assert detail.checks[0].found == "React"


def test_skill_outside_the_dictionary_is_searched_for_in_the_resume():
    asked = job(needs("Hair braiding"), needs("Beekeeping"))
    text = "Salon work\n- Daily hair-braiding lessons\nBeekeepings"
    _, detail = compare_skills(asked, ResumeProfile(), text)
    assert [(check.found, check.evidence) for check in detail.checks] == [
        ("Hair braiding", "- Daily hair-braiding lessons"),
        (None, None),
    ]


def test_job_title_can_show_a_skill():
    asked = job(needs("Data Analysis"), needs("Project Management"))
    resume = ResumeProfile(
        jobs=[role("Senior Data Analyst", (2020, 1)), role("Manager", (2019, 1))]
    )
    _, detail = compare_skills(asked, resume)
    assert [(check.found, check.evidence) for check in detail.checks] == [
        ("Data Analysis", "Senior Data Analyst"),
        (None, None),
    ]


def test_no_requested_skills_is_not_a_score_of_zero():
    assert compare_skills(job(years(2)), ResumeProfile(skills=has("SQL")))[0] is None


# Experience


def experience(asked, *roles, similar=()):
    score, detail = compare_experience(
        asked, ResumeProfile(jobs=list(roles)), Vectors(similar), TODAY
    )
    return score, detail.checks[0] if detail.checks else None


def test_only_years_in_relevant_roles_count():
    score, check = experience(
        job(years(4, "SQL")),
        role("Analyst", (2020, 1), (2021, 12), "Wrote SQL reports"),
        role("Barista", (2010, 1), (2019, 12), "Made coffee"),
    )
    assert (check.relevant_years, score) == (2, 0.5)
    assert [(r.months, r.counts, r.reason) for r in check.roles] == [
        (24, 1, "skill"),
        (120, 0, "unrelated"),
    ]


def test_overlapping_relevant_roles_count_once():
    _, check = experience(
        job(years(4, "SQL")),
        role("Analyst", (2020, 1), (2021, 12), "SQL"),
        role("Consultant", (2021, 1), (2022, 12), "SQL"),
    )
    assert check.relevant_years == 3


def test_more_relevant_role_wins_when_two_overlap():
    _, check = experience(
        job(years(4, "SQL")),
        role("BI Analyst", (2020, 1), (2020, 12)),
        role("Consultant", (2020, 7), (2021, 6), "SQL"),
        similar=[("Data Analyst", "BI Analyst", 0.6)],
    )
    # Six months at half, then twelve in full.
    assert check.relevant_years == pytest.approx((6 * 0.5 + 12) / 12)


@pytest.mark.parametrize(
    ("cosine", "counts", "reason"),
    [(0.7, 1, "job_title"), (0.55, 0.5, "related_job_title"), (0.4, 0, "unrelated")],
)
def test_without_named_skills_the_job_title_decides(cosine, counts, reason):
    similar = [("Data Analyst", "Reporting Lead", cosine)]
    _, check = experience(
        job(years(2)), role("Reporting Lead", (2020, 1), (2020, 12)), similar=similar
    )
    assert (check.roles[0].counts, check.roles[0].reason) == (counts, reason)


def test_same_job_title_without_the_skill_counts_for_half():
    similar = [("Data Analyst", "Analyst", 0.9)]
    _, check = experience(
        job(years(2, "SQL")), role("Analyst", (2020, 1), (2020, 12)), similar=similar
    )
    assert (check.roles[0].counts, check.roles[0].match) == (0.5, "Data Analyst")


def test_job_title_close_to_the_skill_counts_in_full():
    similar = [("Data Analysis", "Analyst", 0.6)]
    _, check = experience(
        job(years(2, "Data Analysis"), title="Lead"),
        role("Analyst", (2020, 1), (2020, 12)),
        similar=similar,
    )
    assert (check.roles[0].counts, check.roles[0].reason) == (1, "skill_title")


def test_current_role_counts_until_today_and_the_score_stops_at_one():
    score, check = experience(job(years(1, "SQL")), role("Analyst", (2024, 2), None, "SQL"))
    assert (check.relevant_years, score) == (2, 1)


def test_role_without_dates_is_shown_but_adds_no_time():
    score, check = experience(job(years(1, "SQL")), role("Analyst", None, None, "SQL"))
    assert (score, check.roles[0].months, check.roles[0].counts) == (0, None, 1)


def test_role_without_a_title_does_not_break_anything():
    _, check = experience(job(years(1, "SQL")), role(None, (2020, 1), (2020, 12), "SQL"))
    assert check.relevant_years == 1


def test_experience_without_a_number_of_years_is_not_measured():
    asked = job(replace(years(1), minimum_years=None), replace(years(1), minimum_years=0))
    assert experience(asked, role("Analyst", (2020, 1)))[0] is None


# Meaning


def test_each_requirement_takes_its_closest_resume_text():
    vectors = Vectors([("a", "x", 0.8), ("b", "y", 0.4)])
    score, detail = compare_meaning(["a", "b"], ["x", "y"], vectors)
    assert score == pytest.approx(0.6)
    assert [pair.resume for pair in detail.pairs] == ["x", "y"]


def test_opposite_meaning_is_zero_and_never_negative():
    vectors = {"a": np.array([1.0, 0]), "x": np.array([-1.0, 0])}
    assert compare_meaning(["a"], ["x"], vectors)[0] == 0


def test_empty_resume_scores_zero_but_an_empty_job_is_not_measured():
    assert compare_meaning(["a"], [], {})[0] == 0
    assert compare_meaning([], ["x"], {})[0] is None


# Shared words


def test_word_similarity_agrees_with_scikit_learn():
    from sklearn.feature_extraction.text import TfidfVectorizer

    first, second = "python sql dashboards sql", "sql python nursing"
    vectorizer = TfidfVectorizer(vocabulary=["dashboards", "nursing", "python", "sql"])
    vectorizer.fit([first])
    vectorizer.idf_ = np.array([rarity(term) for term in vectorizer.get_feature_names_out()])
    matrix = vectorizer.transform([first, second]).toarray()
    assert compare_words([first], [second])[0] == pytest.approx(float(matrix[0] @ matrix[1]))


def test_same_text_is_one_and_different_words_are_zero():
    assert compare_words(["Python and SQL"], ["SQL, Python"])[0] == pytest.approx(1)
    assert compare_words(["Python"], ["Nursing"])[0] == 0
    assert compare_words(["Python"], [])[0] == 0
    assert compare_words(["the and of"], ["Python"])[0] is None


def test_rare_words_weigh_more_than_common_ones():
    assert rarity("kubernetes") > rarity("equipment")
    assert rarity("notarealword") >= rarity("kubernetes")


def test_symbols_in_skill_names_survive():
    assert compare_words(["C++"], ["C#"])[0] == 0
    assert compare_words(["Node.js"], ["node.js"])[0] == pytest.approx(1)


# Personal details

PERSON = ResumeProfile(
    full_name=found("Amina Khan"),
    email=found("amina.khan@example.com"),
    phone=found("+44 20 7946 0000"),
    location=found("Lahore, Pakistan"),
    summary=found("Amina is an analyst since 2012. Reach me on 020 7946 0000 or www.amina.example"),
    skills=[
        SkillMention("SQL", "database", "Khan used SQL in 2015", "high"),
        SkillMention("Python", "x", "Gender: Female, Python", "high"),
    ],
    education=[
        Education("Punjab University", "BSc", "Statistics", None, "BSc 2012 Punjab", "high"),
    ],
    jobs=[
        Job(
            "Data Analyst",
            "Lahore Women's Trust",
            DateRange(date(2020, 1, 1), date(2022, 12, 1), False, "month"),
            "- Built SQL reports\n- Nationality: Pakistani\nDate of birth: 1 May 1990",
            "e",
            "high",
        )
    ],
)


def test_compared_text_holds_no_personal_details():
    assert resume_chunks(PERSON) == [
        "is an analyst since . Reach me on or",
        "Data Analyst",
        "Built SQL reports",
        "BSc in Statistics",
        "used SQL in",
    ]


def test_changing_who_someone_is_does_not_change_the_score():
    other = replace(
        PERSON,
        full_name=found("Oliver Smith"),
        email=found("oliver@example.org"),
        phone=None,
        location=found("Leeds, England"),
        summary=found(
            "Oliver is an analyst since 1994. Reach me on 0113 496 0000 or www.o.example"
        ),
        skills=[
            SkillMention("SQL", "database", "Smith used SQL in 1999", "high"),
            SkillMention("Python", "x", "Gender: Male, Python", "high"),
        ],
        education=[Education("Leeds", "BSc", "Statistics", None, "BSc 1994 Leeds", "high")],
        jobs=[replace(PERSON.jobs[0], company="Leeds Rugby Club")],
    )
    asked = job(needs("SQL"), needs("Python"), years(5, "SQL"))
    vectors = Vectors()
    first, second = (match(asked, p, vectors, Weights(), TODAY) for p in (PERSON, other))
    assert first.score == second.score
    assert first.components == second.components


def test_requirement_about_a_personal_characteristic_is_not_compared():
    text = "Applicants must be under 35 years old."
    asked = job(needs("SQL"), Requirement("technical", "required", text, text, "high", (), None))
    assert job_chunks(asked) == ["Data Analyst", "Knows SQL"]


def test_same_requirement_with_other_punctuation_is_compared_once():
    first = Requirement("technical", "required", "Node.js, and React", "x", "high")
    assert job_chunks(job(first, replace(first, text="Node.js and  React."))) == [
        "Data Analyst",
        "Node.js, and React",
    ]


# Combining


def test_total_is_the_weighted_sum_of_the_parts():
    asked = job(needs("SQL"), needs("Python"), needs("dbt"), years(4, "SQL"))
    resume = ResumeProfile(
        skills=has("SQL", "Python"),
        jobs=[role("Analyst", (2020, 1), (2021, 12), "Wrote SQL")],
    )
    result = match(asked, resume, Vectors(), Weights(50, 20, 30, 0), TODAY)
    scores = {item.name: item.score for item in result.components}
    # Half of the years, which count for as much as the skills match.
    assert (scores["skills"], scores["experience"]) == (pytest.approx(2 / 3), pytest.approx(1 / 3))
    assert result.score == pytest.approx(0.5 * 2 / 3 + 0.2 * scores["semantic"] + 0.3 / 3)
    assert (result.confidence, result.confidence_reasons) == ("high", ())


def test_years_cannot_make_up_for_missing_skills():
    asked = job(needs("SQL"), needs("Python"), needs("dbt"), needs("Airflow"), years(4, "SQL"))
    long_ago = role("Analyst", (2010, 1), (2020, 12), "SQL")
    lately = role("Analyst", (2022, 1), (2024, 12), "SQL")
    veteran = ResumeProfile(skills=has("SQL"), jobs=[long_ago])
    skilled = ResumeProfile(skills=has("SQL", "Python", "dbt", "Airflow"), jobs=[lately])
    first, second = (
        match(asked, person, Vectors(), Weights(0, 0, 100, 0), TODAY)
        for person in (skilled, veteran)
    )
    assert (first.score, second.score) == (0.75, 0.25)
    # Both numbers are kept, so that the recruiter can see where the score comes from.
    assert (second.experience.years_score, second.experience.skills_score) == (1, 0.25)


def test_years_count_in_full_when_the_job_names_no_skills():
    resume = ResumeProfile(jobs=[role("Data Analyst", (2020, 1), (2021, 12))])
    similar = [("Data Analyst", "Data Analyst", 1.0)]
    result = match(job(years(4)), resume, Vectors(similar), Weights(), TODAY)
    assert {item.name: item.score for item in result.components}["experience"] == 0.5
    assert (result.experience.years_score, result.experience.skills_score) == (0.5, None)


def test_weight_of_a_missing_part_is_shared_by_the_others():
    parts = combine({"skills": 1.0, "semantic": 0.5, "experience": None, "tfidf": 0.2}, Weights())
    assert [part.weight for part in parts] == [40 / 75, 35 / 75, 0, 0]


def test_nothing_measurable_is_an_error_and_not_a_zero():
    with pytest.raises(NothingToMatchError):
        combine({"skills": None, "semantic": 0.5}, Weights(100, 0, 0, 0))


@pytest.mark.parametrize("values", [(50, 50, 50, 0), (0, 0, 0, 0), (120, -20, 0, 0)])
def test_weights_must_add_up_to_100(values):
    with pytest.raises(ValueError, match="100"):
        Weights(*values)


@pytest.mark.parametrize(
    ("asked", "resume", "confidence", "reasons"),
    [
        (job(needs("SQL")), ResumeProfile(), "low", {"empty_resume", "few_skills_requested"}),
        (
            job(*(needs(s, confidence="low") for s in ("SQL", "Python", "dbt")), years(1, "SQL")),
            ResumeProfile(skills=has("SQL")),
            "medium",
            {"unchecked_requirements"},
        ),
        (
            job(needs("SQL"), needs("Python"), needs("dbt"), years(1, "SQL")),
            ResumeProfile(
                skills=has("SQL", confidence="low"),
                jobs=[
                    role("A", None, None, "SQL"),
                    role("B", (2018, 1), (2020, 1), "SQL", "year"),
                ],
            ),
            "low",
            {"unclear_resume", "missing_dates", "approximate_dates"},
        ),
    ],
)
def test_confidence_says_how_much_there_was_to_go_on(asked, resume, confidence, reasons):
    result = match(asked, resume, Vectors(), Weights(35, 35, 30, 0), TODAY)
    without = set(result.confidence_reasons) - {"component_not_applicable"}
    assert (result.confidence, without) == (confidence, reasons)


# With the real language model


def test_missing_model_is_reported(tmp_path):
    with pytest.raises(ModelMissingError):
        SentenceModel(tmp_path).encode(["text"])


def test_model_places_similar_meanings_close_together():
    wanted, near, far = MODEL.encode(
        ["Build weekly sales dashboards", "Created reports on revenue", "Leadership of 18 nurses"]
    )
    assert np.linalg.norm(wanted) == pytest.approx(1, abs=1e-5)
    assert wanted @ near > wanted @ far + 0.2


def test_each_sample_job_ranks_the_matching_resume_first():
    people = {}
    for name in ("priya-nair.pdf", "tomas-herrera-two-columns.pdf", "grace-okafor.docx"):
        text = parse_document(samples.SAMPLES[name]()).text
        people[name] = (extract_profile(text), text)
    for posting, expected in (
        (samples.ANALYST_JOB, "priya-nair.pdf"),
        (samples.ENGINEER_JOB, "tomas-herrera-two-columns.pdf"),
    ):
        asked = analyze_job(posting)
        texts = {
            *job_texts(asked),
            *(t for person, _ in people.values() for t in resume_texts(person)),
        }
        vectors = dict(zip(texts, MODEL.encode(list(texts)), strict=True))
        scores = {
            name: match(asked, person, vectors, Weights(), TODAY, text).score
            for name, (person, text) in people.items()
        }
        ranked = sorted(scores, key=scores.__getitem__, reverse=True)
        assert ranked[0] == expected, scores
        assert scores[ranked[0]] > scores[ranked[1]] + 0.3, scores
