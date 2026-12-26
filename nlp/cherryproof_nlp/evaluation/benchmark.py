"""Runs the software on the benchmark. The rules are in evaluation/README.md."""

import csv
import json
import random
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from cherryproof_nlp.evaluation.documents import LAYOUTS, text_of
from cherryproof_nlp.evaluation.metrics import SEED, rank_quality
from cherryproof_nlp.evaluation.reading import (
    SkillTally,
    Tally,
    check_job,
    check_resume,
    words_in_order,
)
from cherryproof_nlp.extraction import JobProfile, ResumeProfile, analyze_job, extract_profile
from cherryproof_nlp.matching import SentenceModel, Weights, job_texts, match, resume_texts
from cherryproof_nlp.parsing import parse_document

TODAY = date(2026, 12, 23)  # fixed, because experience up to "present" grows every month
REPEATS = 20

Pair = tuple[str, str]  # job, resume
Scores = dict[str, dict[Pair, float]]  # strategy, pair


@dataclass
class Benchmark:
    jobs: dict[str, str]
    resumes: dict[str, str]
    key: dict

    @classmethod
    def load(cls, folder: Path) -> "Benchmark":
        def texts(name: str) -> dict[str, str]:
            files = sorted((folder / name).glob("*.txt"))
            return {file.stem[:2]: file.read_text("utf-8").strip() for file in files}

        key = json.loads((folder / "answer_key.json").read_text("utf-8"))
        return cls(texts("jobs"), texts("resumes"), key)


@dataclass
class Reading:
    """What the software read, and how much of it was right."""

    words: dict[str, dict[str, float]] = field(default_factory=lambda: defaultdict(dict))
    details: Tally = field(default_factory=Tally)
    skills: SkillTally = field(default_factory=SkillTally)
    job_details: Tally = field(default_factory=Tally)
    job_skills: SkillTally = field(default_factory=SkillTally)
    resumes: dict[str, tuple[ResumeProfile, str]] = field(default_factory=dict)
    jobs: dict[str, JobProfile] = field(default_factory=dict)


def read_everything(benchmark: Benchmark, tessdata: Path) -> Reading:
    result = Reading()
    for number, source in benchmark.resumes.items():
        key = benchmark.key["resumes"][number]
        parsed = parse_document(LAYOUTS[key["layout"]](source), tessdata)
        profile = extract_profile(parsed.text, parsed.used_ocr)
        result.resumes[number] = profile, parsed.text
        result.words[key["layout"]][number] = words_in_order(text_of(source), parsed.text)
        check_resume(result.details, f"resume {number}", key, profile)
        result.skills.add(
            key["skills"], [skill.name for skill in profile.skills], f"resume {number}"
        )
    for number, text in benchmark.jobs.items():
        result.jobs[number] = analyze_job(text)
        check_job(
            result.job_details,
            result.job_skills,
            f"job {number}",
            benchmark.key["jobs"][number],
            result.jobs[number],
        )
    return result


def score_everything(reading: Reading, model: SentenceModel) -> Scores:
    texts: dict[str, None] = {}
    for job in reading.jobs.values():
        texts |= dict.fromkeys(job_texts(job))
    for resume, _ in reading.resumes.values():
        texts |= dict.fromkeys(resume_texts(resume))
    vectors = dict(zip(texts, model.encode(list(texts)), strict=True))

    scores: Scores = defaultdict(dict)
    for job_number, job in reading.jobs.items():
        for number, (resume, text) in reading.resumes.items():
            result = match(job, resume, vectors, Weights(), TODAY, text)
            scores["combined"][job_number, number] = result.score
            for component in result.components:
                # Nothing to measure for this job: every resume gets the same score, a tie.
                scores[component.name][job_number, number] = component.score or 0.0
            # In the app the years depend on the skills. Here each strategy stands on its own.
            scores["experience"][job_number, number] = result.experience.years_score or 0.0
            scores["random"][job_number, number] = 0.0
    return dict(scores)


def judge_rankings(
    scores: Scores, labels: Mapping[Pair, int]
) -> dict[str, dict[str, list[float | None]]]:
    """For each strategy and measure, one value per job."""
    jobs: dict[str, list[Pair]] = defaultdict(list)
    for pair in labels:
        jobs[pair[0]].append(pair)
    result: dict[str, dict[str, list[float | None]]] = {}
    for strategy, values in scores.items():
        result[strategy] = defaultdict(list)
        for _, pairs in sorted(jobs.items()):
            quality = rank_quality([values[pair] for pair in pairs], [labels[p] for p in pairs])
            for measure, value in quality.items():
                result[strategy][measure].append(value)
    return result


# Labels


def labelling_order(jobs: list[str], resumes: list[str]) -> list[tuple[int, str, str]]:
    """Every pair, one job at a time in a random order, and then some of them once more."""
    shuffled = random.Random(SEED)  # noqa: S311 - not for security
    pairs = []
    for job in shuffled.sample(jobs, len(jobs)):
        pairs += [(1, job, resume) for resume in shuffled.sample(resumes, len(resumes))]
    again = shuffled.sample(pairs, min(REPEATS, len(pairs)))
    return pairs + [(2, job, resume) for _, job, resume in again]


def read_labels(file: Path) -> dict[tuple[int, str, str], int]:
    if not file.is_file():
        return {}
    with file.open(encoding="utf-8", newline="") as lines:
        return {
            (int(row["round"]), row["job"], row["resume"]): int(row["label"])
            for row in csv.DictReader(lines)
        }


def write_labels(file: Path, labels: Mapping[tuple[int, str, str], int]) -> None:
    """Replaces the file in one step, so an interruption cannot leave half of it."""
    draft = file.with_suffix(".tmp")
    with draft.open("w", encoding="utf-8", newline="") as lines:
        writer = csv.writer(lines, lineterminator="\n")
        writer.writerow(["round", "job", "resume", "label"])
        writer.writerows((*pair, label) for pair, label in sorted(labels.items()))
    draft.replace(file)
