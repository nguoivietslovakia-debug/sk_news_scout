"""Repository for generated processed-article images."""

from typing import Any

from tortoise import BaseDBAsyncClient

from app.models.article import ArticleGeneratedImage


class GeneratedImageRepository:
    """Database operations for generated article images."""

    @staticmethod
    async def create_one(
        data: dict[str, Any],
        using_db: BaseDBAsyncClient | None = None,
    ) -> ArticleGeneratedImage:
        """Create one generated image record."""
        return await ArticleGeneratedImage.create(**data, using_db=using_db)

    @staticmethod
    async def get_for_processed(processed_article_id: str) -> list[ArticleGeneratedImage]:
        """Return generated images for one processed article."""
        return await ArticleGeneratedImage.filter(processed_article_id=processed_article_id).order_by(
            "position",
            "created_at",
        )
