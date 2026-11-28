"""Admin raw articles routes."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from app.api.deps import require_admin
from app.api.responses import error_response, pagination_meta, success_response
from app.models.article import ArticleRaw
from app.models.crawl_run import CrawlRun
from app.models.source import Source
from app.repositories.article_repository import ArticleRawRepository
from app.repositories.base import Pagination
from app.schemas.raw_article import RawArticleAdminResponse, RawArticleImageResponse, RawArticleRunGroup, SourceRawArticleGroups

router = APIRouter(prefix="/raw-articles", tags=["admin-raw-articles"], dependencies=[Depends(require_admin)])

_PREVIEW_LIMIT = 3


async def _serialize(article: ArticleRaw, source_name: str) -> RawArticleAdminResponse:
    """Convert an ArticleRaw ORM row to the admin response schema."""
    images = await ArticleRawRepository.get_images(article.id)
    return RawArticleAdminResponse(
        id=article.id,
        source_id=article.source_id,
        source_name=source_name,
        original_url=article.original_url,
        title_original=article.title_original,
        source_categories=article.source_categories or [],
        source_tags=article.source_tags or [],
        source_images=[
            RawArticleImageResponse(
                id=image.id,
                original_url=image.original_url,
                resolved_url=image.resolved_url,
                local_path=image.local_path,
                public_url=image.public_url,
                mime_type=image.mime_type,
                file_size=image.file_size,
                width=image.width,
                height=image.height,
                alt_text=image.alt_text,
                caption=image.caption,
                position=image.position,
                is_cover=image.is_cover,
            )
            for image in images
        ],
        language=article.language,
        published_at=article.published_at,
        fetched_at=article.fetched_at,
        crawl_run_id=article.crawl_run_id,
        routing_decision=getattr(article, "routing_decision", None),
        routing_score=getattr(article, "routing_score", None),
        routing_score_payload=getattr(article, "routing_score_payload", None),
        rewrite_failure_reason=getattr(article, "rewrite_failure_reason", None),
    )


@router.get("/grouped")
async def list_raw_grouped(
    source_id: Optional[str] = None,
    runs: int = Query(default=10, ge=1, le=50),
) -> JSONResponse:
    """Return raw articles grouped by source then by crawl run (most recent first)."""
    if source_id:
        sources = await Source.filter(id=source_id)
    else:
        sources = await Source.all().order_by("name")

    result = []
    for source in sources:
        # Find distinct crawl_run_ids that have raw articles for this source.
        run_id_rows = await (
            ArticleRaw.filter(source_id=source.id, crawl_run_id__isnull=False)
            .order_by("crawl_run_id")
            .distinct()
            .values("crawl_run_id")
        )
        run_ids: list[UUID] = [r["crawl_run_id"] for r in run_id_rows]

        groups: list[RawArticleRunGroup] = []

        if run_ids:
            recent_runs = await CrawlRun.filter(id__in=run_ids).order_by("-started_at").limit(runs)
            for run in recent_runs:
                total = await ArticleRaw.filter(source_id=source.id, crawl_run_id=run.id).count()
                preview_rows = await (
                    ArticleRaw.filter(source_id=source.id, crawl_run_id=run.id)
                    .select_related("source")
                    .order_by("-fetched_at")
                    .limit(_PREVIEW_LIMIT)
                )
                groups.append(
                    RawArticleRunGroup(
                        crawl_run_id=run.id,
                        started_at=run.started_at,
                        finished_at=run.finished_at,
                        status=str(run.status).split(".")[-1].lower(),
                        total_count=total,
                        articles=[await _serialize(a, source.name) for a in preview_rows],
                    )
                )

        # Handle articles that have no associated crawl run.
        no_run_total = await ArticleRaw.filter(source_id=source.id, crawl_run_id__isnull=True).count()
        if no_run_total > 0:
            no_run_rows = await (
                ArticleRaw.filter(source_id=source.id, crawl_run_id__isnull=True)
                .select_related("source")
                .order_by("-fetched_at")
                .limit(_PREVIEW_LIMIT)
            )
            groups.append(
                RawArticleRunGroup(
                    crawl_run_id=None,
                    started_at=None,
                    finished_at=None,
                    status=None,
                    total_count=no_run_total,
                    articles=[await _serialize(a, source.name) for a in no_run_rows],
                )
            )

        if groups:
            result.append(
                SourceRawArticleGroups(
                    source_id=source.id,
                    source_name=source.name,
                    groups=groups,
                )
            )

    return success_response(result, "Raw articles retrieved successfully")


@router.get("")
async def list_raw_articles(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    source_id: Optional[str] = None,
    crawl_run_id: Optional[str] = None,
) -> JSONResponse:
    """List raw articles for a crawl run or source."""
    rows, total = await ArticleRawRepository.get_list(
        Pagination(page=page, size=size),
        source_id=source_id,
        crawl_run_id=crawl_run_id,
    )

    data = []
    for row in rows:
        source_name = row.source.name if hasattr(row, "source") and row.source else str(row.source_id)
        data.append(await _serialize(row, source_name))

    return success_response(data, "Raw articles retrieved successfully", pagination_meta(page, size, total))


@router.get("/{raw_article_id}")
async def get_raw_article(raw_article_id: str) -> JSONResponse:
    """Return one raw article by ID."""
    article = await ArticleRawRepository.get_one(raw_article_id)
    if article is None:
        return error_response("Raw article not found", status.HTTP_404_NOT_FOUND)
    try:
        source = await article.source
        source_name = source.name
    except Exception:
        source_name = str(article.source_id)
    return success_response(await _serialize(article, source_name), "Raw article retrieved successfully")
