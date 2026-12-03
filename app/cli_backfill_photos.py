"""Add permitted source photos (with credit) to recent articles that have no image.

Usage inside the app/worker container:
    python -m app.cli_backfill_photos --hours 48 --dry-run
    python -m app.cli_backfill_photos --hours 48

Only articles without any image are touched. Photos are taken only from sources whose
config has ``images_allowed: true``; the credit line ("Ảnh: TASR") is appended to the
body and the ``no_image`` flag is removed, so the WordPress publisher (which takes only
articles with an image) picks the article up on its next run.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timedelta, timezone

from tortoise import Tortoise

from app.db.tortoise import TORTOISE_ORM


async def backfill(hours: int, dry_run: bool) -> list[str]:
    from app.models.article import ArticleProcessed
    from app.models.source import Source
    from app.repositories.article_repository import ArticleProcessedRepository
    from app.services.crawler_pipeline_service import CrawlerPipelineService

    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    report: list[str] = []
    articles = await ArticleProcessed.filter(created_at__gte=since)
    for article in articles:
        if article.source_images or (article.images_generated or {}).get("images"):
            continue
        raw_articles = await ArticleProcessedRepository.get_raw_articles(article.id)
        source_ids = list(dict.fromkeys(str(raw.source_id) for raw in raw_articles))
        sources = await Source.filter(id__in=source_ids)
        rules = CrawlerPipelineService._photo_rules(sources)
        images = await CrawlerPipelineService._source_image_snapshot(raw_articles, rules)
        if not images:
            report.append(f"SKIP (no permitted photo) {article.slug}")
            continue
        content = CrawlerPipelineService.with_photo_credit(article.content, images)
        flags = [flag for flag in (article.flags or []) if flag != "no_image"]
        report.append(f"{'WOULD SET' if dry_run else 'SET'} {CrawlerPipelineService.photo_credit_line(images)} -> {article.slug}")
        if not dry_run:
            article.source_images = images
            article.content = content
            article.flags = flags
            await article.save(update_fields=["source_images", "content", "flags"])
    return report


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=int, default=48)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    await Tortoise.init(config=TORTOISE_ORM)
    try:
        for line in await backfill(args.hours, args.dry_run):
            print(line)
    finally:
        await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(main())
