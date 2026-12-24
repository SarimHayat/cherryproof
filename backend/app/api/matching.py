import uuid
from dataclasses import asdict
from typing import Annotated, Literal

from cherryproof_nlp.matching import ModelMissingError, NothingToMatchError, Weights
from fastapi import APIRouter, HTTPException, Query, Request, status

from app.api.candidates import own_candidate
from app.api.deps import CurrentUser, DbSession
from app.api.jobs import own_job
from app.models import Decision, JobStatus
from app.schemas.errors import ErrorResponse
from app.schemas.matching import (
    Comparison,
    MatchDetail,
    MatchList,
    ScoringSettingsResponse,
    ScoringWeights,
)
from app.services import matching, scoring

router = APIRouter(tags=["matching"], responses={401: {"model": ErrorResponse}})
NOT_FOUND = {404: {"model": ErrorResponse}}
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.post(
    "/jobs/{job_id}/matches",
    responses=NOT_FOUND | {409: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
def match_candidates(
    job_id: uuid.UUID, request: Request, user: CurrentUser, db: DbSession, limit: Limit = 50
) -> MatchList:
    """Score the candidates whose score is missing or out of date, then return the ranking."""
    job = own_job(db, user, job_id)
    if job.status != JobStatus.OPEN:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Check the requirements and open this job first."
        )
    db.commit()  # do not keep a transaction open while the language model loads
    try:
        matching.run(db, job_id, user.id, request.app.state.language_model)
    except NothingToMatchError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This job has nothing your scoring weights can measure. "
            "Add requirements to the job, or change the weights.",
        ) from None
    except matching.JobGoneError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found.") from None
    except ModelMissingError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The language model is not installed. "
            "Run this in the project folder: uv run python scripts/download_model.py",
        ) from None
    return matching.ranking(db, own_job(db, user, job_id), limit, 0)


@router.get("/jobs/{job_id}/matches", responses=NOT_FOUND)
def list_matches(
    job_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    limit: Limit = 50,
    offset: Offset = 0,
    applicants_only: bool = False,
    decision: Decision | Literal["none"] | None = None,
    q: Annotated[str, Query(max_length=200)] = "",
) -> MatchList:
    """The ranking, or one list from it. "none" gives the people you have not decided about."""
    return matching.ranking(
        db,
        own_job(db, user, job_id),
        limit,
        offset,
        applicants_only=applicants_only,
        decision=decision,
        text=q,
    )


@router.get("/jobs/{job_id}/comparison", responses=NOT_FOUND)
def compare_candidates(
    job_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    candidate: Annotated[list[uuid.UUID], Query(min_length=2, max_length=4)],
) -> Comparison:
    """Compare two to four candidates on what one job asks for."""
    job = own_job(db, user, job_id)
    ids = list(dict.fromkeys(candidate))
    if len(ids) < 2:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose at least two different candidates."
        )
    return matching.compare(db, job, [own_candidate(db, user, key) for key in ids])


@router.get("/matches/{match_id}", responses=NOT_FOUND)
def get_match(match_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MatchDetail:
    """One score with the evidence behind every part of it."""
    detail = matching.find(db, user.id, match_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Match not found.")
    return detail


def _settings(db: DbSession, user: CurrentUser) -> ScoringSettingsResponse:
    return ScoringSettingsResponse(
        weights=ScoringWeights.model_validate(asdict(scoring.get_weights(db, user.id))),
        defaults=ScoringWeights.model_validate(asdict(Weights())),
    )


@router.get("/settings/scoring")
def get_scoring(user: CurrentUser, db: DbSession) -> ScoringSettingsResponse:
    return _settings(db, user)


@router.put("/settings/scoring")
def change_scoring(
    weights: ScoringWeights, user: CurrentUser, db: DbSession
) -> ScoringSettingsResponse:
    """Change the weights. Existing scores are then out of date until the next match."""
    scoring.set_weights(db, user.id, Weights(**weights.model_dump()))
    return _settings(db, user)
