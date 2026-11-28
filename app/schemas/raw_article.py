"""Raw article admin API schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel

from app.config.constants import Language, RawRoutingDecision


class RawArticleImageResponse(BaseModel):
    """Verified source image metadata for an admin raw-article response."""

    id: UUID
    original_url: str
    resolved_url: str
    local_path: str
    public_url: str
    mime_type: str
    file_size: int
    width: int
    height: int
    alt_text: str
    caption: str
    position: int
    is_cover: bool


class RawArticleAdminResponse(BaseModel):
    """Admin response for a single raw article."""

    id: UUID
    source_id: UUID
    source_name: str
    original_url: str
    title_original: str
    source_categories: list[str]
    source_tags: list[str]
    source_images: list[RawArticleImageResponse]
    language: Language
    published_at: Optional[datetime]
    fetched_at: datetime
    crawl_run_id: Optional[UUID]
    routing_decision: Optional[RawRoutingDecision] = None
    routing_score: Optional[float] = None
    routing_score_payload: Optional[dict[str, Any]] = None
    rewrite_failure_reason: Optional[str] = None


class RawArticleRunGroup(BaseModel):
    """A crawl run with its first N raw articles and total count."""

    crawl_run_id: Optional[UUID]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    status: Optional[str]
    total_count: int
    articles: list[RawArticleAdminResponse]


class SourceRawArticleGroups(BaseModel):
    """All recent crawl-run groups for one source."""

    source_id: UUID
    source_name: str
    groups: list[RawArticleRunGroup]
