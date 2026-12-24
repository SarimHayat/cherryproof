"""Processes uploaded resumes one at a time, in the background of the API process."""

import logging
from threading import Event, Thread

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_engine
from app.services import resumes
from app.worker.reader import DocumentReader

logger = logging.getLogger(__name__)
IDLE_SECONDS = 5


class ResumeWorker:
    def __init__(self) -> None:
        self._wake = Event()
        self._stopping = Event()
        self._thread = Thread(target=self._run, name="resume-worker", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def notify(self) -> None:
        """Say that something was uploaded, so it is picked up immediately."""
        self._wake.set()

    def stop(self) -> None:
        self._stopping.set()
        self._wake.set()
        self._thread.join(timeout=10)

    def _run(self) -> None:
        settings = get_settings()
        reader = DocumentReader(
            settings.tessdata_dir,
            settings.parse_timeout_seconds,
            model=settings.reader_model_dir,
        )
        recovered = False
        try:
            while not self._stopping.is_set():
                try:
                    with Session(get_engine()) as db:
                        if not recovered:
                            resumes.recover_interrupted(db)
                            recovered = True
                        resume_id = resumes.claim_next(db)
                        if resume_id:
                            resumes.process(db, resume_id, reader)
                            continue
                except Exception as error:
                    # For example, the database is restarting. Try again shortly.
                    logger.error("Resume worker problem: %s", type(error).__name__)
                self._wake.wait(IDLE_SECONDS)
                self._wake.clear()
        finally:
            reader.close()
