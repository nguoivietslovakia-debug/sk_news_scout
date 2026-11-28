"""User admin API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.models.user import User


class UserResponse(BaseModel):
    """User response schema."""

    id: UUID
    email: str
    role: User.Role
    active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserUpdateRequest(BaseModel):
    """User update request schema."""

    role: User.Role | None = None
    active: bool | None = None
