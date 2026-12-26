"""Draws the charts for the report."""

from pathlib import Path

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402

INK, MUTED, LINE, SURFACE = "#1b2140", "#5b6280", "#dfe2ee", "#ffffff"
VIOLET, QUIET = "#7b5be0", "#a9aec4"
NAMES = {
    "combined": "Combined score",
    "skills": "Skills",
    "semantic": "Meaning",
    "experience": "Experience",
    "tfidf": "Shared words (TF-IDF)",
    "random": "Random order",
}

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans"],
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "svg.hashsalt": "cherryproof",  # the same results give the same file
    }
)


def draw(results: dict, before: dict, first_ranking: dict, folder: Path) -> None:
    folder.mkdir(exist_ok=True)
    _reading(results["reading"], before["reading"], folder / "reading.svg")
    if results["ranking"]:
        _strategies(results["ranking"], first_ranking, folder / "strategies.svg")
        _by_label(results["ranking"], folder / "scores-by-label.svg")


def shares(reading: dict) -> dict[str, float]:
    """Every reading result as a share from 0 to 1, in the order of the report."""

    def share(part: dict, *names: str) -> float:
        return sum(part["right"][n] for n in names) / sum(part["asked"][n] for n in names)

    details, jobs = reading["details"], reading["job_details"]
    words = reading["words"].values()
    documents = sum(layout["documents"] for layout in words)
    return {
        "Words of the text": sum(x["share"] * x["documents"] for x in words) / documents,
        "Name, email and phone": share(details, "Name", "Email", "Phone"),
        "Job titles": share(details, "Job title"),
        "Employers": share(details, "Company"),
        "Job dates": share(details, "Start", "End"),
        "Degrees": share(details, "Degree"),
        "Institutions": share(details, "Institution"),
        "Resume skills: found": reading["skills"]["recall"],
        "Resume skills: right": reading["skills"]["precision"],
        "Job skills: found": reading["job_skills"]["recall"],
        "Job skills: right": reading["job_skills"]["precision"],
        "Required or preferred": share(jobs, "Required or preferred"),
    }


def _plain(axes: Axes) -> None:
    axes.spines[:].set_visible(False)
    axes.tick_params(length=0)
    axes.set_axisbelow(True)


def _save(figure: plt.Figure, file: Path) -> None:
    figure.savefig(file, metadata={"Date": None}, bbox_inches="tight", pad_inches=0.2)
    plt.close(figure)


def _reading(now: dict, before: dict, file: Path) -> None:
    current, first = shares(now), shares(before)
    names = list(current)
    figure, axes = plt.subplots(figsize=(8, 5))
    rows = range(len(names))
    axes.barh(rows, [current[n] * 100 for n in names], height=0.5, color=VIOLET, label="Now")
    if current != first:
        axes.scatter(
            [first[n] * 100 for n in names],
            rows,
            s=46,
            facecolor=SURFACE,
            edgecolor=INK,
            linewidth=1.6,
            zorder=3,
            label="First run",
        )
        axes.legend(
            loc="lower left", bbox_to_anchor=(0, 1), ncols=2, frameon=False, borderaxespad=0.2
        )
    for row, name in zip(rows, names, strict=True):
        axes.text(103, row, f"{current[name]:.0%}", va="center")
    axes.set_yticks(rows, names)
    axes.invert_yaxis()
    axes.set_xlim(0, 110)
    axes.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    axes.grid(axis="x", color=LINE, linewidth=1)
    _plain(axes)
    _save(figure, file)


def _strategies(ranking: dict, first: dict, file: Path) -> None:
    values = {name: ranking["measures"][name]["NDCG@5"] for name in NAMES}
    order = sorted(NAMES, key=lambda name: -values[name][0])
    figure, axes = plt.subplots(figsize=(8, 3.4))
    for row, name in enumerate(order):
        mean, low, high = values[name]
        axes.barh(row, mean, height=0.5, color=VIOLET if name == "combined" else QUIET)
        axes.plot([low, high], [row, row], color=INK, linewidth=1.6, solid_capstyle="round")
        axes.text(1.03, row, f"{mean:.2f}", va="center")
    axes.scatter(
        [first["measures"]["combined"]["NDCG@5"][0]],
        [order.index("combined")],
        s=46,
        facecolor=SURFACE,
        edgecolor=INK,
        linewidth=1.6,
        zorder=3,
        label="Combined score, first run",
    )
    axes.legend(loc="lower left", bbox_to_anchor=(0, 1), frameon=False, borderaxespad=0.2)
    axes.set_yticks(range(len(order)), [NAMES[name] for name in order])
    axes.invert_yaxis()
    axes.set_xlim(0, 1.1)
    axes.set_xticks([0, 0.25, 0.5, 0.75, 1])
    axes.set_xlabel("NDCG@5. The dark line is the 95% interval.")
    axes.grid(axis="x", color=LINE, linewidth=1)
    _plain(axes)
    _save(figure, file)


def _by_label(ranking: dict, file: Path) -> None:
    names = ("0 Not suitable", "1 Weak", "2 Good", "3 Strong")
    figure, axes = plt.subplots(figsize=(8, 3.2))
    for row in range(4):
        scores = ranking["combined_scores_by_label"][str(row)]
        # Spread points a little, in a fixed pattern, so equal scores stay visible.
        heights = [row + ((index * 7) % 11 - 5) / 22 for index in range(len(scores))]
        axes.scatter(
            [score * 100 for score in scores],
            heights,
            s=30,
            color=VIOLET,
            alpha=0.75,
            edgecolor=SURFACE,
            linewidth=0.8,
        )
    axes.set_yticks(range(4), names)
    axes.set_xlim(0, 100)
    axes.set_xlabel("Combined score")
    axes.grid(axis="x", color=LINE, linewidth=1)
    _plain(axes)
    _save(figure, file)
