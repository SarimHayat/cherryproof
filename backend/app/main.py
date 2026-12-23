from fastapi import FastAPI

from app.api import health


def create_app() -> FastAPI:
    app = FastAPI(
        title="TalentMatch API",
        version="0.1.0",
        description="Scores describe relevance to a job description. "
        "They are not hiring recommendations.",
    )
    app.include_router(health.router, prefix="/api/v1")
    return app


app = create_app()
