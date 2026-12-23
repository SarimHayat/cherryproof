"""Reads documents in a separate process.

Uploaded files are untrusted. If one makes the PDF library crash or run forever, only the helper
process is lost: the API keeps running and the file is marked as failed.
"""

import multiprocessing
import signal
from pathlib import Path

from talentmatch_nlp.extraction import ResumeProfile, extract_profile
from talentmatch_nlp.parsing import ParsedDocument, parse_document

from app.services.resumes import ReadTimeoutError


def read_document(data: bytes, tessdata: Path) -> tuple[ParsedDocument, ResumeProfile]:
    document = parse_document(data, tessdata)
    return document, extract_profile(document.text, document.used_ocr)


def _ignore_ctrl_c() -> None:
    """Ctrl+C reaches the helper too. Dying from it could leave the server waiting on a lock."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    if hasattr(signal, "SIGBREAK"):  # Windows only
        signal.signal(signal.SIGBREAK, signal.SIG_IGN)


class DocumentReader:
    def __init__(self, tessdata: Path, timeout_seconds: float, task=read_document):
        self._tessdata = tessdata
        self._timeout = timeout_seconds
        self._task = task
        self._pool = None

    def __call__(self, data: bytes) -> tuple[ParsedDocument, ResumeProfile]:
        if self._pool is None:
            # "spawn" starts clean everywhere. Replacing the helper now and then limits leaks.
            self._pool = multiprocessing.get_context("spawn").Pool(
                1, _ignore_ctrl_c, maxtasksperchild=50
            )
        try:
            return self._pool.apply_async(self._task, (data, self._tessdata)).get(self._timeout)
        except multiprocessing.TimeoutError as error:
            self.close()
            raise ReadTimeoutError from error

    def close(self) -> None:
        if self._pool is not None:
            self._pool.terminate()
            self._pool.join()
            self._pool = None
