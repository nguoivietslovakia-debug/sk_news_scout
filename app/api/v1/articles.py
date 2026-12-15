"""Public article routes."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Query, status
from fastapi.responses import JSONResponse

from app.api.responses import error_response, pagination_meta, success_response
from app.config.constants import Priority
from app.crawler.language_check import processed_article_language_problems
from app.repositories.article_repository import ArticleProcessedRepository
from app.repositories.base import Pagination
from app.services.article_serializer import article_serializer

router = APIRouter(prefix="/articles", tags=["articles"])


@router.get("")
async def list_articles(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    category: Optional[str] = None,
    priority: Optional[Priority] = None,
    date: Optional[date] = Query(default=None, description="UTC calendar date filter in YYYY-MM-DD format"),
    have_image: Optional[bool] = Query(
        default=None,
        description="Return only processed articles with at least one cover source image when true",
    ),
) -> JSONResponse:
    """List public approved/published articles."""
    rows, total = await ArticleProcessedRepository.get_list(
        pagination=Pagination(page=page, size=size),
        category=category,
        priority=priority.value if priority else None,
        date=date,
        have_image=have_image,
        public_only=True,
    )
    # 2026-12: never hand a non-Vietnamese text to the WordPress import (it publishes on the Vietnamese site).
    rows = [row for row in rows if not processed_article_language_problems(row)]
    data = [await article_serializer.serialize_processed(row) for row in rows]
    return success_response(data, "Articles retrieved successfully", pagination_meta(page, size, total))


@router.get("/{slug}")
async def get_article(slug: str) -> JSONResponse:
    """Get one public article by slug."""
    article = await ArticleProcessedRepository.get_by_slug(slug, public_only=True)
    if article is None or processed_article_language_problems(article):
        return error_response("Article not found", status.HTTP_404_NOT_FOUND)
    data = await article_serializer.serialize_processed(article)
    return success_response(data, "Article retrieved successfully")
