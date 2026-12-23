"""A small web page that only this computer can open, for entering answers by hand."""

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HTML = "text/html; charset=utf-8"
TEXT = "text/plain; charset=utf-8"


class LocalPage(ThreadingHTTPServer):
    max_bytes = 1000

    def __init__(self, port: int) -> None:
        super().__init__(("127.0.0.1", port), _Handler)

    def get(self, path: str) -> tuple[bytes, str] | None:
        """Return the content and its type, or None when there is nothing at this address."""
        raise NotImplementedError

    def post(self, path: str, answer: object) -> None:
        """Save an answer. Raise ValueError, with a message for the person, when it is wrong."""
        raise NotImplementedError

    def run(self, farewell: str) -> None:
        address = f"http://127.0.0.1:{self.server_port}"
        print(f"Open {address}. Press Ctrl+C here to stop.")
        webbrowser.open(address)
        try:
            self.serve_forever()
        except KeyboardInterrupt:
            print(farewell)


def embed(data: object) -> str:
    """JSON that cannot end the script element it is placed in."""
    return json.dumps(data).replace("<", "\\u003c")


class _Handler(BaseHTTPRequestHandler):
    server: LocalPage

    def _allowed(self) -> bool:
        # Another website could point its own name at this computer to reach this page.
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _reply(self, status: int, body: bytes = b"", kind: str = TEXT) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if not self._allowed():
            self._reply(403)
            return
        found = self.server.get(self.path)
        if found is None:
            self._reply(404)
        else:
            self._reply(200, *found)

    def do_POST(self) -> None:
        # Browsers do not let other websites send this content type without asking first.
        if not self._allowed() or self.headers.get("Content-Type") != "application/json":
            self._reply(403)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 <= size <= self.server.max_bytes:
                raise ValueError("This is too long to save.")
            self.server.post(self.path, json.loads(self.rfile.read(size)))
        except json.JSONDecodeError:
            self._reply(400, b"This could not be read.")
        except ValueError as error:
            self._reply(400, str(error).encode())
        else:
            self._reply(204)

    def log_message(self, *_: object) -> None:
        """Keep the terminal quiet."""
