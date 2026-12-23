"""Measures how well real, public resumes are read. The guide is in evaluation/README.md.

Run from the project's folder:

    uv run python evaluation/public.py                    # practice group, with every mistake
    uv run python evaluation/public.py --group final-1    # final group, totals only

The resumes are downloaded once and stay in the private folder. Only totals are kept in
public_results.json, which holds no personal data.
"""

import argparse
import csv
import hashlib
import json
import os
import urllib.request
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

from talentmatch_nlp.evaluation.public_resumes import choose, document, read_page
from talentmatch_nlp.evaluation.reading import Tally, check_resume
from talentmatch_nlp.extraction import extract_profile
from talentmatch_nlp.parsing import parse_document

HERE = Path(__file__).parent
FOLDER = HERE.parent / "private" / "public-resumes"
TESSDATA = HERE.parent / ".local" / "tessdata"
RESULTS = HERE / "public_results.json"
# One fixed version of https://huggingface.co/datasets/opensporks/resumes
SOURCE = (
    "https://huggingface.co/datasets/opensporks/resumes/resolve/"
    "ed4cb5f3fd1ce7e0a0e74e1a09c1a3b702c2c2eb/Resume/Resume.csv"
)
SHA256 = "816a7cd985a9a41e3ce8d1e83cb7e1beb1e854a89c1cf1fd0d75494faaa0559d"


def pages() -> dict[str, str]:
    """The web page of every resume. Resumes that are in the collection twice are left out."""
    file = FOLDER / "source" / "Resume.csv"
    if not file.is_file():
        print("Downloading the resumes (56 MB) ...")
        file.parent.mkdir(parents=True, exist_ok=True)
        draft = file.with_suffix(".part")
        urllib.request.urlretrieve(SOURCE, draft)
        draft.replace(file)
    if hashlib.sha256(file.read_bytes()).hexdigest() != SHA256:
        raise SystemExit(f"{file} is not the expected file. Delete it and try again.")
    csv.field_size_limit(10**9)
    with file.open(encoding="utf-8", newline="") as lines:
        rows = sorted(csv.DictReader(lines), key=lambda row: row["ID"])
    first = {" ".join(row["Resume_str"].split()): row for row in reversed(rows)}
    return {row["ID"]: row["Resume_html"] for row in first.values()}


def check(item: tuple[str, str]) -> tuple[str, Tally]:
    name, html = item
    resume = read_page(name, html)
    kind, content = document(name, resume.text)
    parsed = parse_document(content, TESSDATA)
    tally = Tally()
    check_resume(tally, name, resume.key, extract_profile(parsed.text, parsed.used_ocr))
    return kind, tally


def measure(group: str) -> tuple[dict, list[str]]:
    everything = pages()
    names = choose(everything, group)
    asked, right, extra, kinds = Counter(), Counter(), Counter(), Counter()
    mistakes = []
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        items = [(name, everything[name]) for name in names]
        for kind, tally in pool.map(check, items, chunksize=5):
            kinds[kind] += 1
            asked += tally.asked
            right += tally.right
            extra += tally.extra
            mistakes += tally.mistakes
    result = {
        "group": group,
        "resumes": len(names),
        "files": dict(sorted(kinds.items())),
        "right_and_total": {name: [right[name], total] for name, total in asked.items()},
        "not_in_the_answers": {"Jobs": extra["Job title"], "Degrees": extra["Degree"]},
    }
    return result, mistakes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", default="practice", help="practice, final-1, final-2, ...")
    parser.add_argument("--save", metavar="NOTE", help="keep the totals in public_results.json")
    options = parser.parse_args()
    result, mistakes = measure(options.group)
    print(f"Group: {options.group}. Resumes: {result['resumes']}. Files: {result['files']}\n")
    for name, (right, total) in result["right_and_total"].items():
        print(f"{name:<12} {right / total:4.0%}   {right} of {total}")
    print(f"\nFound, but not in the answers: {result['not_in_the_answers']}")
    if options.group == "practice":
        (FOLDER / "mistakes.txt").write_text("\n".join(mistakes), "utf-8", newline="\n")
        print("Every mistake is listed in private/public-resumes/mistakes.txt.")
    if options.save:
        runs = json.loads(RESULTS.read_text("utf-8")) if RESULTS.is_file() else []
        runs.append({"date": f"{date.today()}", "note": options.save, **result})
        RESULTS.write_text(json.dumps(runs, indent=2) + "\n", "utf-8", newline="\n")


if __name__ == "__main__":
    main()
