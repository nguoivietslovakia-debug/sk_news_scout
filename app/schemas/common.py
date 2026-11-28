"""Common API schemas."""

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class SuccessResponse(BaseModel, Generic[T]):
    """Consistent success response wrapper."""

    success: bool = True
    message: str = "OK"
    data: T
    meta: Optional[dict[str, Any]] = None


class ErrorResponse(BaseModel):
    """Consistent error response wrapper."""

    success: bool = False
    message: str


class PaginationMeta(BaseModel):
    """Pagination metadata for list responses."""

    page: int
    size: int
    total: int


class PaginationParams(BaseModel):
    """Pagination query parameters."""

    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        """Return database offset."""
        return (self.page - 1) * self.size
