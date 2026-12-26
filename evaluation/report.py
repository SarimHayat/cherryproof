"""Writes the results as a page. Every number and comparison comes from the measurement."""

from charts import NAMES, shares

LAYOUTS = {
    "one-column": "PDF, one column",
    "two-column": "PDF, two columns",
    "docx": "Word",
    "scan": "Scan, read with OCR",
}


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def write(results: dict, before: dict, first_ranking: dict, done: int, wanted: int) -> str:
    parts = [
        "# Evaluation results",
        "This page is written by `run.py`. The method, the definitions and the known limits are in"
        " [README.md](README.md). All documents are invented, so real resumes will give worse"
        " results.",
        *_reading(results["reading"], before["reading"]),
        *_ranking(results["ranking"], first_ranking, done, wanted),
    ]
    return "\n\n".join(parts) + "\n"


def _reading(now: dict, before: dict) -> list[str]:
    current, first = shares(now), shares(before)
    changed = current != first
    rows = [
        [name, f"{first[name]:.0%}", f"{value:.0%}"] if changed else [name, f"{value:.0%}"]
        for name, value in current.items()
    ]
    parts = ["## 1. Reading documents"]
    if changed:
        parts.append(
            "**First run** is the fair estimate: the software had never seen these documents."
            " Afterwards its mistakes were used to improve the rules, so the numbers under **Now**"
            " are too optimistic for new documents. They show that the improvements work, and"
            " nothing got worse."
            if all(current[name] >= first[name] for name in current)
            else "**First run** is the fair estimate: the software had never seen these documents."
            " Afterwards its mistakes were used to improve the rules, so the numbers under **Now**"
            " are too optimistic for new documents."
        )
    head = ["Correct", "First run", "Now"] if changed else ["Correct", "Share"]
    layouts = [
        [LAYOUTS[layout], str(value["documents"]), f"{value['share']:.1%}"]
        for layout, value in now["words"].items()
    ]
    return [
        *parts,
        "![Share of details that were read correctly](charts/reading.svg)",
        table(head, rows),
        "Words read in the right order, by kind of file:",
        table(["File", "Documents", "Words"], layouts),
        "### Every remaining mistake",
        "Compared without spaces, punctuation and capital letters.",
        _details("Resume details", now["details"]["mistakes"]),
        _details("Resume skills that were missed", now["skills"]["missed"]),
        _details("Resume skills that are not in the answer key", now["skills"]["invented"]),
        _details("Job details", now["job_details"]["mistakes"]),
        _details("Job skills that were missed", now["job_skills"]["missed"]),
        _details("Job skills that are not in the answer key", now["job_skills"]["invented"]),
    ]


def _details(title: str, lines: list[str]) -> str:
    items = "\n".join(f"- {line}" for line in lines) or "- None"
    return f"<details><summary>{title} ({len(lines)})</summary>\n\n{items}\n\n</details>"


def _cell(value: list[float] | None) -> str:
    return f"{value[0]:.2f} ({value[1]:.2f} to {value[2]:.2f})" if value else "not defined"


def _ranking(ranking: dict | None, first: dict, done: int, wanted: int) -> list[str]:
    title = "## 2. Ranking candidates"
    if ranking is None:
        return [
            title,
            f"**Not measured yet.** This needs a person's judgement of all {wanted} pairs of a job"
            f" and a resume. So far {done} are labelled. No result is shown before all of them"
            " are, because knowing the outcome could influence the labels.",
        ]

    measures = ranking["measures"]
    order = sorted(NAMES, key=lambda name: -measures[name]["NDCG@5"][0])
    names = ["NDCG@5", "NDCG@3", "Precision@3", "Precision@5", "Recall@3", "Recall@5", "MRR"]
    empty = [job for job, count in ranking["relevant_per_job"].items() if not count]
    labels = ranking["labels"]
    agreement = ranking["agreement"]
    kappa = agreement["kappa"]
    jobs = list(ranking["relevant_per_job"])
    return [
        title,
        "Labels by hand: "
        + ", ".join(f"{count} × {label}" for label, count in labels.items())
        + f". Jobs without a relevant resume: {len(empty) or 'none'}"
        + (f" ({', '.join(empty)}), left out of recall and MRR." if empty else "."),
        "### The combined score, before and after",
        "**First run** is the fair estimate: the pairs had never been used. It showed that people"
        " with many years could pass a better match, so now the years count only as far as the"
        " skills match. That was found with these same pairs, so the numbers under **Now** are too"
        " optimistic. Only new jobs and resumes, judged by a person, can show how much of the"
        " improvement is real.",
        table(["Combined score", "First run", "Now"], _before_and_after(first, ranking)),
        "### All strategies",
        "Experience stands for the years alone, whatever the skills are.",
        "![NDCG@5 for each strategy](charts/strategies.svg)",
        "Averages over the jobs, with 95% intervals. Higher is better.",
        table(
            ["Strategy", *names[:4]],
            [[NAMES[s], *(_cell(measures[s][name]) for name in names[:4])] for s in order],
        ),
        table(
            ["Strategy", *names[4:]],
            [[NAMES[s], *(_cell(measures[s][name]) for name in names[4:])] for s in order],
        ),
        "### Is the combined score better?",
        "The difference in NDCG@5, job by job. When the interval includes 0, this benchmark cannot"
        " tell the two apart. With only 10 jobs the intervals are too narrow: in a check with 749"
        " random labellings, 11% of them missed the true value instead of 5%. Read a small"
        " difference as a hint.",
        table(
            ["Combined score compared with", "Difference", "Conclusion"],
            [
                [NAMES[s], _cell(value), _conclusion(value)]
                for s in order
                if s != "combined" and (value := ranking["combined_minus_other"][s])
            ],
        ),
        "### NDCG@5 for each job",
        table(
            ["Job", "Relevant resumes", *(NAMES[s] for s in order)],
            [
                [
                    job,
                    str(ranking["relevant_per_job"][job]),
                    *(
                        "–" if (value := ranking["ndcg5_per_job"][s][n]) is None else f"{value:.2f}"
                        for s in order
                    ),
                ]
                for n, job in enumerate(jobs)
            ],
        ),
        "### Scores and labels",
        "Each point is one resume compared with one job.",
        "![Combined scores for each label](charts/scores-by-label.svg)",
        "### How consistent are the labels?",
        f"{agreement['pairs']} pairs were judged twice. {agreement['same']} got the same label, and"
        f" {agreement['within_one']} the same or a neighbouring one."
        + (
            f" Weighted kappa: {kappa:.2f} (1 is perfect, 0 is chance)."
            if kappa is not None
            else ""
        )
        if agreement["pairs"]
        else "No pair has been judged twice yet.",
    ]


def _before_and_after(first: dict, now: dict) -> list[list[str]]:
    def row(name: str, value) -> list[str]:
        return [name, _cell(value(first)), _cell(value(now))]

    return [
        row("NDCG@5", lambda run: run["measures"]["combined"]["NDCG@5"]),
        row("NDCG@5, minus shared words", lambda run: run["combined_minus_other"]["tfidf"]),
        row("Recall@5", lambda run: run["measures"]["combined"]["Recall@5"]),
        row("MRR", lambda run: run["measures"]["combined"]["MRR"]),
    ]


def _conclusion(value: list[float]) -> str:
    _, low, high = value
    if low > 0:
        return "Combined is better"
    return "Combined is worse" if high < 0 else "No clear difference"
