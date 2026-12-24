"""Opens a page for judging how well each resume fits each job.

Run from the project's folder:

    uv run python evaluation/label.py

It works only on this computer. Every answer is saved in labels.csv at once, so you can stop and
continue later.
"""

import re
from pathlib import Path
from threading import Lock

from cherryproof_nlp.evaluation.benchmark import (
    Benchmark,
    labelling_order,
    read_labels,
    write_labels,
)
from cherryproof_nlp.evaluation.documents import text_of
from cherryproof_nlp.evaluation.local_page import HTML, LocalPage, embed

HERE = Path(__file__).parent
PORT = 8765


def without_contact_details(text: str, key: dict) -> str:
    """Only what the person can do should count, so the name and contact details are left out."""
    digits = re.sub(r"\D", "", key["phone"] or "")

    def personal(line: str) -> bool:
        return (
            key["name"].casefold() in line.casefold()
            or bool(key["email"] and key["email"] in line)
            or bool(digits and digits in re.sub(r"\D", "", line))
        )

    return "\n".join(line for line in text.splitlines() if not personal(line)).strip()


class Labelling(LocalPage):
    def __init__(self, port: int, file: Path) -> None:
        super().__init__(port)
        self.file = file
        self.lock = Lock()
        self.benchmark = Benchmark.load(HERE)
        self.order = labelling_order(list(self.benchmark.jobs), list(self.benchmark.resumes))

    def get(self, path: str) -> tuple[bytes, str] | None:
        return (self.page().encode(), HTML) if path == "/" else None

    def page(self) -> str:
        labels = read_labels(self.file)
        key = self.benchmark.key["resumes"]
        data = {
            "order": self.order,
            "labels": [labels.get(pair) for pair in self.order],
            "jobs": self.benchmark.jobs,
            "resumes": {
                number: without_contact_details(text_of(text), key[number])
                for number, text in self.benchmark.resumes.items()
            },
        }
        return (HERE / "label.html").read_text("utf-8").replace("__DATA__", embed(data))

    def post(self, path: str, answer: object) -> None:
        if not isinstance(answer, dict):
            raise ValueError("This could not be read.")
        position, label = answer.get("position"), answer.get("label")
        if type(position) is not int or not 0 <= position < len(self.order):
            raise ValueError("There is no such pair.")
        if type(label) is not int or not 0 <= label <= 3:
            raise ValueError("A label is 0, 1, 2 or 3.")
        with self.lock:
            labels = read_labels(self.file)
            labels[self.order[position]] = label
            write_labels(self.file, labels)


def main() -> None:
    page = Labelling(PORT, HERE / "labels.csv")
    page.run("Stopped. Your answers are in evaluation/labels.csv.")


if __name__ == "__main__":
    main()
