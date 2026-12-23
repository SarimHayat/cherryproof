from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import auth, health
from app.core.config import get_settings
from app.core.rate_limit import RateLimiter


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    get_settings()  # stop at startup, not on the first request, if a setting is missing
    yield


async def validation_error(_: Request, error: Exception) -> JSONResponse:
    """FastAPI's default response repeats the submitted value, which may be a password."""
    assert isinstance(error, RequestValidationError)  # noqa: S101 (narrows the type)
    detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


def create_app() -> FastAPI:
    app = FastAPI(
        title="TalentMatch API",
        version="0.1.0",
        description="Scores describe relevance to a job description. "
        "They are not hiring recommendations.",
        lifespan=lifespan,
    )
    app.state.login_failures = RateLimiter(auth.FAILURE_WINDOW_SECONDS)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    return app


app = create_app()
