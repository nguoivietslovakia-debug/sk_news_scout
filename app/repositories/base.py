"""Shared repository helpers."""

from pydantic import BaseModel, Field


class Pagination(BaseModel):
    """Database pagination helper."""

    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        """Return offset for paginated queries."""
        return (self.page - 1) * self.size

    @property
    def limit(self) -> int:
        """Return page size."""
        return self.size
