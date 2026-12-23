"""Opens a page for judging how well each resume fits each job.

Run from the project's folder:

    uv run python evaluation/label.py

It works only on this computer. Every answer is saved in labels.csv at once, so you can stop and
continue later.
"""

import json
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from talentmatch_nlp.evaluation.benchmark import (
    Benchmark,
    labelling_order,
    read_labels,
    write_labels,
)
from talentmatch_nlp.evaluation.documents import text_of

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


class Labelling(ThreadingHTTPServer):
    def __init__(self, port: int, file: Path) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.file = file
        self.lock = Lock()
        self.benchmark = Benchmark.load(HERE)
        self.order = labelling_order(list(self.benchmark.jobs), list(self.benchmark.resumes))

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
        embedded = json.dumps(data).replace("<", "\\u003c")
        return (HERE / "label.html").read_text("utf-8").replace("__DATA__", embedded)

    def save(self, position: int, label: int) -> None:
        with self.lock:
            labels = read_labels(self.file)
            labels[self.order[position]] = label
            write_labels(self.file, labels)


class Handler(BaseHTTPRequestHandler):
    server: Labelling

    def _allowed(self) -> bool:
        # Another website could point its own name at this computer to reach this page.
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _reply(self, status: int, body: str = "", kind: str = "text/plain") -> None:
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if not self._allowed():
            self._reply(403)
        elif self.path == "/":
            self._reply(200, self.server.page(), "text/html")
        else:
            self._reply(404)

    def do_POST(self) -> None:
        # Browsers do not let other websites send this content type without asking first.
        if not self._allowed() or self.headers.get("Content-Type") != "application/json":
            self._reply(403)
            return
        try:
            size = min(int(self.headers.get("Content-Length", 0)), 1000)
            answer = json.loads(self.rfile.read(size))
            position, label = answer["position"], answer["label"]
            valid = type(position) is int and type(label) is int
            valid = valid and 0 <= position < len(self.server.order) and 0 <= label <= 3
        except (ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            self._reply(400)
            return
        self.server.save(position, label)
        self._reply(204)

    def log_message(self, *_: object) -> None:
        """Keep the terminal quiet."""


def main() -> None:
    server = Labelling(PORT, HERE / "labels.csv")
    address = f"http://127.0.0.1:{PORT}"
    print(f"Open {address} to label. Press Ctrl+C here to stop.")
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped. Your answers are in evaluation/labels.csv.")


if __name__ == "__main__":
    main()
