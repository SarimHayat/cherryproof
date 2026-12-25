"""How details that a trained model marks end up in a profile. No model is needed here."""
# ruff: noqa: S311 (the choices have to be the same every time, not secret)

import importlib.util
import random
import sys
from pathlib import Path

import numpy as np
import pytest
from cherryproof_nlp.evaluation.marking import find, mark_education, mark_jobs
from cherryproof_nlp.evaluation.public_resumes import COMPANIES, PLACES, choose
from cherryproof_nlp.evaluation.restyle import (
    EDUCATION_LAYOUTS,
    JOB_LAYOUTS,
    UNSEEN_EDUCATION_LAYOUTS,
    UNSEEN_JOB_LAYOUTS,
    restyle,
)
from cherryproof_nlp.extraction import NeuralTagger, extract_profile
from cherryproof_nlp.extraction.classic import clues
from cherryproof_nlp.extraction.education import education_pieces
from cherryproof_nlp.extraction.experience import job_pieces
from cherryproof_nlp.extraction.tagging import (
    LABELS,
    Piece,
    Span,
    to_labels,
    to_spans,
    value,
    words,
)

RESUME = """Experience

Growth Ninja
January 2019 to March 2021
Alder & Finch - Austin, TX
• Ran campaigns

Wizard of Light
April 2016 to December 2018
Bluepine
• Lit the stage

Education

Licence of Beekeeping, 2015
The Hive
"""


class Marks:
    """Marks the given texts wherever they stand, like a perfect model would."""

    def __init__(self, certainty=1.0, **answers):
        self.certainty = certainty
        self.answers = answers

    def tag(self, texts):
        return [
            sorted(
                (
                    Span(start, end, field, self.certainty)
                    for field, wanted in self.answers.items()
                    for answer in wanted
                    for start, end in find(text, answer)
                ),
                key=lambda span: span.start,
            )
            for text in texts
        ]


def test_labels_and_spans_are_each_others_reverse():
    text = "Data Analyst\nAcme, Inc\tBA BSc"
    spans = [Span(0, 12, "title"), Span(13, 22, "company"), Span(23, 25, "degree")]
    spans.append(Span(26, 29, "degree"))
    places = words(text)
    labels = to_labels(places, spans)
    assert labels[:3] == ["B-title", "I-title", "O"]
    chances = np.array([[float(label == name) for name in LABELS] for label in labels])
    assert to_spans(places, chances) == spans


def chances_of(*words_and_chances, field="title"):
    """How likely each word belongs to the detail. The first one is its likely start."""
    rows = np.zeros((len(words_and_chances), len(LABELS)))
    for index, chance in enumerate(words_and_chances):
        rows[index, LABELS.index(f"{'I' if index else 'B'}-{field}")] = chance
        rows[index, 0] = 1 - chance
    return rows


def test_an_unusual_word_does_not_cut_a_detail_in_two():
    text = "Head of Green Schools"
    (span,) = to_spans(words(text), chances_of(0.99, 0.99, 0.3, 0.99))
    assert text[span.start : span.end] == text


def test_a_detail_that_is_hardly_likely_is_not_marked():
    assert to_spans(words("1985"), chances_of(0.6)) == []
    assert to_spans(words("Chef"), chances_of(0.99)) != []
    assert to_spans([], np.zeros((0, len(LABELS)))) == []


def test_value_joins_a_detail_that_continues_on_the_next_line():
    assert value("Head of\nSales", Span(0, 13, "title")) == "Head of Sales"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Marketing Analyst,", "Marketing Analyst"),
        ("– Marketing Analyst |", "Marketing Analyst"),
        ("Acme Tools Inc.", "Acme Tools Inc."),
        ("Nurse (Night Shift)", "Nurse (Night Shift)"),
        (",", ""),
    ],
)
def test_value_leaves_out_what_separates_a_detail_from_the_next(text, expected):
    assert value(text, Span(0, len(text), "title")) == expected


def test_find_ignores_case_and_marks_but_not_parts_of_words():
    assert find("PMP, B.A. and MBA", "ba") == [(5, 8)]
    assert find("Manager, Managers", "manager") == [(0, 7)]
    assert find("anything", "") == []


def test_marked_title_and_company_replace_those_of_the_rules():
    tagger = Marks(title=["Growth Ninja", "Wizard of Light"], company=["Bluepine"])
    first, second = extract_profile(RESUME, tagger=tagger).jobs
    assert (first.title, second.title) == ("Growth Ninja", "Wizard of Light")
    assert second.company == "Bluepine"
    assert first.dates.start.year == 2019  # dates still come from the rules
    assert "Ran campaigns" in first.description


def test_the_evidence_shows_a_title_that_the_rules_overlooked():
    text = "Experience\n\nChief of Magic,\n2019 to 2021 | Alder & Finch\n• Did tricks"
    (job,) = extract_profile(text, tagger=Marks(title=["Chief of Magic"])).jobs
    assert job.title == "Chief of Magic"
    assert job.evidence.startswith("Chief of Magic,\n2019")


def test_details_the_model_is_unsure_about_have_to_be_checked():
    answers = {"title": ["Growth Ninja"], "degree": ["Licence of Beekeeping"]}
    sure = extract_profile(RESUME, tagger=Marks(0.99, **answers))
    unsure = extract_profile(RESUME, tagger=Marks(0.7, **answers))
    assert (sure.jobs[0].confidence, unsure.jobs[0].confidence) == ("high", "low")
    assert (sure.education[0].confidence, unsure.education[0].confidence) == ("medium", "low")


@pytest.mark.parametrize(
    ("line", "certainty", "expected"),
    [
        # Unsure: the rules cut the line in two.
        ("Data Analyst, Contoso Support", 0.7, ("Data Analyst", "Contoso Support")),
        ("Contoso Support - Data Analyst", 0.7, ("Data Analyst", "Contoso Support")),
        # Sure: this is one long title, and nobody knows the employer.
        ("Director, Media Strategy", 1.0, ("Director, Media Strategy", None)),
        # What follows an "@" is always an employer.
        ("Accountant @ Corvid Analytics", 0.98, ("Accountant", "Corvid Analytics")),
    ],
)
def test_the_same_words_are_never_both_title_and_employer(line, certainty, expected):
    text = f"Experience\n\n{line}\nAug 2025 - Present\n• Wrote reports\n"
    [job] = extract_profile(text, tagger=Marks(certainty, title=[line])).jobs
    assert (job.title, job.company) == expected
    assert line in job.evidence
    assert (job.confidence == "low") == (certainty < 0.9)


def test_marked_degrees_are_used_with_their_dates_and_evidence():
    tagger = Marks(degree=["Licence of Beekeeping"], school=["The Hive"])
    (entry,) = extract_profile(RESUME, tagger=tagger).education
    assert (entry.degree, entry.institution) == ("Licence of Beekeeping", "The Hive")
    assert entry.dates.end.year == 2015
    assert entry.evidence == "Licence of Beekeeping, 2015\nThe Hive"


def test_a_second_degree_starts_a_new_entry():
    text = "Education\n\nBA, Oak College\nMA, Elm College\n\nElm School\nPhD"
    tagger = Marks(degree=["BA", "MA", "PhD"], school=["Oak College", "Elm College", "Elm School"])
    entries = extract_profile(text, tagger=tagger).education
    assert [(entry.degree, entry.institution) for entry in entries] == [
        ("BA", "Oak College"),
        ("MA", "Elm College"),
        ("PhD", "Elm School"),
    ]
    assert entries[1].evidence == "MA, Elm College"


def test_a_school_without_a_degree_does_not_take_the_next_one():
    text = "Education\n\nElm School\n\nBA\nOak College\n\nMA\n\nAsh College"
    tagger = Marks(degree=["BA", "MA"], school=["Oak College", "Elm School", "Ash College"])
    entries = extract_profile(text, tagger=tagger).education
    assert [(entry.degree, entry.institution) for entry in entries] == [
        (None, "Elm School"),
        ("BA", "Oak College"),
        ("MA", "Ash College"),
    ]


def test_without_marks_the_rules_decide():
    assert extract_profile(RESUME, tagger=Marks()) == extract_profile(RESUME)


@pytest.mark.parametrize("text", ["", "Education", "Experience\n\n\n"])
def test_empty_sections_do_not_fail(text):
    assert extract_profile(text, tagger=Marks()).jobs == []


def test_answers_are_marked_only_when_all_are_found():
    pieces = [Piece("Chef\n2019 to 2020\nOak Hotel", 0, 27), Piece("Cook\nElm Hotel", 0, 14)]
    jobs = [
        [("title", "Baker"), ("company", "Oak Hotel")],  # not in the document
        [("title", "Chef"), ("company", "Oak Hotel")],
        [("title", "Cook"), ("company", "Another Hotel")],
    ]
    assert mark_jobs(pieces, jobs) == [[Span(0, 4, "title"), Span(18, 27, "company")], None]


def test_the_answer_closest_to_the_header_is_marked():
    text = "Worked as Manager.\nManager\n2019 to 2020\nOak"
    piece = Piece(text, 19, len(text))
    ((title, _),) = mark_jobs([piece], [[("title", "Manager"), ("company", "Oak")]])
    assert title.start == 19


def test_repeated_degrees_are_marked_one_after_the_other():
    piece = Piece("BA, Oak\n\nBA, Elm", 0, 16)
    entries = [[("degree", "BA"), ("school", "Oak")], [("degree", "BA"), ("school", "Elm")]]
    ((first, _, second, _),) = mark_education([piece], entries)
    assert (first.start, second.start) == (0, 9)
    assert mark_education([piece], [[("degree", "PhD"), ("school", None)]]) is None


def test_pieces_never_show_the_lines_of_another_job():
    lines = RESUME.split("Education")[0].splitlines()[2:]
    first, second = job_pieces(lines)
    assert "Wizard" not in first.text
    assert "Finch" not in second.text
    assert second.text[second.start : second.end].startswith("Wizard of Light")


def test_long_education_sections_are_divided_at_an_empty_line():
    block = ["BA " + "x" * 290]
    pieces = education_pieces([*block, "", *block, "", *block])
    assert [piece.text.count("BA") for piece in pieces] == [2, 1]


def test_clues_describe_every_word_and_its_neighbours():
    seen = clues("Chef\nMay 2019")
    assert len(seen) == 4
    assert seen[0]["0word"] == "chef"
    assert seen[0]["1word"] == "¶"
    assert seen[2]["0shape"] == "date"
    assert seen[2]["0line"] == "1"


@pytest.fixture
def tiny_model(tmp_path):
    """The same kind of model as the real one, but untrained and very small."""
    from transformers import BertConfig, BertForTokenClassification, BertTokenizerFast

    vocabulary = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", "chef", "oak", "¶", "|"]
    (tmp_path / "vocab.txt").write_text("\n".join(vocabulary), "utf-8")
    BertTokenizerFast(str(tmp_path / "vocab.txt")).save_pretrained(tmp_path)
    config = BertConfig(
        vocab_size=len(vocabulary),
        hidden_size=8,
        num_hidden_layers=1,
        num_attention_heads=1,
        intermediate_size=8,
        num_labels=len(LABELS),
    )
    BertForTokenClassification(config).save_pretrained(tmp_path)
    return NeuralTagger(tmp_path)


def test_neural_tagger_answers_for_every_text_in_order(tiny_model):
    texts = ["Chef\nOak", "", "Oak " * 1000, "Chef"]
    alone = [tiny_model.tag([text])[0] for text in texts]
    assert tiny_model.tag(texts) == [
        [Span(s.start, s.end, s.field, pytest.approx(s.certainty, abs=1e-4)) for s in spans]
        for spans in alone
    ]
    assert tiny_model.tag([]) == []


def test_neural_tagger_marks_what_the_model_says(tiny_model):
    import torch

    _, model = tiny_model._load()
    with torch.no_grad():
        model.classifier.weight.zero_()
        model.classifier.bias[LABELS.index("B-school")] = 20
    assert [span.field for span in tiny_model.tag(["Oak"])[0]] == ["school"]


# Public resumes in other layouts

ENTRIES = [
    {
        "JTIT": "Head Chef",
        "COMP": "Alder & Finch",
        "JCIT": "Austin",
        "JSTA": "TX",
        "JSTD": "03/2015",
        "EDDT": "Current",
        "JDES": "Planned the menus for four restaurants. Trained new cooks every month.",
    },
    {"DGRE": "Bachelor of Science", "SCHO": "Oak College", "STUY": "Food", "GRYR": "May 2012"},
    {"JTIT": "Cook", "COMP": "", "JSTD": "", "EDDT": ""},  # says too little to be shown
]


@pytest.mark.parametrize("unseen", [False, True])
@pytest.mark.parametrize("seed", range(60))
def test_every_answer_stands_in_the_new_layout(seed, unseen):
    text, key = restyle(ENTRIES, random.Random(seed), unseen)
    ((title, company, start, end),) = key["jobs"]
    ((degree, school),) = key["education"]
    assert (title, company, end) == ("Head Chef", "Alder & Finch", "present")
    assert start in ("2015", "2015-03")
    assert all(find(text, answer) for answer in (title, company, degree, school, start[:4]))
    assert restyle(ENTRIES, random.Random(seed), unseen) == (text, key)


def load(name, folder=Path(__file__).parents[2] / "evaluation"):
    sys.path.insert(0, str(folder))  # the scripts there use each other
    try:
        spec = importlib.util.spec_from_file_location(name, folder / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(folder))


def test_layouts_for_testing_are_not_used_for_training():
    assert not set(JOB_LAYOUTS) & set(UNSEEN_JOB_LAYOUTS)
    assert not set(EDUCATION_LAYOUTS) & set(UNSEEN_EDUCATION_LAYOUTS)


def test_training_never_uses_what_the_final_test_uses():
    prepare = load("prepare_training")
    everything = {str(number): "" for number in range(2000)}
    learn, check = prepare.split(everything)
    final = {name for group in prepare.FINAL for name in choose(everything, group)}
    assert len(check) == prepare.CHECK_SIZE
    assert not set(learn) & (final | set(check))
    assert not set(check) & final
    companies = prepare.invented_companies(random.Random(1))
    assert not {name.casefold() for name in companies} & {name.casefold() for name in COMPANIES}
    assert not {city for city, _ in prepare.TRAINING_PLACES} & {city for city, _ in PLACES}
