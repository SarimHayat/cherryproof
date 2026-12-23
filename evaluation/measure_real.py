"""Measures how well real resumes are read, with the answers entered in real.py.

Run from the project's folder:

    uv run python evaluation/measure_real.py            # practice group, with every mistake
    uv run python evaluation/measure_real.py --final    # final group, totals only

Everything is written in the private folder. The totals contain no personal data.
"""

import argparse
import json
from datetime import date
from pathlib import Path

from talentmatch_nlp.evaluation.real_resumes import Measurement, RealResumes, measure
from talentmatch_nlp.matching import ENGINE_VERSION

HERE = Path(__file__).parent
PRIVATE = HERE.parent / "private"
TESSDATA = HERE.parent / ".local" / "tessdata"


def totals(result: Measurement) -> dict[str, list[int]]:
    """For each detail, how many were right and how many there were."""
    skills = result.skills
    rows = {
        name: [result.details.right[name], asked] for name, asked in result.details.asked.items()
    }
    rows["Skills: found"] = [skills.right, skills.right + len(skills.missed)]
    rows["Skills: right"] = [skills.right, skills.right + len(skills.invented)]
    return rows


def mistakes(result: Measurement) -> str:
    parts = ["# Mistakes in the practice group\n", "Contains personal data. Do not share it.\n"]
    for title, lines in (
        ("Could not be read", result.unreadable),
        ("Details", result.details.mistakes),
        ("Skills that were missed", result.skills.missed),
        ("Skills that are not in your answers", result.skills.invented),
    ):
        parts += [f"## {title} ({len(lines)})\n", *(f"- {line}" for line in lines), ""]
    return "\n".join(parts)


def run(folder: Path, group: str, tessdata: Path) -> str:
    """Measure one group, keep the totals, and return what to print."""
    real = RealResumes(folder)
    entries = real.load()
    members = [name for name, entry in entries.items() if entry["group"] == group]
    ready = [name for name in members if entries[name]["finished"]]
    if not ready:
        return "Nothing to measure yet. Finish some resumes in the form: evaluation/real.py"
    if group == "final" and len(ready) < len(members):
        missing = len(members) - len(ready)
        return (
            f"The final group still has {missing} unfinished. Finish every resume in the form "
            "first, because this group is only a fair test the first time."
        )

    result = measure(real, ready, entries, tessdata)
    history = folder / "runs.json"
    runs = json.loads(history.read_text("utf-8")) if history.is_file() else []
    earlier = sum(item["group"] == group for item in runs)
    rows = totals(result)
    runs.append(
        {
            "date": f"{date.today()}",
            "engine": ENGINE_VERSION,
            "group": group,
            "resumes": result.resumes,
            "could_not_be_read": len(result.unreadable),
            "right_and_total": rows,
        }
    )
    history.write_text(json.dumps(runs, indent=2) + "\n", "utf-8", newline="\n")

    lines = [f"Resumes: {result.resumes}. Could not be read: {len(result.unreadable)}.", ""]
    for name, (right, total) in rows.items():
        share = f"{right / total:4.0%}" if total else "   -"
        lines.append(f"{name:<15} {share}   {right} of {total}")
    lines.append("")
    if group == "practice":
        (folder / "mistakes.md").write_text(mistakes(result), "utf-8", newline="\n")
        lines.append("Every mistake is listed in private/mistakes.md.")
    elif earlier:
        lines.append(f"This group was measured {earlier} time(s) before. Report the first result.")
    else:
        lines.append("This is the fair result. Later runs of this group are not.")
    if result.resumes < 10:
        lines.append("With fewer than 10 resumes, these numbers can change a lot by chance.")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", action="store_true", help="measure the final group")
    parser.add_argument("--tessdata", type=Path, default=TESSDATA)
    options = parser.parse_args()
    print(run(PRIVATE, "final" if options.final else "practice", options.tessdata))


if __name__ == "__main__":
    main()
