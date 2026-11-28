"""Crawl admin API schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.config.constants import CrawlRunStatus


class CrawlRunResponse(BaseModel):
    """Crawl run response schema."""

    id: UUID
    started_at: datetime
    finished_at: datetime | None
    status: CrawlRunStatus
    triggered_by: str
    stats: dict[str, Any]
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
