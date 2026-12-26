import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import Thread

from cherryproof_nlp.matching import ModelMissingError, SentenceModel
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import (
    agenda,
    analytics,
    applications,
    assistant,
    auth,
    candidates,
    health,
    hiring,
    jobs,
    matching,
    messages,
    resumes,
)
from app.core.body_limit import BodyLimitMiddleware
from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.core.response_headers import ResponseHeadersMiddleware
from app.services.question_model import QuestionModel
from app.services.shortlist_pdf import write_pdf
from app.worker.reader import HelperProcess, draw_page
from app.worker.runner import ResumeWorker

logger = logging.getLogger(__name__)

# Room for a full batch: 20 files of 10 MB, plus the form around them.
MAX_REQUEST_BYTES = 210 * 1024 * 1024
DRAW_TIMEOUT_SECONDS = 20
PDF_TIMEOUT_SECONDS = 60


def _warm_up(model: SentenceModel) -> None:
    """Load the language model in the background, so the first match does not have to wait."""
    try:
        model.load()
    except ModelMissingError:
        logger.warning("No language model. Run: uv run python scripts/download_model.py")
    except Exception:
        logger.exception("The language model could not be loaded")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()  # stop at startup, not on the first request, if one is missing
    if settings.environment == "test":
        yield  # tests process resumes themselves, one step at a time
        app.state.page_drawer.close()
        app.state.pdf_writer.close()
        return
    app.state.worker.start()
    Thread(target=_warm_up, args=[app.state.language_model], daemon=True).start()
    yield
    app.state.page_drawer.close()
    app.state.pdf_writer.close()
    app.state.worker.stop()
    if app.state.question_model:
        app.state.question_model.close()


async def validation_error(_: Request, error: Exception) -> JSONResponse:
    """FastAPI's default response repeats the submitted value, which may be a password."""
    assert isinstance(error, RequestValidationError)  # noqa: S101 (narrows the type)
    detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Cherryproof API",
        version="1.1.0",
        description="Scores describe relevance to a job description. "
        "They are not hiring recommendations.",
        lifespan=lifespan,
        # The interactive pages load scripts from another website. On a public address those
        # would run beside a signed-in user.
        **({"docs_url": None, "redoc_url": None} if settings.environment == "production" else {}),
    )
    app.state.login_failures = RateLimiter(auth.FAILURE_WINDOW_SECONDS)
    app.state.registrations = RateLimiter(auth.REGISTRATION_WINDOW_SECONDS)
    app.state.worker = ResumeWorker()
    app.state.page_drawer = HelperProcess(draw_page, DRAW_TIMEOUT_SECONDS)
    app.state.pdf_writer = HelperProcess(write_pdf, PDF_TIMEOUT_SECONDS)
    app.state.language_model = SentenceModel(settings.model_dir)
    app.state.question_model = (
        QuestionModel(settings.ollama_url, settings.ollama_model) if settings.ollama_model else None
    )
    app.add_middleware(BodyLimitMiddleware, max_bytes=MAX_REQUEST_BYTES)
    app.add_middleware(ResponseHeadersMiddleware)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(resumes.router, prefix="/api/v1")
    app.include_router(candidates.router, prefix="/api/v1")
    app.include_router(jobs.router, prefix="/api/v1")
    app.include_router(matching.router, prefix="/api/v1")
    app.include_router(applications.router, prefix="/api/v1")
    app.include_router(hiring.router, prefix="/api/v1")
    app.include_router(agenda.router, prefix="/api/v1")
    app.include_router(messages.router, prefix="/api/v1")
    app.include_router(analytics.router, prefix="/api/v1")
    app.include_router(assistant.router, prefix="/api/v1")
    return app


app = create_app()
