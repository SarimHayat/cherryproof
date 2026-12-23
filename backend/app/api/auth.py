from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.core.security import create_access_token
from app.models import RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest, SessionResponse, UserResponse
from app.schemas.errors import ErrorResponse
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE = "talentmatch_session"
COOKIE_PATH = "/api/v1/auth"  # the browser sends the cookie nowhere else
SessionCookie = Annotated[str | None, Cookie(alias=COOKIE, include_in_schema=False)]

FAILURE_WINDOW_SECONDS = 15 * 60
FAILURES_PER_ACCOUNT = 10
FAILURES_PER_ADDRESS = 50


def _session_response(response: Response, session: RefreshToken, user: User) -> SessionResponse:
    response.headers["Cache-Control"] = "no-store"
    return SessionResponse(
        access_token=create_access_token(user.id, session.id),
        expires_in=get_settings().access_token_minutes * 60,
        user=UserResponse.model_validate(user),
    )


def _start_session(response: Response, db: DbSession, user: User) -> SessionResponse:
    settings = get_settings()
    session, token = auth.open_session(db, user)
    response.set_cookie(
        COOKIE,
        token,
        max_age=settings.session_days * 24 * 60 * 60,
        path=COOKIE_PATH,
        httponly=True,  # page scripts cannot read it
        samesite="strict",  # other websites cannot trigger requests with it
        secure=settings.environment == "production",
    )
    return _session_response(response, session, user)


@router.post(
    "/register", status_code=status.HTTP_201_CREATED, responses={409: {"model": ErrorResponse}}
)
def register(data: RegisterRequest, response: Response, db: DbSession) -> SessionResponse:
    """Create a recruiter account and sign in."""
    try:
        user = auth.register(db, data.email, data.password, data.full_name)
    except auth.EmailTakenError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An account with this email already exists."
        ) from None
    return _start_session(response, db, user)


@router.post("/login", responses={401: {"model": ErrorResponse}, 429: {"model": ErrorResponse}})
def login(
    data: LoginRequest, request: Request, response: Response, db: DbSession
) -> SessionResponse:
    limiter: RateLimiter = request.app.state.login_failures
    address = request.client.host if request.client else "unknown"
    account = f"{address} {data.email}"
    wait = max(
        limiter.retry_after(account, FAILURES_PER_ACCOUNT),
        limiter.retry_after(address, FAILURES_PER_ADDRESS),
    )
    if wait:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed sign-in attempts. Try again later.",
            headers={"Retry-After": str(wait)},
        )
    user = auth.authenticate(db, data.email, data.password)
    if user is None:
        limiter.record(account)
        limiter.record(address)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.")
    limiter.clear(account)
    return _start_session(response, db, user)


@router.post("/refresh", responses={401: {"model": ErrorResponse}})
def refresh(response: Response, db: DbSession, token: SessionCookie = None) -> SessionResponse:
    """Exchange the session cookie for a new access token."""
    found = auth.find_session(db, token) if token else None
    if found is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session has ended. Sign in again.")
    return _session_response(response, *found)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbSession, token: SessionCookie = None) -> None:
    """End this session. Other devices stay signed in."""
    if token:
        auth.close_session(db, token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH, httponly=True, samesite="strict")


@router.get("/me", responses={401: {"model": ErrorResponse}})
def me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)
