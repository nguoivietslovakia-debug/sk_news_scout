"""Admin review queue routes."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user, require_admin
from app.api.responses import error_response, pagination_meta, success_response
from app.config.constants import Priority, ProcessedStatus
from app.crawler.language_check import NOT_VIETNAMESE_MESSAGE, processed_article_language_problems
from app.models.user import User
from app.repositories.article_repository import ArticleProcessedRepository
from app.repositories.audit_repository import AuditLogRepository
from app.repositories.base import Pagination
from app.schemas.article import ProcessedArticleCoverImageRequest, ProcessedArticleUpdateRequest
from app.services.article_serializer import article_serializer

router = APIRouter(prefix="/articles", tags=["admin-review"], dependencies=[Depends(require_admin)])


@router.get("")
async def list_review_articles(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    status: Optional[ProcessedStatus] = None,
    category: Optional[str] = None,
    priority: Optional[Priority] = None,
    search: Optional[str] = None,
) -> JSONResponse:
    """List processed articles for review."""
    rows, total = await ArticleProcessedRepository.get_list(
        pagination=Pagination(page=page, size=size),
        status=status,
        category=category,
        priority=priority.value if priority else None,
        search_query=search,
        public_only=False,
        review_first=True,
    )
    data = [await article_serializer.serialize_processed_admin(row) for row in rows]
    return success_response(data, "Review articles retrieved successfully", pagination_meta(page, size, total))


@router.get("/{article_id}")
async def get_review_article(article_id: str) -> JSONResponse:
    """Return one processed article for the editor."""
    article = await ArticleProcessedRepository.get_one(article_id)
    if article is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    data = await article_serializer.serialize_processed_admin(article)
    return success_response(data, "Article retrieved successfully")


@router.patch("/{article_id}")
async def update_article(
    article_id: str,
    payload: ProcessedArticleUpdateRequest,
    user: User = Depends(get_current_user),
) -> JSONResponse:
    """Edit a processed article."""
    changes = payload.model_dump(exclude_unset=True)
    article = await ArticleProcessedRepository.update(article_id, changes)
    if article is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="article_updated",
        actor_user_id=str(user.id),
        processed_article_id=article_id,
        metadata={"resource_type": "article", "fields": sorted(changes.keys())},
    )
    data = await article_serializer.serialize_processed_admin(article)
    return success_response(data, "Article updated successfully")


@router.patch("/{article_id}/cover-image")
async def update_cover_image(
    article_id: str,
    payload: ProcessedArticleCoverImageRequest,
    user: User = Depends(get_current_user),
) -> JSONResponse:
    """Select one processed article source image as the cover."""
    article, previous_cover_image_id, image_found = await ArticleProcessedRepository.set_cover_image(
        article_id,
        payload.image_id,
    )
    if article is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    if not image_found:
        return error_response("Source image not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="article_cover_updated",
        actor_user_id=str(user.id),
        processed_article_id=article_id,
        metadata={
            "resource_type": "article",
            "previous_cover_image_id": previous_cover_image_id,
            "new_cover_image_id": payload.image_id,
        },
    )
    data = await article_serializer.serialize_processed_admin(article)
    return success_response(data, "Article cover image updated successfully")


@router.post("/{article_id}/approve")
async def approve_article(article_id: str, user: User = Depends(get_current_user)) -> JSONResponse:
    """Approve an article without marking it published."""
    current = await ArticleProcessedRepository.get_one(article_id)
    if current is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    problems = processed_article_language_problems(current)
    if problems:
        return error_response(NOT_VIETNAMESE_MESSAGE.format(fields=", ".join(problems)), status.HTTP_422_UNPROCESSABLE_ENTITY)
    article = await ArticleProcessedRepository.update(
        article_id,
        {"status": ProcessedStatus.APPROVED, "needs_human_review": False},
    )
    if article is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="article_approved",
        actor_user_id=str(user.id),
        processed_article_id=article_id,
        metadata={"resource_type": "article"},
    )
    data = await article_serializer.serialize_processed_admin(article)
    return success_response(data, "Article approved successfully")


@router.post("/{article_id}/reject")
async def reject_article(article_id: str, user: User = Depends(get_current_user)) -> JSONResponse:
    """Reject an article."""
    article = await ArticleProcessedRepository.update(article_id, {"status": ProcessedStatus.REJECTED})
    if article is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="article_rejected",
        actor_user_id=str(user.id),
        processed_article_id=article_id,
        metadata={"resource_type": "article"},
    )
    data = await article_serializer.serialize_processed_admin(article)
    return success_response(data, "Article rejected successfully")


@router.post("/{article_id}/publish")
async def publish_article(article_id: str, user: User = Depends(get_current_user)) -> JSONResponse:
    """Publish an approved article."""
    current = await ArticleProcessedRepository.get_one(article_id)
    if current is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    problems = processed_article_language_problems(current)
    if problems:
        return error_response(NOT_VIETNAMESE_MESSAGE.format(fields=", ".join(problems)), status.HTTP_422_UNPROCESSABLE_ENTITY)
    article = await ArticleProcessedRepository.update(
        article_id,
        {
            "status": ProcessedStatus.PUBLISHED,
            "needs_human_review": False,
            "published_at": datetime.now(timezone.utc),
        },
    )
    if article is None:
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="article_published",
        actor_user_id=str(user.id),
        processed_article_id=article_id,
        metadata={"resource_type": "article"},
    )
    data = await article_serializer.serialize_processed_admin(article)
    return success_response(data, "Article published successfully")
