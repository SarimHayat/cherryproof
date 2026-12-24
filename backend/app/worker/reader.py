"""Reads and draws documents in a separate process.

Uploaded files are untrusted. If one makes the PDF library crash or run forever, only the helper
process is lost: the API keeps running and the file is marked as failed.
"""

import multiprocessing
import signal
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

from cherryproof_nlp.extraction import NeuralTagger, ResumeProfile, extract_profile
from cherryproof_nlp.parsing import ParsedDocument, parse_document, render_page

from app.services.resumes import ReadTimeoutError


def read_document(
    data: bytes, tessdata: Path, model: Path | None = None
) -> tuple[ParsedDocument, ResumeProfile]:
    document = parse_document(data, tessdata)
    return document, extract_profile(document.text, document.used_ocr, _tagger(model))


@lru_cache(maxsize=1)
def _tagger(folder: Path | None) -> NeuralTagger | None:
    """Kept in memory by the helper process. Without the model's files, the rules do the work."""
    if folder is None or not (folder / "model.safetensors").is_file():
        return None
    return NeuralTagger(folder)


def draw_page(path: Path, number: int) -> bytes:
    return render_page(path.read_bytes(), number)


def _ignore_ctrl_c() -> None:
    """Ctrl+C reaches the helper too. Dying from it could leave the server waiting on a lock."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    if hasattr(signal, "SIGBREAK"):  # Windows only
        signal.signal(signal.SIGBREAK, signal.SIG_IGN)


class HelperProcess:
    """Runs one function in another process, one call at a time."""

    def __init__(self, task: Callable[..., Any], timeout_seconds: float):
        self._task = task
        self._timeout = timeout_seconds
        self._lock = Lock()
        self._pool = None

    def run(self, *args) -> Any:
        with self._lock:
            if self._pool is None:
                # "spawn" starts clean everywhere. Replacing the helper now and then limits leaks.
                self._pool = multiprocessing.get_context("spawn").Pool(
                    1, _ignore_ctrl_c, maxtasksperchild=50
                )
            try:
                return self._pool.apply_async(self._task, args).get(self._timeout)
            except multiprocessing.TimeoutError as error:
                self.close()
                raise ReadTimeoutError from error

    def close(self) -> None:
        if self._pool is not None:
            self._pool.terminate()
            self._pool.join()
            self._pool = None


class DocumentReader(HelperProcess):
    def __init__(
        self,
        tessdata: Path,
        timeout_seconds: float,
        task=read_document,
        model: Path | None = None,
    ):
        super().__init__(task, timeout_seconds)
        self._tessdata = tessdata
        self._model = model

    def __call__(self, data: bytes) -> tuple[ParsedDocument, ResumeProfile]:
        return self.run(data, self._tessdata, self._model)
