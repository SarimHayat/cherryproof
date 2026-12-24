"""Compare the rules with the trained models on resumes that none of them learned from.

    uv run python evaluation/compare_readers.py                       # while making a model
    uv run python evaluation/compare_readers.py --group final-2 --save    # once, at the end

Add "-new-layouts" to a group to see the same jobs and degrees in layouts that were kept out of
the training. The group "invented" has the 20 resumes that were written for this project.
Only totals are shown, and "--save" keeps them in model_results.json.
"""

import argparse
import json
import os
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from cherryproof_nlp.evaluation.benchmark import Benchmark
from cherryproof_nlp.evaluation.documents import LAYOUTS
from cherryproof_nlp.evaluation.public_resumes import SEED, choose, document, read_page
from cherryproof_nlp.evaluation.reading import Tally, check_resume
from cherryproof_nlp.evaluation.restyle import restyle
from cherryproof_nlp.extraction import extract_profile
from cherryproof_nlp.extraction.classic import ClassicTagger
from cherryproof_nlp.extraction.neural import NeuralTagger
from cherryproof_nlp.parsing import parse_document
from prepare_training import EXAMPLES, split
from public import TESSDATA, pages

HERE = Path(__file__).parent
RESULTS = HERE / "model_results.json"
MODELS = HERE.parent / ".local" / "models"
DETAILS = ("Job title", "Company", "Degree", "Institution", "Start", "End")


def read(item: tuple[str, str]) -> tuple[str, dict, str, bool]:
    name, html = item
    resume = read_page(name, html)
    parsed = parse_document(document(name, resume.text)[1], TESSDATA)
    return name, resume.key, parsed.text, parsed.used_ocr


def read_in_new_layout(item: tuple[str, str]) -> tuple[str, dict, str, bool]:
    name, html = item
    chance = random.Random(f"{SEED} new layout {name}")  # noqa: S311 (the same every time)
    text, key = restyle(read_page(name, html).entries, chance, unseen=True)
    return name, key, text, False


def invented() -> list:
    benchmark = Benchmark.load(HERE)
    found = []
    for number, source in benchmark.resumes.items():
        key = benchmark.key["resumes"][number]
        parsed = parse_document(LAYOUTS[key["layout"]](source), TESSDATA)
        found.append((number, key, parsed.text, parsed.used_ocr))
    return found


def texts(group: str) -> list:
    """Reading the files takes the most time, so the texts are kept for the next comparison."""
    if group == "invented":
        return invented()
    kept = EXAMPLES / f"{group}.json"
    if not kept.is_file():
        everything = pages()
        base = group.removesuffix("-new-layouts")
        reads = read if base == group else read_in_new_layout
        names = split(everything)[1] if base == "check" else choose(everything, base)
        filled = [name for name in names if read_page(name, everything[name]).text.strip()]
        print(f"Empty pages in the collection, left out: {len(names) - len(filled)}")
        with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 3)) as pool:
            found = list(
                pool.map(reads, [(name, everything[name]) for name in filled], chunksize=5)
            )
        EXAMPLES.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(found), "utf-8")
    return json.loads(kept.read_text("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", default="check", help="check, invented or a final group")
    parser.add_argument("--models", nargs="*", default=["reader-classic", "reader-small"])
    parser.add_argument("--save", action="store_true", help="keep the totals")
    options = parser.parse_args()
    resumes = texts(options.group)
    readers = {"rules": None}
    for name in options.models:
        file = MODELS / f"{name}.pickle"
        readers[name] = ClassicTagger(file) if file.is_file() else NeuralTagger(MODELS / name)

    print(f"Group: {options.group}. Resumes: {len(resumes)}.\n")
    print(
        f"{'':<16}" + "".join(f"{name:>13}" for name in (*DETAILS, "extra jobs", "extra degrees"))
    )
    totals = {}
    for reader, tagger in readers.items():
        asked, right, extra = Counter(), Counter(), Counter()
        for name, key, text, used_ocr in resumes:
            tally = Tally()
            check_resume(tally, name, key, extract_profile(text, used_ocr, tagger))
            asked, right, extra = asked + tally.asked, right + tally.right, extra + tally.extra
        shares = [f"{right[detail] / asked[detail]:.1%}" for detail in DETAILS]
        shares += [str(extra["Job title"]), str(extra["Degree"])]
        print(f"{reader:<16}" + "".join(f"{share:>13}" for share in shares), flush=True)
        totals[reader] = {
            "right": {detail: right[detail] for detail in DETAILS},
            "not in the answers": {detail: extra[detail] for detail in ("Job title", "Degree")},
        }
    print(f"\nCounted: {dict(asked)}")
    if options.save:
        kept = json.loads(RESULTS.read_text("utf-8")) if RESULTS.is_file() else {}
        kept[options.group] = {
            "resumes": len(resumes),
            "asked": {detail: asked[detail] for detail in DETAILS},
            "readers": totals,
        }
        RESULTS.write_text(json.dumps(kept, indent=2) + "\n", "utf-8")


if __name__ == "__main__":
    main()
