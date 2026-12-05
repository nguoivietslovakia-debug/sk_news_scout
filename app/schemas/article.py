"""Article API schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.config.constants import Language, Priority, ProcessedStatus


class RawArticleResponse(BaseModel):
    """Private admin response for a raw article."""

    id: UUID
    source_id: UUID
    original_url: str
    title_original: str
    language: Language
    published_at: Optional[datetime]
    fetched_at: datetime
    crawl_run_id: Optional[UUID]


class ProcessedArticleResponse(BaseModel):
    """Public processed article response."""

    id: UUID
    raw_article_ids: list[UUID]
    language: Language
    title: str
    summary: str
    content: str
    content_html: str = ""
    images_generated: dict[str, Any]
    source_images: list[dict[str, Any]]
    categories: list[str]
    tags: list[str]
    priority: Priority
    needs_human_review: bool
    status: ProcessedStatus
    slug: str
    scores: dict[str, Any]
    seo_title: Optional[str]
    seo_description: Optional[str]
    flags: list[str]
    created_at: datetime
    published_at: Optional[datetime]


class ProcessedArticleAdminResponse(ProcessedArticleResponse):
    """Admin-only processed article response with internal recommendation metadata."""

    recommendation_what_happened: Optional[str] = None
    recommendation_impact: Optional[str] = None
    recommendation_publish: Optional[str] = None
    recommendation_reason: Optional[str] = None


class ProcessedArticleUpdateRequest(BaseModel):
    """Admin update payload for processed articles."""

    title: Optional[str] = Field(default=None, min_length=1)
    summary: Optional[str] = None
    content: Optional[str] = None
    images_generated: Optional[dict[str, Any]] = None
    source_images: Optional[list[dict[str, Any]]] = None
    categories: Optional[list[str]] = None
    tags: Optional[list[str]] = None
    priority: Optional[Priority] = None
    needs_human_review: Optional[bool] = None
    status: Optional[ProcessedStatus] = None
    slug: Optional[str] = Field(default=None, min_length=1, max_length=120)
    scores: Optional[dict[str, Any]] = None
    seo_title: Optional[str] = None
    seo_description: Optional[str] = None
    flags: Optional[list[str]] = None


class ProcessedArticleCoverImageRequest(BaseModel):
    """Admin request to select one processed article source image as cover."""

    image_id: str = Field(..., min_length=1)
