"""Repositories for raw and processed articles."""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional
from uuid import UUID

from tortoise import BaseDBAsyncClient
from tortoise.expressions import Q

from app.config.constants import ProcessedStatus
from app.models.article import ArticleProcessed, ArticleProcessedSource, ArticleRaw, ArticleRawImage
from app.repositories.base import Pagination


class ArticleRawRepository:
    """Database operations for raw articles."""

    @staticmethod
    async def create_one(data: dict[str, Any]) -> ArticleRaw:
        """Create one raw article."""
        return await ArticleRaw.create(**data)

    @staticmethod
    async def exists_by_url_hash(url_hash: str) -> bool:
        """Return whether a URL hash already exists."""
        return await ArticleRaw.filter(url_hash=url_hash).exists()

    @staticmethod
    async def get_one(raw_article_id: UUID | str) -> Optional[ArticleRaw]:
        """Return one raw article."""
        return await ArticleRaw.get_or_none(id=raw_article_id).select_related("source", "crawl_run")

    @staticmethod
    async def get_list(
        pagination: Pagination,
        source_id: Optional[str] = None,
        crawl_run_id: Optional[str] = None,
    ) -> tuple[list[ArticleRaw], int]:
        """Return paginated raw articles with optional filters."""
        query = ArticleRaw.all().select_related("source", "crawl_run")
        if source_id:
            query = query.filter(source_id=source_id)
        if crawl_run_id:
            query = query.filter(crawl_run_id=crawl_run_id)
        total = await query.count()
        rows = await query.order_by("-fetched_at").offset(pagination.offset).limit(pagination.limit)
        return rows, total

    @staticmethod
    async def get_metadata_backfill_batch(limit: int) -> list[ArticleRaw]:
        """Return raw articles that have not completed metadata extraction."""
        return await (
            ArticleRaw.filter(metadata_extracted_at__isnull=True)
            .select_related("source")
            .order_by("fetched_at")
            .limit(limit)
        )

    @staticmethod
    async def update(raw_article_id: UUID | str, data: dict[str, Any]) -> Optional[ArticleRaw]:
        """Update one raw article and return it."""
        article = await ArticleRaw.get_or_none(id=raw_article_id)
        if article is None:
            return None
        for key, value in data.items():
            setattr(article, key, value)
        await article.save()
        return article

    @staticmethod
    async def get_images(raw_article_id: UUID | str) -> list[ArticleRawImage]:
        """Return verified source images for one raw article."""
        return await ArticleRawImage.filter(raw_article_id=raw_article_id).order_by("position", "created_at")

    @staticmethod
    async def get_processed_ids(raw_article_id: UUID | str) -> list[UUID]:
        """Return processed article IDs linked to one raw article."""
        return await ArticleProcessedSource.filter(raw_article_id=raw_article_id).values_list(
            "processed_article_id",
            flat=True,
        )


class ArticleProcessedRepository:
    """Database operations for processed articles."""

    PUBLIC_STATUSES = [ProcessedStatus.APPROVED, ProcessedStatus.PUBLISHED]

    @staticmethod
    def public_statuses() -> list[ProcessedStatus]:
        """Statuses visible on the public API (PUBLIC_INCLUDE_APPROVED controls `approved`)."""
        from app.config.settings import settings

        if settings.public_include_approved:
            return [ProcessedStatus.APPROVED, ProcessedStatus.PUBLISHED]
        return [ProcessedStatus.PUBLISHED]

    @staticmethod
    async def create_one(
        data: dict[str, Any],
        using_db: BaseDBAsyncClient | None = None,
    ) -> ArticleProcessed:
        """Create one processed article."""
        return await ArticleProcessed.create(**data, using_db=using_db)

    @staticmethod
    async def link_raw(
        processed_article_id: UUID | str,
        raw_article_id: UUID | str,
        source_role: str = "primary",
        using_db: BaseDBAsyncClient | None = None,
    ) -> ArticleProcessedSource:
        """Link a processed article to a raw article."""
        link, _ = await ArticleProcessedSource.get_or_create(
            processed_article_id=processed_article_id,
            raw_article_id=raw_article_id,
            defaults={"source_role": source_role},
            using_db=using_db,
        )
        return link

    @staticmethod
    async def get_one(processed_article_id: UUID | str) -> Optional[ArticleProcessed]:
        """Return one processed article."""
        return await ArticleProcessed.get_or_none(id=processed_article_id)

    @staticmethod
    async def get_by_slug(slug: str, public_only: bool = True) -> Optional[ArticleProcessed]:
        """Return one article by slug."""
        query = ArticleProcessed.filter(slug=slug)
        if public_only:
            query = query.filter(status__in=ArticleProcessedRepository.public_statuses())
        return await query.first()

    @staticmethod
    async def get_list(
        pagination: Pagination,
        status: Optional[ProcessedStatus] = None,
        category: Optional[str] = None,
        priority: Optional[str] = None,
        search_query: Optional[str] = None,
        date: Optional[date] = None,
        have_image: Optional[bool] = None,
        public_only: bool = False,
        review_first: bool = False,
    ) -> tuple[list[ArticleProcessed], int]:
        """Return filtered processed articles."""
        query = ArticleProcessed.all()
        if public_only:
            query = query.filter(status__in=ArticleProcessedRepository.public_statuses())
        if status is not None:
            query = query.filter(status=status)
        if category:
            query = query.filter(categories__contains=[category])
        if priority:
            query = query.filter(priority=priority)
        if search_query:
            query = query.filter(title__icontains=search_query)
        if date is not None:
            start_at = datetime(date.year, date.month, date.day, tzinfo=timezone.utc)
            end_at = start_at + timedelta(days=1)
            query = query.filter(created_at__gte=start_at, created_at__lt=end_at)
        if have_image:
            query = query.filter(source_images__contains=[{"is_cover": True}])
        total = await query.count()
        # Admin review list: drafts waiting for a human first, newest first.
        ordering = ("-needs_human_review", "-created_at") if review_first else ("-published_at", "-created_at")
        rows = await query.order_by(*ordering).offset(pagination.offset).limit(pagination.limit)
        return rows, total

    @staticmethod
    async def get_feed(limit: int, categories: Optional[list[str]] = None) -> list[ArticleProcessed]:
        """Return public feed rows."""
        query = ArticleProcessed.filter(status__in=ArticleProcessedRepository.public_statuses())
        if categories:
            query = query.filter(Q(*[Q(categories__contains=[category]) for category in categories], join_type="OR"))
        return await query.order_by("-published_at", "-created_at").limit(limit)

    @staticmethod
    async def update(processed_article_id: UUID | str, data: dict[str, Any]) -> Optional[ArticleProcessed]:
        """Update a processed article."""
        article = await ArticleProcessed.get_or_none(id=processed_article_id)
        if article is None:
            return None
        for key, value in data.items():
            setattr(article, key, value)
        await article.save()
        return article

    @staticmethod
    async def set_cover_image(
        processed_article_id: UUID | str,
        image_id: str,
    ) -> tuple[Optional[ArticleProcessed], Optional[str], bool]:
        """Set one source image as cover and return article, previous cover ID, and image-match status."""
        article = await ArticleProcessed.get_or_none(id=processed_article_id)
        if article is None:
            return None, None, False

        source_images = article.source_images or []
        if not any(str(image.get("id", "")) == image_id for image in source_images):
            return article, None, False

        previous_cover_id = next(
            (str(image.get("id", "")) for image in source_images if image.get("is_cover")),
            None,
        )
        article.source_images = [
            {
                **image,
                "is_cover": str(image.get("id", "")) == image_id,
            }
            for image in source_images
        ]
        await article.save(update_fields=["source_images"])
        return article, previous_cover_id, True

    @staticmethod
    async def get_raw_ids(processed_article_id: UUID | str) -> list[UUID]:
        """Return raw article IDs linked to a processed article."""
        links = await ArticleProcessedSource.filter(processed_article_id=processed_article_id).values("raw_article_id")
        return [row["raw_article_id"] for row in links]

    @staticmethod
    async def get_raw_articles(processed_article_id: UUID | str) -> list[ArticleRaw]:
        """Return linked raw articles in primary-first order."""
        links = await ArticleProcessedSource.filter(processed_article_id=processed_article_id).order_by("created_at")
        raw_articles: list[ArticleRaw] = []
        for link in links:
            raw_article = await ArticleRaw.get(id=link.raw_article_id)
            if link.source_role == "primary":
                raw_articles.insert(0, raw_article)
            else:
                raw_articles.append(raw_article)
        return raw_articles
