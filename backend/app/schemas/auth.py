import uuid
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
)

from app.schemas.text import line


def _clean_email(value: object) -> object:
    return value.strip().lower() if isinstance(value, str) else value


Email = Annotated[EmailStr, BeforeValidator(_clean_email)]


# Length matters more than forced symbols. The maximum stops oversized hashing work.
NewPassword = Annotated[str, Field(min_length=12, max_length=128)]


class RegisterRequest(BaseModel):
    email: Email
    password: NewPassword
    full_name: line(200)


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdate(BaseModel):
    full_name: line(200)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: NewPassword


class AccountDeletion(BaseModel):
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
