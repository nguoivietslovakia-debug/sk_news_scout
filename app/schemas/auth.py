"""Authentication request and response schemas."""

from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.user import User


class RegisterRequest(BaseModel):
    """Request payload for account registration."""

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    role: User.Role = User.Role.VIEWER

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email: str) -> str:
        """Normalize and lightly validate email address."""
        normalized = email.strip().lower()
        if "@" not in normalized:
            raise ValueError("Email must contain @")
        return normalized


class LoginRequest(BaseModel):
    """Request payload for login."""

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email: str) -> str:
        """Normalize email address."""
        return email.strip().lower()


class RefreshTokenRequest(BaseModel):
    """Request payload for refreshing tokens."""

    refresh_token: str = Field(..., min_length=1)


class UserTokenPayload(BaseModel):
    """User data returned with auth token responses."""

    id: UUID
    email: str
    role: User.Role


class TokenPairResponse(BaseModel):
    """Access and refresh token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserTokenPayload
