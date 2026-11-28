"""Repository for source records."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from tortoise.expressions import Q

from app.config.constants import SourceType
from app.models.source import Source
from app.repositories.base import Pagination


class SourceRepository:
    """Database operations for sources."""

    @staticmethod
    async def create_one(data: dict[str, Any]) -> Source:
        """Create one source."""
        return await Source.create(**data)

    @staticmethod
    async def get_one(source_id: UUID | str) -> Optional[Source]:
        """Return one source by ID."""
        return await Source.get_or_none(id=source_id)

    @staticmethod
    async def get_list(
        pagination: Pagination,
        active: Optional[bool] = None,
        source_type: Optional[SourceType] = None,
        search_query: Optional[str] = None,
    ) -> tuple[list[Source], int]:
        """Return paginated sources."""
        query = Source.all()
        if active is not None:
            query = query.filter(active=active)
        if source_type is not None:
            query = query.filter(source_type=source_type)
        if search_query:
            query = query.filter(Q(name__icontains=search_query) | Q(url__icontains=search_query))
        total = await query.count()
        rows = await query.offset(pagination.offset).limit(pagination.limit)
        return rows, total

    @staticmethod
    async def get_active() -> list[Source]:
        """Return all active sources."""
        return await Source.filter(active=True)

    @staticmethod
    async def update(source_id: UUID | str, data: dict[str, Any]) -> Optional[Source]:
        """Update one source and return it."""
        source = await Source.get_or_none(id=source_id)
        if source is None:
            return None
        for key, value in data.items():
            setattr(source, key, value)
        await source.save()
        return source

    @staticmethod
    async def mark_crawled(source_id: UUID | str, crawled_at: datetime) -> None:
        """Update the source last crawled timestamp."""
        await Source.filter(id=source_id).update(last_crawled_at=crawled_at)
