"""Measures the software on the benchmark and writes report.md, results.json and the charts.

Run from the project's folder:

    uv run --group evaluation python evaluation/run.py
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import charts
import report
from cherryproof_nlp.evaluation.benchmark import (
    Benchmark,
    Pair,
    Reading,
    Scores,
    judge_rankings,
    read_everything,
    read_labels,
    score_everything,
)
from cherryproof_nlp.evaluation.metrics import MEASURES, mean_with_interval, weighted_kappa
from cherryproof_nlp.evaluation.reading import SkillTally, Tally
from cherryproof_nlp.matching import ENGINE_VERSION, SentenceModel

HERE = Path(__file__).parent
LOCAL = HERE.parent / ".local"


def tally(result: Tally) -> dict:
    return {
        "right": {name: result.right[name] for name in result.asked},
        "asked": dict(result.asked),
        "mistakes": result.mistakes,
    }


def skills(result: SkillTally) -> dict:
    return {
        "right": result.right,
        "precision": result.precision,
        "recall": result.recall,
        "missed": result.missed,
        "invented": result.invented,
    }


def reading_results(reading: Reading) -> dict:
    return {
        "words": {
            layout: {"documents": len(shares), "share": sum(shares.values()) / len(shares)}
            for layout, shares in reading.words.items()
        },
        "details": tally(reading.details),
        "skills": skills(reading.skills),
        "job_details": tally(reading.job_details),
        "job_skills": skills(reading.job_skills),
    }


def ranking_results(scores: Scores, all_labels: dict[tuple[int, str, str], int]) -> dict:
    labels: dict[Pair, int] = {
        (job, resume): label for (turn, job, resume), label in all_labels.items() if turn == 1
    }
    per_job = judge_rankings(scores, labels)
    combined = per_job["combined"]["NDCG@5"]
    repeated = [pair[1:] for pair in all_labels if pair[0] == 2]
    first = [labels[pair] for pair in repeated]
    second = [all_labels[2, *pair] for pair in repeated]
    relevant = Counter(job for (job, _), label in labels.items() if label >= 2)
    by_label = defaultdict(list)
    for pair, label in labels.items():
        by_label[label].append(round(scores["combined"][pair], 4))
    return {
        "labels": {str(label): Counter(labels.values())[label] for label in range(4)},
        "relevant_per_job": {job: relevant[job] for job in sorted({job for job, _ in labels})},
        "measures": {
            strategy: {name: mean_with_interval(values[name]) for name in MEASURES}
            for strategy, values in per_job.items()
        },
        "combined_minus_other": {
            strategy: mean_with_interval(
                [
                    None if a is None or b is None else a - b
                    for a, b in zip(combined, values["NDCG@5"], strict=True)
                ]
            )
            for strategy, values in per_job.items()
            if strategy != "combined"
        },
        "ndcg5_per_job": {strategy: values["NDCG@5"] for strategy, values in per_job.items()},
        "combined_scores_by_label": {
            str(label): sorted(by_label[label], reverse=True) for label in range(4)
        },
        "agreement": {
            "pairs": len(repeated),
            "same": sum(a == b for a, b in zip(first, second, strict=True)),
            "within_one": sum(abs(a - b) <= 1 for a, b in zip(first, second, strict=True)),
            "kappa": weighted_kappa(first, second),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tessdata", type=Path, default=LOCAL / "tessdata")
    parser.add_argument("--model", type=Path, default=LOCAL / "models" / "all-MiniLM-L6-v2")
    options = parser.parse_args()

    benchmark = Benchmark.load(HERE)
    reading = read_everything(benchmark, options.tessdata)
    results = {"engine": ENGINE_VERSION, "reading": reading_results(reading), "ranking": None}

    labels = read_labels(HERE / "labels.csv")
    done = sum(turn == 1 for turn, _, _ in labels)
    wanted = len(benchmark.jobs) * len(benchmark.resumes)
    # Rankings stay unmeasured until every pair has a label, so nobody labels knowing the outcome.
    if done == wanted:
        scores = score_everything(reading, SentenceModel(options.model))
        results["ranking"] = ranking_results(scores, labels)

    first_run = HERE / "first_run.json"
    before = json.loads(first_run.read_text("utf-8")) if first_run.is_file() else results
    text = json.dumps(results, indent=2, ensure_ascii=False)
    (HERE / "results.json").write_text(text + "\n", "utf-8", newline="\n")
    results = json.loads(text)
    # The first ranking is kept too: its mistakes were used to improve the score afterwards.
    first_ranking = json.loads((HERE / "first_ranking.json").read_text("utf-8"))["ranking"]
    charts.draw(results, before, first_ranking, HERE / "charts")
    page = report.write(results, before, first_ranking, done, wanted)
    (HERE / "report.md").write_text(page, "utf-8", newline="\n")
    print(f"Wrote report.md. Labels: {done} of {wanted}.")


if __name__ == "__main__":
    main()
