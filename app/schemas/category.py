"""Category API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CategoryResponse(BaseModel):
    """Category response schema."""

    id: UUID
    slug: str
    label_vi: str
    navigation_group: str
    active: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class CategoryCreateRequest(BaseModel):
    """Category create request."""

    slug: str = Field(..., min_length=1, max_length=64)
    label_vi: str = Field(..., min_length=1, max_length=120)
    navigation_group: str = Field(default="", max_length=120)
    active: bool = True


class CategoryUpdateRequest(BaseModel):
    """Category update request."""

    slug: str | None = Field(default=None, min_length=1, max_length=64)
    label_vi: str | None = Field(default=None, min_length=1, max_length=120)
    navigation_group: str | None = Field(default=None, max_length=120)
    active: bool | None = None
