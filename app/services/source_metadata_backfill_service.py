"""Backfill source metadata and images for existing raw articles."""

from datetime import datetime, timezone
from typing import Any

from loguru import logger

from app.config.settings import settings
from app.crawler.extractor import article_extractor
from app.repositories.article_repository import ArticleProcessedRepository, ArticleRawRepository
from app.services.crawler_pipeline_service import CrawlerPipelineService
from app.services.source_image_service import source_image_service


class SourceMetadataBackfillService:
    """Enrich existing raw articles in bounded, idempotent batches."""

    @staticmethod
    async def run_batch(limit: int | None = None) -> dict[str, Any]:
        """Process one batch and return backfill statistics."""
        batch_limit = limit or settings.metadata_backfill_batch_size
        articles = await ArticleRawRepository.get_metadata_backfill_batch(batch_limit)
        stats = {"seen": len(articles), "updated": 0, "failed": 0, "remaining": False}
        for article in articles:
            try:
                extracted = await article_extractor.extract(
                    article.original_url,
                    fallback_title=article.title_original,
                )
                await ArticleRawRepository.update(
                    article.id,
                    {
                        "title_original": extracted.title or article.title_original,
                        "text_original": extracted.text,
                        "raw_html": extracted.raw_html,
                        "source_categories": extracted.source_categories,
                        "source_tags": extracted.source_tags,
                        "metadata_extracted_at": datetime.now(timezone.utc),
                    },
                )
                await source_image_service.store_candidates(article.id, article.source_id, extracted.image_candidates)
                await SourceMetadataBackfillService._refresh_processed_images(article.id)
                stats["updated"] += 1
            except Exception:
                logger.exception("Failed to backfill raw article {}", article.id)
                await ArticleRawRepository.update(article.id, {"metadata_extracted_at": datetime.now(timezone.utc)})
                stats["failed"] += 1
        stats["remaining"] = len(articles) == batch_limit
        return stats

    @staticmethod
    async def _refresh_processed_images(raw_article_id: str) -> None:
        """Refresh source image snapshots for processed posts linked to a raw article."""
        for processed_article_id in await ArticleRawRepository.get_processed_ids(raw_article_id):
            raw_articles = await ArticleProcessedRepository.get_raw_articles(processed_article_id)
            source_images = await CrawlerPipelineService._source_image_snapshot(raw_articles)
            processed_article = await ArticleProcessedRepository.get_one(processed_article_id)
            if processed_article is None:
                continue
            merged_images = SourceMetadataBackfillService._merge_generated_and_source_images(
                processed_article.source_images or [],
                source_images,
            )
            await ArticleProcessedRepository.update(processed_article_id, {"source_images": merged_images})

    @staticmethod
    def _merge_generated_and_source_images(
        existing_images: list[dict[str, Any]],
        source_images: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Preserve generated images and their cover while refreshing source images."""
        generated_images = [
            {**image}
            for image in existing_images
            if image.get("image_origin") == "generated" or image.get("generated_image_id")
        ]
        if not generated_images:
            return source_images

        cover_id = next(
            (str(image.get("id", "")) for image in generated_images if image.get("is_cover")),
            str(generated_images[0].get("id", "")),
        )
        merged: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for image in [*generated_images, *source_images]:
            image_id = str(image.get("id", ""))
            if image_id and image_id in seen_ids:
                continue
            if image_id:
                seen_ids.add(image_id)
            merged.append({**image, "is_cover": image_id == cover_id})
        return merged


source_metadata_backfill_service = SourceMetadataBackfillService()
