"""Machine-to-machine integration endpoints (WordPress publication callback).

Audit 2026-12: WordPress pulls approved drafts from the public API but never
reports back, so SK Scout keeps them as `approved` forever and cannot tell what
is live, which risks duplicates. WordPress (a small mu-plugin or WPCode snippet,
see docs/WORDPRESS_INTEGRATION.md) now calls this endpoint after it creates a
post. Authentication: header `X-Integration-Key: <INTEGRATION_API_KEY>`.
"""

from datetime import datetime, timezone
from hmac import compare_digest
from typing import Optional

from fastapi import APIRouter, Header, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator

from app.api.responses import error_response, success_response
from app.config.constants import ProcessedStatus
from app.config.settings import settings
from app.models.article import ArticleProcessed
from app.models.publish_event import PublishEvent
from app.repositories.audit_repository import AuditLogRepository

router = APIRouter(prefix="/integrations", tags=["integrations"])


class PublishedCallback(BaseModel):
    """Body of the WordPress publication callback."""

    article_id: Optional[str] = None
    slug: Optional[str] = None
    wp_post_id: int = Field(..., ge=1)
    wp_url: str = Field(..., min_length=8, max_length=2000)

    @model_validator(mode="after")
    def require_reference(self) -> "PublishedCallback":
        if not (self.article_id or self.slug):
            raise ValueError("article_id or slug is required")
        return self


def _authorized(key: Optional[str]) -> bool:
    expected = settings.integration_api_key
    return bool(expected) and bool(key) and compare_digest(str(key), str(expected))


@router.post("/wordpress/published")
async def wordpress_published(
    payload: PublishedCallback,
    x_integration_key: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Mark a processed article as published on WordPress (idempotent)."""
    if not _authorized(x_integration_key):
        return error_response("Invalid integration key", status.HTTP_401_UNAUTHORIZED)
    query = ArticleProcessed.filter(id=payload.article_id) if payload.article_id else ArticleProcessed.filter(slug=payload.slug)
    article = await query.first()
    if article is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)

    event, created = await PublishEvent.get_or_create(
        processed_article_id=article.id,
        target="wordpress",
        defaults={"target_ref": f"{payload.wp_post_id}|{payload.wp_url}", "status": "success"},
    )
    if not created:
        event.target_ref = f"{payload.wp_post_id}|{payload.wp_url}"
        await event.save(update_fields=["target_ref"])
    if article.status != ProcessedStatus.PUBLISHED:
        article.status = ProcessedStatus.PUBLISHED
        article.needs_human_review = False
        article.published_at = article.published_at or datetime.now(timezone.utc)
        await article.save(update_fields=["status", "needs_human_review", "published_at"])
        await AuditLogRepository.record(
            action="article_published",
            processed_article_id=str(article.id),
            metadata={"resource_type": "article", "target": "wordpress", "wp_post_id": payload.wp_post_id, "wp_url": payload.wp_url},
        )
    return success_response(
        {"article_id": str(article.id), "status": "published", "wp_post_id": payload.wp_post_id, "created": created},
        "Publication recorded",
    )
