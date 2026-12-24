"""Opens a form for entering the correct details of real resumes.

Put PDF and Word files in private/resumes, then run from the project's folder:

    uv run python evaluation/real.py

It works only on this computer. Git ignores the private folder. The form never shows what the
software read, because that would influence the answers.
"""

import os
import webbrowser
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlsplit

import pymupdf
from cherryproof_nlp.evaluation.local_page import HTML, LocalPage, embed
from cherryproof_nlp.evaluation.real_resumes import RealResumes
from cherryproof_nlp.parsing import DocumentError, detect_kind, render_page
from cherryproof_nlp.parsing.pdf import MAX_PAGES

HERE = Path(__file__).parent
PRIVATE = HERE.parent / "private"
PORT = 8766


def page_count(data: bytes) -> int:
    """How many pages can be shown as pictures. Word files have none."""
    if detect_kind(data) != "pdf":
        return 0
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            return 0 if document.needs_pass else min(document.page_count, MAX_PAGES)
    except (RuntimeError, ValueError):
        return 0


class RealForm(LocalPage):
    max_bytes = 200_000

    def __init__(self, port: int, folder: Path) -> None:
        super().__init__(port)
        self.real = RealResumes(folder)
        self.real.prepare()
        self.lock = Lock()

    def get(self, path: str) -> tuple[bytes, str] | None:
        address = urlsplit(path)
        if address.path == "/":
            return self.page().encode(), HTML
        if address.path == "/page":
            query = parse_qs(address.query)
            file = self.document(query.get("name", [""])[0])
            number = query.get("number", [""])[0]
            if file and number.isdecimal():
                try:
                    return render_page(file.read_bytes(), int(number)), "image/png"
                except DocumentError:
                    return None
        return None

    def post(self, path: str, answer: object) -> None:
        name = answer.get("file") if isinstance(answer, dict) else None
        file = self.document(name)
        if file is None:
            raise ValueError("This resume is no longer in the folder.")
        if path == "/open":
            try:
                open_file(file)
            except OSError as error:
                raise ValueError("No program on this computer could open this file.") from error
        elif path == "/save":
            with self.lock:
                self.real.save(file.name, answer)
        else:
            raise ValueError("There is nothing at this address.")

    def document(self, name: object) -> Path | None:
        """Only files that are listed can be opened, whatever name was asked for."""
        return self.real.documents / name if name in self.real.names() else None

    def page(self) -> str:
        with self.lock:
            entries = self.real.load()
        data = {
            "folder": str(self.real.documents.resolve()),
            "resumes": [
                {
                    "file": name,
                    "pages": page_count((self.real.documents / name).read_bytes()),
                    # The group stays hidden, so both get the same care.
                    "answer": {key: value for key, value in entry.items() if key != "group"},
                }
                for name, entry in entries.items()
            ],
        }
        return (HERE / "real.html").read_text("utf-8").replace("__DATA__", embed(data))


def open_file(file: Path) -> None:
    """Show the document in the program this computer uses for it."""
    if hasattr(os, "startfile"):
        os.startfile(file)  # noqa: S606 - a file the person put in the folder and clicked on
    else:
        webbrowser.open(file.resolve().as_uri())


def main() -> None:
    form = RealForm(PORT, PRIVATE)
    print(f"Put resumes in {form.real.documents.resolve()}")
    form.run("Stopped. Your answers are in private/answers.")


if __name__ == "__main__":
    main()
