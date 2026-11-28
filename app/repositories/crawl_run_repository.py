"""Repository for crawl run records."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from app.config.constants import CrawlRunStatus
from app.models.crawl_run import CrawlRun
from app.repositories.base import Pagination


class CrawlRunRepository:
    """Database operations for crawl runs."""

    @staticmethod
    async def create_one(triggered_by: str = "beat") -> CrawlRun:
        """Create a running crawl run."""
        return await CrawlRun.create(triggered_by=triggered_by, stats={})

    @staticmethod
    async def get_list(pagination: Pagination) -> tuple[list[CrawlRun], int]:
        """Return paginated crawl runs."""
        query = CrawlRun.all()
        total = await query.count()
        rows = await query.offset(pagination.offset).limit(pagination.limit)
        return rows, total

    @staticmethod
    async def finish(
        crawl_run_id: UUID | str,
        status: CrawlRunStatus,
        stats: dict[str, Any],
        error_message: Optional[str] = None,
    ) -> None:
        """Mark a crawl run as finished."""
        await CrawlRun.filter(id=crawl_run_id).update(
            finished_at=datetime.utcnow(),
            status=status,
            stats=stats,
            error_message=error_message,
        )
