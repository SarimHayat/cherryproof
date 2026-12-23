import importlib.util
import json
from datetime import date
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

import pytest
from talentmatch_nlp import samples
from talentmatch_nlp.evaluation import metrics
from talentmatch_nlp.evaluation.benchmark import (
    Benchmark,
    judge_rankings,
    labelling_order,
    read_labels,
    write_labels,
)
from talentmatch_nlp.evaluation.documents import LAYOUTS, text_of
from talentmatch_nlp.evaluation.public_resumes import COMPANIES, choose, document, read_page
from talentmatch_nlp.evaluation.reading import (
    UNKNOWN,
    SkillTally,
    Tally,
    check_job,
    check_resume,
    plain,
    words_in_order,
)
from talentmatch_nlp.evaluation.real_resumes import RealResumes, clean
from talentmatch_nlp.extraction import (
    DateRange,
    Education,
    Found,
    Job,
    ResumeProfile,
    analyze_job,
    extract_profile,
)
from talentmatch_nlp.parsing import parse_document

FOLDER = Path(__file__).parents[2] / "evaluation"


def load(name):
    spec = importlib.util.spec_from_file_location(name, FOLDER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Rankings. The expected values were worked out by hand.


def test_precision_and_recall():
    labels = [3, 0, 2, 1, 2]
    assert metrics.precision_at(labels, 3) == pytest.approx(2 / 3)
    assert metrics.recall_at(labels, 3) == pytest.approx(2 / 3)
    assert metrics.recall_at(labels, 5) == 1
    assert metrics.precision_at([3], 5) == pytest.approx(1 / 5)  # an empty place is not relevant


def test_reciprocal_rank():
    assert metrics.reciprocal_rank([0, 1, 2, 3]) == pytest.approx(1 / 3)
    assert metrics.reciprocal_rank([0, 1]) is None


def test_ndcg():
    # Gains 1 and 7. Best order: 7/log2(2) + 1/log2(3) = 7.6309. This one: 1 + 7*0.6309 = 5.4165.
    assert metrics.ndcg_at([1, 3], 2) == pytest.approx(5.4165 / 7.6309, abs=1e-4)
    assert metrics.ndcg_at([3, 1, 0], 3) == 1
    assert metrics.ndcg_at([0, 0], 2) is None
    assert metrics.ndcg_at([0, 0, 3], 2) == 0


def test_nothing_relevant_is_left_out_instead_of_counted_as_zero():
    quality = metrics.rank_quality([0.9, 0.1], [1, 0])
    assert (quality["Recall@3"], quality["MRR"]) == (None, None)
    assert metrics.mean_with_interval([None, 0.5, None]) == (0.5, 0.5, 0.5)
    assert metrics.mean_with_interval([None]) is None


def test_ties_are_averaged_and_not_decided_by_input_order():
    first = metrics.rank_quality([0.5, 0.5], [3, 0])["MRR"]
    second = metrics.rank_quality([0.5, 0.5], [0, 3])["MRR"]
    assert first == pytest.approx(0.75, abs=0.03)  # half the time first, half the time second
    assert second == pytest.approx(0.75, abs=0.03)
    assert metrics.rank_quality([0.6, 0.5], [3, 0])["MRR"] == 1


def test_every_score_needs_a_label():
    with pytest.raises(ValueError):
        metrics.rank_quality([1.0], [1, 2])


def test_the_interval_contains_the_mean_and_does_not_change():
    values = [0.2, 0.4, 0.9, 1.0, 0.5]
    mean, low, high = metrics.mean_with_interval(values)
    assert low < mean < high
    assert mean == pytest.approx(0.6)
    assert metrics.mean_with_interval(values) == (mean, low, high)


def test_weighted_kappa():
    assert metrics.weighted_kappa([0, 1, 2, 3], [0, 1, 2, 3]) == 1
    # Two by two: 3 of 4 agree. Seen distance 1, by chance 2, so 1 - 1/2.
    assert metrics.weighted_kappa([0, 0, 1, 1], [0, 0, 1, 0], levels=2) == pytest.approx(0.5)
    assert metrics.weighted_kappa([0, 3], [3, 0]) == pytest.approx(-1)
    assert metrics.weighted_kappa([2, 2], [2, 2]) is None
    assert metrics.weighted_kappa([], []) is None


# Reading documents


def test_words_in_order():
    assert words_in_order("one two three four", "ONE, two three four!") == 1
    assert words_in_order("one two three four", "three four one two") == 0.5
    assert words_in_order("one two", "") == 0


def test_only_letters_and_digits_have_to_be_right():
    assert plain("PolPay S.A.") == plain("polpay SA")
    assert plain("Wójcik") != plain("Wojcik")
    assert plain(" - ") is None


def test_skills_with_other_spellings_are_the_same():
    tally = SkillTally()
    tally.add(["JavaScript", "K8s", "Juggling"], ["js", "Kubernetes", "Python"], "01")
    assert (tally.right, tally.missed, tally.invented) == (2, ["01: Juggling"], ["01: Python"])
    assert (tally.precision, tally.recall) == (pytest.approx(2 / 3), pytest.approx(2 / 3))
    assert (SkillTally().precision, SkillTally().recall) == (None, None)


KEY = {
    "name": "Ana Silva",
    "email": "ana@example.com",
    "phone": None,
    "jobs": [["Analyst", "Contoso", "2021-04", "present"], ["Clerk", "Acme", "2018", "2020"]],
    "education": [["BSc", "University of Leeds"]],
}


def found(value: str) -> Found:
    return Found(value, value, "high")


def role(title, company, start, end, current=False):
    return Job(title, company, DateRange(start, end, current, "month"), None, "", "high")


def test_a_perfect_resume():
    profile = ResumeProfile(
        full_name=found("ANA SILVA"),
        email=found("ana@example.com"),
        jobs=[
            role("Clerk", "Acme", date(2018, 1, 1), date(2020, 1, 1)),
            role("Analyst", "Contoso", date(2021, 4, 1), None, True),
        ],
        education=[Education("University of Leeds", "BSc", None, None, "", "high")],
    )
    tally = Tally()
    check_resume(tally, "01", KEY, profile)
    assert tally.right == tally.asked
    assert tally.asked["Job title"] == 2
    assert (tally.mistakes, tally.extra.total()) == ([], 0)


def test_mistakes_are_counted_and_described():
    profile = ResumeProfile(
        full_name=found("Curriculum Vitae"),
        phone=found("2018"),
        jobs=[
            role("Analyst", "Acme", date(2021, 5, 1), None, True),
            role("Hobby", "Chess", date(2001, 1, 1), date(2002, 1, 1)),
        ],
    )
    tally = Tally()
    check_resume(tally, "01", KEY, profile)
    assert tally.right["Name"] == tally.right["Email"] == tally.right["Phone"] == 0
    assert (tally.right["Job title"], tally.right["Company"], tally.right["Start"]) == (1, 0, 0)
    assert tally.right["End"] == 1
    assert (tally.right["Degree"], tally.asked["Degree"]) == (0, 1)
    assert tally.extra["Job title"] == 1
    assert any("Curriculum" in line or "curriculum" in line for line in tally.mistakes)


def test_a_job_description():
    text = """Data Analyst

Requirements
- SQL
- 2+ years of experience

Nice to have
- dbt
- Java"""
    key = {"title": "Data Analyst", "years": 2, "required": [["SQL"], ["dbt"]], "preferred": []}
    tally, skills = Tally(), SkillTally()
    check_job(tally, skills, "01", key, analyze_job(text))
    assert tally.right["Title"] == tally.right["Years asked for"] == 1
    assert (skills.right, skills.missed, skills.invented) == (2, [], ["01: Java"])
    assert (tally.right["Required or preferred"], tally.asked["Required or preferred"]) == (1, 2)


# The benchmark itself


def test_the_benchmark_is_complete():
    benchmark = Benchmark.load(FOLDER)
    assert list(benchmark.key["resumes"]) == list(benchmark.resumes)
    assert list(benchmark.key["jobs"]) == list(benchmark.jobs)
    assert (len(benchmark.jobs), len(benchmark.resumes)) == (10, 20)


@pytest.mark.parametrize("layout", ["one-column", "docx"])
def test_documents_contain_the_whole_text(layout):
    source = "Ana Wójcik\n\nWork – 2019\n- " + "a long line of words " * 12 + "\nend\n" * 60
    parsed = parse_document(LAYOUTS[layout](source))
    assert words_in_order(source, parsed.text) == 1
    if layout == "one-column":
        assert parsed.page_count > 1


def test_columns_are_next_to_each_other():
    source = "Ana Silva\n=== LEFT\nSQL\n=== RIGHT\nAnalyst"
    parsed = parse_document(LAYOUTS["two-column"](source))
    assert text_of(source) == "Ana Silva\nSQL\nAnalyst"
    assert parsed.text.split() == ["Ana", "Silva", "SQL", "Analyst"]


def test_every_pair_is_labelled_once_and_some_twice():
    order = labelling_order(["01", "02"], [f"{n:02}" for n in range(1, 21)])
    first = [pair for pair in order if pair[0] == 1]
    again = [pair for pair in order if pair[0] == 2]
    assert len(set(first)) == len(first) == 40
    assert len(set(again)) == len(again) == 20
    assert order == first + again
    assert order == labelling_order(["01", "02"], [f"{n:02}" for n in range(1, 21)])
    assert len({job for _, job, _ in first[:20]}) == 1


def test_labels_are_kept(tmp_path):
    file = tmp_path / "labels.csv"
    assert read_labels(file) == {}
    labels = {(1, "01", "02"): 3, (2, "01", "02"): 2}
    write_labels(file, labels)
    assert read_labels(file) == labels
    assert file.read_text("utf-8").startswith("round,job,resume,label\n1,01,02,3\n")


def test_rankings_are_judged_per_job():
    labels = {("01", "a"): 3, ("01", "b"): 0, ("02", "a"): 0, ("02", "b"): 2}
    scores = {"skills": dict(zip(labels, (0.9, 0.1, 0.9, 0.1), strict=True))}
    assert judge_rankings(scores, labels)["skills"]["MRR"] == [1, 0.5]


# The page for labelling


@pytest.fixture
def labelling(tmp_path):
    server = load("label").Labelling(0, tmp_path / "labels.csv")
    Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def ask(server, method, body=None, path="/", **headers):
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    connection.request(method, path, body, headers)
    reply = connection.getresponse()
    return reply.status, reply.read().decode()


def test_the_page_shows_no_names_contact_details_or_scores(labelling):
    status, page = ask(labelling, "GET")
    assert status == 200
    data = json.loads(page.split('type="application/json">')[1].split("</script>")[0])
    assert set(data) == {"order", "labels", "jobs", "resumes"}
    assert len(data["order"]) == 220
    for number, person in labelling.benchmark.key["resumes"].items():
        text = data["resumes"][number]
        assert len(text) > 200
        assert person["name"] not in text
        assert "@" not in text


def test_an_answer_is_saved_at_once(labelling):
    kind = {"Content-Type": "application/json"}
    assert ask(labelling, "POST", '{"position": 0, "label": 3}', **kind)[0] == 204
    assert ask(labelling, "POST", '{"position": 0, "label": 2}', **kind)[0] == 204
    assert read_labels(labelling.file) == {labelling.order[0]: 2}


@pytest.mark.parametrize(
    "body",
    ["", "[]", "null", '{"position": 0}', '{"position": 220, "label": 1}',
     '{"position": -1, "label": 1}', '{"position": 0, "label": 4}',
     '{"position": 0, "label": true}'],
)  # fmt: skip
def test_wrong_answers_are_refused(labelling, body):
    status, _ = ask(labelling, "POST", body, **{"Content-Type": "application/json"})
    assert status == 400
    assert not labelling.file.exists()


def test_other_websites_cannot_use_the_page(labelling):
    answer = '{"position": 0, "label": 3}'
    assert ask(labelling, "GET", Host="evil.example")[0] == 403
    assert ask(labelling, "POST", answer, **{"Content-Type": "text/plain"})[0] == 403
    assert not labelling.file.exists()


# Real resumes


ANSWER = {
    "permission": True, "finished": True, "name": " Priya  Nair ", "email": "", "phone": None,
    "jobs": [["Analyst", "Acme", "2021-04", "present"], ["", "", "", ""]],
    "education": [["BSc", ""]], "skills": ["SQL", " "],
}  # fmt: skip


@pytest.fixture
def real(tmp_path):
    result = RealResumes(tmp_path)
    result.prepare()
    for name in ("priya-nair.pdf", "grace-okafor.docx"):
        (result.documents / name).write_bytes(samples.SAMPLES[name]())
    (result.documents / "~$ace-okafor.docx").write_bytes(b"left over by Word")
    (result.documents / "photo.jpg").write_bytes(b"not a resume")
    return result


@pytest.fixture
def form(real):
    page = load("real").RealForm(0, real.folder)
    Thread(target=page.serve_forever, daemon=True).start()
    yield page
    page.shutdown()
    page.server_close()


def test_git_never_sees_real_resumes():
    assert "private/" in (FOLDER.parent / ".gitignore").read_text("utf-8").splitlines()


def test_real_resumes_are_divided_evenly_and_stay_in_their_group(real):
    for number in range(8):
        (real.documents / f"{number}.pdf").write_bytes(b"%PDF-")
    before = {name: entry["group"] for name, entry in real.load().items()}
    assert sorted(before.values()) == ["final"] * 5 + ["practice"] * 5
    real.save("priya-nair.pdf", ANSWER)
    (real.documents / "new.pdf").write_bytes(b"%PDF-")
    after = {name: entry["group"] for name, entry in real.load().items()}
    assert before.items() <= after.items()


def test_answers_are_tidied(real):
    real.save("priya-nair.pdf", ANSWER)
    saved = real.load()["priya-nair.pdf"]
    assert (saved["name"], saved["email"], saved["phone"]) == ("Priya Nair", None, None)
    assert saved["jobs"] == [["Analyst", "Acme", "2021-04", "present"]]
    assert saved["education"] == [["BSc", None]]
    assert saved["skills"] == ["SQL"]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"permission": False}, "agreed"),
        ({"jobs": [["Analyst", "Acme", "April 2021", ""]]}, "Job 1: write dates"),
        ({"jobs": [["Analyst", "Acme", "2021-13", ""]]}, "write dates"),
        ({"jobs": [["Analyst", "Acme", "2021-04", "2020"]]}, "before the start"),
        ({"jobs": [["Analyst", "Acme", "present", ""]]}, "start has to be a date"),
        ({"jobs": [["Analyst"]]}, "could not be read"),
        ({"name": 3}, "could not be read"),
        ({"skills": "SQL"}, "could not be read"),
        ({"name": "x" * 301}, "at most 300"),
        (
            dict.fromkeys(("name", "email", "phone"), "")
            | dict.fromkeys(("jobs", "education", "skills"), []),
            "before finishing",
        ),
    ],
)
def test_wrong_details_are_refused(change, message):
    with pytest.raises(ValueError, match=message):
        clean(ANSWER | change)


def test_unfinished_answers_may_have_wrong_dates_and_equal_years_are_fine():
    clean(ANSWER | {"finished": False, "jobs": [["Analyst", "Acme", "April", ""]]})
    clean(ANSWER | {"jobs": [["Analyst", "Acme", "2021-04", "2021"]]})


def test_the_form_does_not_reveal_the_group_or_what_was_read(form):
    status, page = ask(form, "GET")
    assert status == 200
    data = json.loads(page.split('type="application/json">')[1].split("</script>")[0])
    assert [(item["file"], item["pages"]) for item in data["resumes"]] == [
        ("grace-okafor.docx", 0),
        ("priya-nair.pdf", 1),
    ]
    for item in data["resumes"]:
        assert "group" not in item["answer"]
        assert not item["answer"]["name"]


def test_the_form_saves_and_shows_only_listed_files(form):
    kind = {"Content-Type": "application/json"}

    def post(path, name, **headers):
        body = json.dumps(ANSWER | {"file": name})
        return ask(form, "POST", body, path=path, **(kind | headers))[0]

    assert post("/save", "priya-nair.pdf") == 204
    assert form.real.load()["priya-nair.pdf"]["finished"]
    for name in ("../runs.json", "photo.jpg", "missing.pdf", None, ["priya-nair.pdf"]):
        assert post("/save", name) == 400
        assert post("/open", name) == 400
    assert post("/save", "priya-nair.pdf", **{"Content-Type": "text/plain"}) == 403
    assert post("/save", "priya-nair.pdf", Host="evil.example") == 403

    connection = HTTPConnection("127.0.0.1", form.server_port, timeout=10)
    connection.request("GET", "/page?name=priya-nair.pdf&number=1")
    assert connection.getresponse().read().startswith(b"\x89PNG")
    for query in ("name=priya-nair.pdf&number=9", "name=..%2Fruns.json&number=1", "name=x", ""):
        assert ask(form, "GET", path=f"/page?{query}")[0] == 404


def test_measuring_real_resumes(real, tmp_path):
    run = load("measure_real").run
    (real.documents / "broken.pdf").write_bytes(b"%PDF-1.7 broken")
    (real.documents / "grace-okafor.docx").unlink()
    entries = real.load()
    group = entries["priya-nair.pdf"]["group"]
    assert "Nothing to measure" in run(tmp_path, group, tmp_path)

    wrong = ANSWER | {"name": "Priya Nair", "skills": ["SQL", "Falconry"]}
    for name in entries:
        real.save(name, wrong)
    for name in ("practice", "final"):
        assert "Resumes: 1." in run(tmp_path, name, tmp_path)
    page = run(tmp_path, "final", tmp_path)
    assert "measured 1 time(s) before" in page
    assert "Priya" not in page and "Falconry" not in page

    history = json.loads((tmp_path / "runs.json").read_text("utf-8"))
    assert [item["group"] for item in history] == ["practice", "final", "final"]
    results = {item["group"]: item for item in history}
    readable, broken = results[group], results[({"practice", "final"} - {group}).pop()]
    assert readable["right_and_total"]["Name"] == [1, 1]
    assert readable["right_and_total"]["Skills: found"] == [1, 2]
    assert (readable["could_not_be_read"], broken["could_not_be_read"]) == (0, 1)
    assert broken["right_and_total"]["Name"] == [0, 1]
    listed = (tmp_path / "mistakes.md").read_text("utf-8")
    assert ("Falconry" in listed) and ("broken.pdf" in listed) == (group == "final")


def test_the_final_group_is_measured_only_when_it_is_complete(real, tmp_path):
    run = load("measure_real").run
    (real.documents / "a.pdf").write_bytes(b"%PDF-")
    (real.documents / "b.pdf").write_bytes(b"%PDF-")
    members = [name for name, entry in real.load().items() if entry["group"] == "final"]
    real.save(members[0], ANSWER)
    assert "1 unfinished" in run(tmp_path, "final", tmp_path)
    assert not (tmp_path / "runs.json").exists()


# Public resumes. The page below is invented and has the form of the pages in the collection.

PAGE = """
<div class="section" id="SECTION_NAME1"><span class="name" id="1FNAM1"> COOK</span></div>
<div class="section" id="SECTION_EXPR2"><div class="sectiontitle" id="SECTNAME_EXPR2"> Work History
</div>
<div class="paragraph" id="PARAGRAPH_2_1_7"><div class="dates_wrapper">
<div class="jobdates" id="2JSTD1"> December 2016</div><div>  to </div>
<div class="jobdates" id="2EDDT1"> Current</div></div>
<span class="paddedline"><span id="2COMP1"> Company Name</span> <span> － </span>
<span id="2JCIT1"> City</span> <span> , </span> <span id="2JSTA1"> State</span></span>
<span class="paddedline"><span id="2JTIT1"> Head Cook, Nights</span></span>
<span class="jobline" id="2JDES1"><ul><li> Cooked.</li><li> </li></ul></span></div>
<div class="paragraph" id="PARAGRAPH_2_2_8"><span class="paddedline">
<span id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeeeJTIT2">Cook</span> <span> , </span>
<span id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeeeJSTD2"> 13/2015</span></span></div></div>
<div class="section" id="SECTION_EDUC3"><div class="paragraph" id="PARAGRAPH_3_1_9">
<span class="degree" id="3DGRE1"> B.S. in Food</span> <span> : </span>
<span class="paddedline"><span id="3SCHO1"> Oslo College</span></span></div>
<div class="paragraph" id="PARAGRAPH_3_2_9"><span id="3DGRE2">Select One</span></div></div>
"""


def test_a_public_page_becomes_a_document_and_its_answers():
    resume = read_page("1", PAGE)
    [first, second] = resume.key["jobs"]
    assert first[0] == "Head Cook, Nights"
    assert first[1] in COMPANIES
    assert first[2:] == ["2016-12", "present"]
    assert second == ["Cook", None, UNKNOWN, UNKNOWN]
    assert resume.key["education"] == [["B.S.", "Oslo College"]]

    assert "Company Name" not in resume.text and "City , State" not in resume.text
    lines = resume.text.splitlines()
    assert "December 2016 to Current" in lines
    assert "Head Cook, Nights" in lines
    assert "- Cooked." in lines and "-" not in lines
    assert read_page("1", PAGE) == resume


def test_unclear_details_are_not_counted():
    tally = Tally()
    key = {"jobs": [["Cook", None, UNKNOWN, UNKNOWN]], "education": []}
    text = "A B\nExperience\nCook 2015 - 2016\n• Cooked"
    check_resume(tally, "1", key, extract_profile(text))
    assert tally.asked == {"Job title": 1, "Company": 1}
    assert tally.right == {"Job title": 1, "Company": 1}


def test_groups_of_public_resumes_never_overlap():
    names = [f"{number}" for number in range(1000)]
    groups = [choose(names, group) for group in ("practice", "final-1", "final-2")]
    assert [len(group) for group in groups] == [300, 300, 300]
    assert len({name for group in groups for name in group}) == 900
    assert groups[0] == choose(reversed(names), "practice")


def test_public_documents_can_be_read():
    kinds = set()
    for number in range(8):
        kind, content = document(f"{number}", "Alison Hart\nCook\n")
        kinds.add(kind)
        if kind != "scan":
            assert "Alison Hart" in parse_document(content, None).text
    assert len(kinds) > 1
