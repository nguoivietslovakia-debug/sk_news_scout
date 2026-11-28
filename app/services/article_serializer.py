"""Serialization helpers for article API responses."""

from uuid import UUID

from app.models.article import ArticleProcessed
from app.repositories.article_repository import ArticleProcessedRepository
from app.schemas.article import ProcessedArticleAdminResponse, ProcessedArticleResponse


class ArticleSerializer:
    """Convert ORM article models into response schemas."""

    @staticmethod
    async def serialize_processed(article: ArticleProcessed) -> ProcessedArticleResponse:
        """Serialize a processed article with raw article IDs (public fields only)."""
        raw_article_ids: list[UUID] = await ArticleProcessedRepository.get_raw_ids(article.id)
        return ProcessedArticleResponse(
            id=article.id,
            raw_article_ids=raw_article_ids,
            language=article.language,
            title=article.title,
            summary=article.summary,
            content=article.content,
            images_generated=article.images_generated or {},
            source_images=article.source_images or [],
            categories=article.categories or [],
            tags=article.tags or [],
            priority=article.priority,
            needs_human_review=article.needs_human_review,
            status=article.status,
            slug=article.slug,
            scores=article.scores or {},
            seo_title=article.seo_title,
            seo_description=article.seo_description,
            flags=article.flags or [],
            created_at=article.created_at,
            published_at=article.published_at,
        )

    @staticmethod
    async def serialize_processed_admin(article: ArticleProcessed) -> ProcessedArticleAdminResponse:
        """Serialize a processed article including internal recommendation metadata (admin-only)."""
        raw_article_ids: list[UUID] = await ArticleProcessedRepository.get_raw_ids(article.id)
        return ProcessedArticleAdminResponse(
            id=article.id,
            raw_article_ids=raw_article_ids,
            language=article.language,
            title=article.title,
            summary=article.summary,
            content=article.content,
            images_generated=article.images_generated or {},
            source_images=article.source_images or [],
            categories=article.categories or [],
            tags=article.tags or [],
            priority=article.priority,
            needs_human_review=article.needs_human_review,
            status=article.status,
            slug=article.slug,
            scores=article.scores or {},
            seo_title=article.seo_title,
            seo_description=article.seo_description,
            flags=article.flags or [],
            created_at=article.created_at,
            published_at=article.published_at,
            recommendation_what_happened=getattr(article, "recommendation_what_happened", None),
            recommendation_impact=getattr(article, "recommendation_impact", None),
            recommendation_publish=getattr(article, "recommendation_publish", None),
            recommendation_reason=getattr(article, "recommendation_reason", None),
        )


article_serializer = ArticleSerializer()
