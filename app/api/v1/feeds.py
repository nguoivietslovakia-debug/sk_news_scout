"""Public dynamic feed routes."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.api.responses import pagination_meta, success_response
from app.config.constants import Priority
from app.models.article import ArticleProcessed
from app.repositories.article_repository import ArticleProcessedRepository
from app.services.article_serializer import article_serializer

router = APIRouter(prefix="/feeds", tags=["feeds"])


@router.get("/slovakia-hom-nay")
async def slovakia_hom_nay() -> JSONResponse:
    """Return top recent public items for the Slovakia Today feed."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
    rows = await ArticleProcessed.filter(
        status__in=ArticleProcessedRepository.public_statuses(),
        created_at__gte=cutoff,
    ).order_by("-published_at", "-created_at").limit(30)
    rows = sorted(rows, key=lambda row: row.scores.get("overall", 0), reverse=True)
    data = [await article_serializer.serialize_processed(row) for row in rows[:10]]
    return success_response(data, "Slovakia hôm nay feed retrieved successfully", pagination_meta(1, 10, len(rows)))


@router.get("/ticker")
async def ticker() -> JSONResponse:
    """Return high/hot items for the header ticker."""
    rows = await ArticleProcessed.filter(
        status__in=ArticleProcessedRepository.public_statuses(),
        priority__in=[Priority.HIGH, Priority.HOT_NEWS],
    ).order_by("-published_at", "-created_at").limit(8)
    data = [await article_serializer.serialize_processed(row) for row in rows]
    return success_response(data, "Ticker feed retrieved successfully", pagination_meta(1, 8, len(rows)))
