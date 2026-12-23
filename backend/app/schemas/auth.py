import uuid
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)


def _clean_email(value: object) -> object:
    return value.strip().lower() if isinstance(value, str) else value


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("must not contain control characters")
    return value


Email = Annotated[EmailStr, BeforeValidator(_clean_email)]
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_printable),
]


class RegisterRequest(BaseModel):
    email: Email
    # Length matters more than forced symbols. The maximum stops oversized hashing work.
    password: str = Field(min_length=12, max_length=128)
    full_name: Name


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str


class SessionResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (not a password)
    expires_in: int = Field(description="Seconds until the access token expires")
    user: UserResponse
