"""Crawler pipeline orchestration service."""

from datetime import datetime, timedelta, timezone
from inspect import isawaitable
from typing import Any
from uuid import UUID

from loguru import logger
from tortoise.exceptions import IntegrityError
from tortoise.transactions import in_transaction
from uuid_extensions import uuid7

from app.config.constants import (
    DEFAULT_REWRITE_LANGUAGE,
    CrawlRunStatus,
    Language,
    Priority,
    ProcessedStatus,
    RawRoutingDecision,
    SourceType,
)
from app.crawler.clustering import event_clusterer, is_repeat_of_recent
from app.crawler.classifier import ClassificationCategory, ClassificationInput, ClassificationResult, article_classifier
from app.crawler.extractor import ShortTextError, article_extractor
from app.crawler.image_generator import GeneratedImageResult, image_generator
from app.crawler.language_check import check_vietnamese_article
from app.crawler.rewriter import ArticleRewriter, RewriteSourceArticle, article_rewriter
from app.crawler.rss import ArticleCandidate, SourceConfig, listing_page_fetcher, rss_fetcher, sitemap_fetcher
from app.config.settings import settings
from app.crawler.scorer import article_scorer
from app.crawler.url_normalizer import url_normalizer
from app.crawler.verifier import article_verifier
from app.models.article import ArticleProcessed, ArticleRaw
from app.models.source import Source
from app.repositories.article_repository import ArticleProcessedRepository, ArticleRawRepository
from app.repositories.budget_repository import BudgetRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.crawl_run_repository import CrawlRunRepository
from app.repositories.generated_image_repository import GeneratedImageRepository
from app.repositories.source_repository import SourceRepository
from app.services.alert_service import build_run_digest, send_alert
from app.services.email_service import send_email
from app.services.review_notifications import build_digest_email, run_label
from app.services.llm_usage_service import llm_usage_service
from app.services.source_image_service import source_image_service
from app.services.source_schedule_service import source_schedule_service


TIPS_SOURCE_URL = "tip://redakcia"


class TipError(ValueError):
    """A tip cannot be processed; the message is shown to the editor."""


class CrawlerPipelineService:
    """Run crawl cycles and process articles into review-ready drafts."""

    @staticmethod
    async def run_crawl_cycle(triggered_by: str = "beat") -> dict[str, Any]:
        """Run a complete crawl cycle for due sources."""
        crawl_run = await CrawlRunRepository.create_one(triggered_by=triggered_by)
        logger.info("Starting crawl cycle {} triggered_by={}", crawl_run.id, triggered_by)
        stats = {
            "sources_seen": 0,
            "sources_due": 0,
            "candidates": 0,
            "duplicates": 0,
            "out_of_scope": 0,
            "raw_created": 0,
            "drafted": 0,
            "rejected": 0,
            "archived": 0,
            "human_review": 0,
            "failed": 0,
        }
        warnings: list[str] = []
        try:
            # Audit 2026-12: MONTHLY_BUDGET_USD was only displayed, never enforced.
            month = datetime.now(timezone.utc).strftime("%Y-%m")
            budget = await BudgetRepository.get_month_summary(month, settings.monthly_budget_usd)
            if budget.spent_usd >= settings.monthly_budget_usd * settings.budget_stop_ratio:
                message = f"AI budget reached ({budget.spent_usd:.2f} / {settings.monthly_budget_usd:.2f} USD); crawl skipped"
                logger.warning(message)
                await CrawlRunRepository.finish(crawl_run.id, CrawlRunStatus.FAILED, stats, message)
                await send_alert(f"SK Scout POZOR: {message}")
                return {"crawl_run_id": str(crawl_run.id), "stats": stats, "skipped": "budget"}

            sources = await SourceRepository.get_active()
            stats["sources_seen"] = len(sources)
            logger.info("Crawl cycle {} found {} active sources", crawl_run.id, stats["sources_seen"])
            now = datetime.now(timezone.utc)
            raw_article_pairs: list[tuple[ArticleRaw, ClassificationResult]] = []
            for source in sources:
                if not source_schedule_service.is_due(source, now):
                    logger.debug("Crawl cycle {} skipped source {} because it is not due", crawl_run.id, source.id)
                    continue
                stats["sources_due"] += 1
                logger.debug("Crawl cycle {} fetching source {}", crawl_run.id, source.id)
                source_stats, source_pairs = await CrawlerPipelineService.fetch_source(
                    source,
                    str(crawl_run.id),
                )
                for key, value in source_stats.items():
                    stats[key] = stats.get(key, 0) + value
                if source_stats.get("candidates", 0) == 0:
                    warnings.append(f"zdroj '{source.name}' nevrátil nič")
                elif source_stats.get("failed", 0) >= source_stats.get("candidates", 0):
                    warnings.append(f"zdroj '{source.name}': všetky položky zlyhali")
                logger.info(
                    "Crawl cycle {} source {} fetch complete: candidates={}, raw_created={}, duplicates={}, out_of_scope={}, failed={}",
                    crawl_run.id,
                    source.id,
                    source_stats.get("candidates", 0),
                    source_stats.get("raw_created", 0),
                    source_stats.get("duplicates", 0),
                    source_stats.get("out_of_scope", 0),
                    source_stats.get("failed", 0),
                )
                raw_article_pairs.extend(source_pairs)
                await SourceRepository.mark_crawled(source.id, now)

            logger.info("Crawl cycle {} processing {} newly ingested in-scope raw articles", crawl_run.id, len(raw_article_pairs))
            processing_stats = await CrawlerPipelineService._process_raw_article(raw_article_pairs)
            for key, value in processing_stats.items():
                stats[key] = stats.get(key, 0) + value
            logger.info(
                "Crawl cycle {} processing complete: drafted={}, rejected={}, archived={}, human_review={}, failed={}",
                crawl_run.id,
                processing_stats.get("drafted", 0),
                processing_stats.get("rejected", 0),
                processing_stats.get("archived", 0),
                processing_stats.get("human_review", 0),
                processing_stats.get("failed", 0),
            )

            status = CrawlRunStatus.SUCCESS if stats["failed"] == 0 else CrawlRunStatus.PARTIAL_SUCCESS
            await CrawlRunRepository.finish(crawl_run.id, status, stats)
            logger.info("Crawl cycle {} finished with status {} and stats {}", crawl_run.id, status.value, stats)
            if stats["sources_due"]:
                await CrawlerPipelineService._notify_run(crawl_run.started_at, stats, warnings)
            return {"crawl_run_id": str(crawl_run.id), "stats": stats}
        except Exception as exc:
            logger.exception("Crawl cycle {} failed", crawl_run.id)
            await CrawlRunRepository.finish(crawl_run.id, CrawlRunStatus.FAILED, stats, str(exc))
            await send_alert(f"SK Scout POZOR: beh zlyhal ({type(exc).__name__})")
            raise

    @staticmethod
    async def fetch_source(
        source: Source,
        crawl_run_id: str,
    ) -> tuple[dict[str, int], list[tuple[ArticleRaw, ClassificationResult]]]:
        """Fetch one source, classify candidates, and return only in-scope raw articles.

        Classification is applied immediately after extraction and before any raw
        persistence. Only candidates that are classified as in-scope (mapped to at
        least one active editorial category) are stored in ``articles_raw``. Out-of-scope
        candidates are counted but never persisted.
        """
        stats: dict[str, int] = {
            "candidates": 0,
            "duplicates": 0,
            "out_of_scope": 0,
            "raw_created": 0,
            "drafted": 0,
            "rejected": 0,
            "archived": 0,
            "human_review": 0,
            "failed": 0,
        }
        raw_article_pairs: list[tuple[ArticleRaw, ClassificationResult]] = []
        try:
            candidates = await CrawlerPipelineService._fetch_candidates(source)
            stats["candidates"] = len(candidates)
            logger.debug(
                "Crawl run {} fetched {} candidates from source {}",
                crawl_run_id,
                stats["candidates"],
                source.id,
            )

            # ----------------------------------------------------------------
            # Phase 1: Deduplicate and extract (before any classification)
            # ----------------------------------------------------------------
            extraction_queue: list[tuple[ArticleCandidate, str, str, Any, UUID]] = []
            for candidate in candidates:
                try:
                    normalized_url = url_normalizer.normalize(candidate.url)
                    url_hash = url_normalizer.hash_url(normalized_url)
                    if await ArticleRawRepository.exists_by_url_hash(url_hash):
                        stats["duplicates"] += 1
                        logger.debug("Crawl run {} skipped duplicate candidate {}", crawl_run_id, candidate.url)
                        continue
                    extracted = await article_extractor.extract(
                        normalized_url,
                        fallback_title=candidate.title,
                        fallback_summary=candidate.summary,
                    )
                    pre_id = uuid7()
                    extraction_queue.append((candidate, normalized_url, url_hash, extracted, pre_id))
                except ShortTextError as exc:
                    logger.info("Skipping teaser-only candidate: {}", exc)
                    stats["paywall"] = stats.get("paywall", 0) + 1
                except Exception:
                    logger.exception("Failed to extract candidate {}", candidate.url)
                    stats["failed"] += 1

            if not extraction_queue:
                return stats, raw_article_pairs

            # ----------------------------------------------------------------
            # Phase 2: Fetch active categories (controls classification scope)
            # ----------------------------------------------------------------
            active_categories = await CategoryRepository.get_active()
            if not active_categories:
                logger.warning(
                    "Crawl run {} source {} has no active categories; dropping {} extracted candidates as out_of_scope",
                    crawl_run_id,
                    source.id,
                    len(extraction_queue),
                )
                stats["out_of_scope"] += len(extraction_queue)
                return stats, raw_article_pairs

            classification_categories = [
                ClassificationCategory(slug=category.slug, label_vi=category.label_vi)
                for category in active_categories
            ]

            # ----------------------------------------------------------------
            # Phase 3: Batch classify extracted candidates (before persistence)
            # ----------------------------------------------------------------
            classification_inputs = [
                ClassificationInput(
                    raw_article_id=str(pre_id),
                    title=candidate.title or "",
                    text=extracted.text or "",
                )
                for candidate, _url, _hash, extracted, pre_id in extraction_queue
            ]
            try:
                classification_batch = await article_classifier.classify(
                    classification_inputs,
                    classification_categories,
                    correlation_id=uuid7(),
                )
            except Exception:
                logger.exception("Failed to classify candidates for crawl run {} source {}", crawl_run_id, source.id)
                stats["failed"] += len(extraction_queue)
                return stats, raw_article_pairs

            classification_by_id = {item.raw_article_id: item for item in classification_batch.items}

            # ----------------------------------------------------------------
            # Phase 4: Persist only in-scope candidates
            # ----------------------------------------------------------------
            for candidate, normalized_url, url_hash, extracted, pre_id in extraction_queue:
                pre_id_str = str(pre_id)
                classification = classification_by_id.get(pre_id_str)
                if classification is None:
                    logger.warning(
                        "Crawl run {} classifier omitted candidate pre_id={}",
                        crawl_run_id,
                        pre_id_str,
                    )
                    stats["failed"] += 1
                    continue
                if classification.is_rejected:
                    logger.debug(
                        "Crawl run {} candidate {} classified out-of-scope; not persisted",
                        crawl_run_id,
                        normalized_url,
                    )
                    stats["out_of_scope"] += 1
                    continue
                # In-scope: persist the raw article
                try:
                    raw_article = await ArticleRawRepository.create_one(
                        {
                            "id": pre_id,
                            "source_id": source.id,
                            "original_url": normalized_url,
                            "url_hash": url_hash,
                            "title_original": extracted.title or candidate.title,
                            "text_original": extracted.text,
                            "raw_html": extracted.raw_html,
                            "source_categories": extracted.source_categories,
                            "source_tags": extracted.source_tags,
                            "metadata_extracted_at": datetime.now(timezone.utc),
                            "language": source.language,
                            "published_at": extracted.published_at or candidate.published_at,
                            "crawl_run_id": crawl_run_id,
                        }
                    )
                    await source_image_service.store_candidates(raw_article.id, source.id, extracted.image_candidates)
                    stats["raw_created"] += 1
                    raw_article_pairs.append((raw_article, classification))
                    logger.debug(
                        "Crawl run {} persisted in-scope raw article {} from {}",
                        crawl_run_id,
                        raw_article.id,
                        normalized_url,
                    )
                except IntegrityError as exc:
                    if CrawlerPipelineService._is_duplicate_url_hash_error(exc):
                        stats["duplicates"] += 1
                        logger.info(
                            "Crawl run {} candidate {} became duplicate during raw insert; skipping",
                            crawl_run_id,
                            normalized_url,
                        )
                        continue
                    logger.exception("Failed to persist candidate {}", normalized_url)
                    stats["failed"] += 1
                except Exception:
                    logger.exception("Failed to persist candidate {}", normalized_url)
                    stats["failed"] += 1

        except Exception:
            logger.exception("Failed to fetch source {}", source.url)
            stats["failed"] += 1
        return stats, raw_article_pairs

    @staticmethod
    async def _fetch_candidates(source: Source) -> list[ArticleCandidate]:
        """Fetch article candidates according to source type."""
        config = SourceConfig.from_raw(getattr(source, "config", None))
        source_type = source.source_type.value if hasattr(source.source_type, "value") else str(source.source_type)
        if source_type == "rss":
            return await rss_fetcher.fetch(source.url, config)
        if source_type == "sitemap":
            return await sitemap_fetcher.fetch(source.url, config)
        if source_type == "listing_page":
            return await listing_page_fetcher.fetch(source.url, config)
        logger.warning("Unknown source type {} for source {}", source_type, source.id)
        return []

    @staticmethod
    def _is_duplicate_url_hash_error(exc: IntegrityError) -> bool:
        """Return whether an integrity error is the raw URL hash uniqueness race."""
        error_text = str(exc)
        return "articles_raw_url_hash_key" in error_text or "url_hash" in error_text

    @staticmethod
    async def _process_raw_article(
        raw_article_pairs: list[tuple[ArticleRaw, ClassificationResult]],
    ) -> dict[str, int]:
        """Create grouped AI drafts from pre-classified in-scope raw articles.

        Classification has already been applied during ingestion (in ``fetch_source``).
        This method receives (raw_article, classification) pairs and groups them by
        editorial category before creating one processed draft per category group.
        """
        stats = {"drafted": 0, "rejected": 0, "archived": 0, "human_review": 0, "failed": 0}
        if not raw_article_pairs:
            logger.debug("Skipping raw article processing because the batch is empty")
            return stats

        logger.info("Processing {} pre-classified raw articles into grouped drafts", len(raw_article_pairs))
        eligible_contexts: list[dict[str, Any]] = []
        for raw_article, classification in raw_article_pairs:
            source = await CrawlerPipelineService._get_raw_source(raw_article)
            scores = article_scorer.score(source.trust_score, raw_article.published_at, classification)
            routing_score = scores["vietnam_relevance"]
            decision = article_scorer.route(routing_score, scores["slovakia_impact"])

            # Persist routing decision and score to raw article for auditability (VAL-ROUTING-007)
            await ArticleRawRepository.update(
                raw_article.id,
                {
                    "routing_decision": decision,
                    "routing_score": routing_score,
                    "routing_score_payload": scores,
                },
            )

            if decision != RawRoutingDecision.GENERATE_DRAFT:
                logger.debug(
                    "Raw article {} routed {} (vietnam_relevance={:.2f}); not eligible for rewrite",
                    raw_article.id,
                    decision.value,
                    routing_score,
                )
                if decision == RawRoutingDecision.REJECT:
                    stats["rejected"] += 1
                elif decision == RawRoutingDecision.ARCHIVE:
                    stats["archived"] += 1
                elif decision == RawRoutingDecision.HUMAN_REVIEW:
                    stats["human_review"] += 1
                continue

            logger.debug(
                "Raw article {} routed generate_draft (vietnam_relevance={:.2f}); eligible for rewrite",
                raw_article.id,
                routing_score,
            )
            article_context = {
                "raw_article": raw_article,
                "classification": classification,
                "scores": scores,
                "source": source,
                # Audit 2026-12: only the PRIMARY category is used.
                "category": classification.categories[0] if classification.categories else "community-news",
            }
            eligible_contexts.append(article_context)

        # Audit 2026-12: group by EVENT (embeddings / lexical similarity), not by
        # category, skip events already drafted in recent runs and cap drafts per run.
        grouped_articles: list[tuple[str, list[dict[str, Any]]]] = []
        clusters = await event_clusterer.cluster(eligible_contexts)
        recent_titles = await CrawlerPipelineService._recent_drafted_titles(
            exclude_ids=[str(ctx["raw_article"].id) for ctx in eligible_contexts]
        )
        for cluster in clusters:
            seed_title = cluster.seed["raw_article"].title_original
            if is_repeat_of_recent(seed_title, recent_titles):
                reason = "repeat_of_recent_event"
            elif len(grouped_articles) >= max(1, settings.max_drafts_per_run):
                reason = "daily_draft_cap"
            else:
                grouped_articles.append((cluster.category, cluster.contexts))
                continue
            stats["archived"] += len(cluster.contexts)
            for ctx in cluster.contexts:
                await ArticleRawRepository.update(
                    ctx["raw_article"].id,
                    {"routing_decision": RawRoutingDecision.ARCHIVE, "rewrite_failure_reason": reason},
                )
            logger.info("Event cluster '{}' archived ({}), {} articles", seed_title, reason, len(cluster.contexts))

        # Track which raw article IDs were successfully linked to a processed draft.
        # Used to record explicit failure evidence for raws whose every category group
        # rewrite attempt failed (VAL-ROUTING-009, VAL-CROSS-002).
        successfully_linked_raw_ids: set[str] = set()

        for category, article_contexts in grouped_articles:
            raw_articles_in_group = [ctx["raw_article"] for ctx in article_contexts]
            try:
                logger.debug("Creating grouped draft for category {} with {} raw articles", category, len(article_contexts))
                article = await CrawlerPipelineService._create_grouped_draft(category, article_contexts)
                stats["drafted"] += 1
                if getattr(article, "needs_human_review", False):
                    stats["human_review"] += 1
                for raw_article in raw_articles_in_group:
                    successfully_linked_raw_ids.add(str(raw_article.id))
            except Exception as exc:
                logger.exception("Failed to create grouped draft for category {}", category)
                stats["failed"] += 1
                # Record explicit rewrite failure reason on each raw that is not yet
                # covered by a successful processed-article link from another category group.
                failure_reason = f"Rewrite failed for category group '{category}': {type(exc).__name__}: {exc}"
                for raw_article in raw_articles_in_group:
                    if str(raw_article.id) not in successfully_linked_raw_ids:
                        try:
                            await ArticleRawRepository.update(
                                raw_article.id,
                                {"rewrite_failure_reason": failure_reason},
                            )
                            logger.warning(
                                "Recorded rewrite failure for raw article {} (category={}): {}",
                                raw_article.id,
                                category,
                                failure_reason,
                            )
                        except Exception:
                            logger.exception(
                                "Failed to record rewrite failure reason for raw article {} (category={})",
                                raw_article.id,
                                category,
                            )

        # Cleanup: clear stale rewrite_failure_reason for any raw that ended up
        # successfully linked via a later category group.  When a multi-category
        # raw's first group fails and writes failure_reason, a subsequent
        # successful group must clear that stale reason so the raw has exactly
        # one terminal outcome (success), not both a link and a stale error.
        for raw_id in successfully_linked_raw_ids:
            try:
                await ArticleRawRepository.update(
                    raw_id,
                    {"rewrite_failure_reason": None},
                )
                logger.debug(
                    "Cleared stale rewrite_failure_reason for successfully linked raw article {}",
                    raw_id,
                )
            except Exception:
                logger.exception(
                    "Failed to clear rewrite_failure_reason for raw article {}",
                    raw_id,
                )

        return stats

    @staticmethod
    async def _recent_drafted_titles(exclude_ids: list[str]) -> list[str]:
        """Original titles of raw articles drafted within REPEAT_EVENT_WINDOW_HOURS."""
        since = datetime.now(timezone.utc) - timedelta(hours=settings.repeat_event_window_hours)
        query = ArticleRaw.filter(
            routing_decision=RawRoutingDecision.GENERATE_DRAFT,
            fetched_at__gte=since,
            rewrite_failure_reason__isnull=True,
        )
        if exclude_ids:
            query = query.exclude(id__in=exclude_ids)
        return list(await query.values_list("title_original", flat=True))

    @staticmethod
    async def _create_grouped_draft(
        category: str,
        article_contexts: list[dict[str, Any]],
        editor_note: str | None = None,
        force_review: bool = False,
        extra_flags: list[str] | None = None,
    ) -> ArticleProcessed:
        """Create one processed draft for an event cluster (or an editor tip) and return it."""
        # Audit 2026-12: keep only the most relevant sources (default 5) so a draft
        # stays about one topic instead of a 15-source round-up.
        article_contexts = sorted(
            article_contexts,
            key=lambda ctx: (ctx["scores"].get("vietnam_relevance", 0), ctx["scores"].get("overall", 0)),
            reverse=True,
        )[: max(1, settings.max_sources_per_draft)]
        classifications = [context["classification"] for context in article_contexts]
        raw_articles = [context["raw_article"] for context in article_contexts]
        logger.info(
            "Building grouped draft for category {} from {} raw articles",
            category,
            len(raw_articles),
        )
        priority = CrawlerPipelineService._max_priority([classification.priority for classification in classifications])
        tags = sorted({tag for classification in classifications for tag in classification.tags})[:10]
        flags = sorted({flag for classification in classifications for flag in classification.flags})
        scores = CrawlerPipelineService._aggregate_scores([context["scores"] for context in article_contexts])
        logger.info(
            "Grouped draft category {} aggregated metadata: priority={}, tags={}, flags={}, overall_score={}",
            category,
            priority.value if hasattr(priority, "value") else priority,
            tags,
            flags,
            scores.get("overall", 0),
        )

        logger.info("Grouped draft category {} collecting source images", category)
        # Audit 2026-12: photos from news agencies (TASR, SITA, AP...) must not be
        # republished without a licence. Source photos are used only from sources
        # whose config says images_allowed (licence / official permission), with the
        # credit from image_credit; USE_SOURCE_IMAGES=true allows all sources.
        # Otherwise an illustration is generated.
        photo_rules = CrawlerPipelineService._photo_rules([ctx["source"] for ctx in article_contexts])
        source_images = await CrawlerPipelineService._source_image_snapshot(raw_articles, photo_rules)
        logger.info(
            "Grouped draft category {} collected {} source images",
            category,
            len(source_images),
        )

        source_articles = [
            RewriteSourceArticle(
                title=raw_article.title_original,
                text=raw_article.text_original,
                source_url=raw_article.original_url,
                language=(
                    raw_article.language.value
                    if hasattr(raw_article.language, "value")
                    else str(raw_article.language)
                ),
                published_at=raw_article.published_at.isoformat() if raw_article.published_at else "",
            )
            for raw_article in raw_articles
        ]
        correlation_id = uuid7()
        logger.info("Grouped draft category {} starting rewrite pass", category)
        rewritten = await article_rewriter.rewrite(
            title=raw_articles[0].title_original,
            text="\n\n".join(raw_article.text_original for raw_article in raw_articles),
            source_url=raw_articles[0].original_url,
            categories=[category],
            priority=priority,
            output_language=DEFAULT_REWRITE_LANGUAGE,
            source_articles=source_articles,
            request_image_prompt=not source_images,
            correlation_id=correlation_id,
            editor_note=editor_note,
        )
        # 2026-12: drafts with Slovak title/text reached the Vietnamese site. Check the language
        # deterministically; retry the rewrite once, otherwise the draft must wait for an editor.
        language_check = check_vietnamese_article(
            title=rewritten.title,
            summary=rewritten.summary,
            content=rewritten.content,
            seo_title=rewritten.seo_title,
            seo_description=rewritten.seo_description,
        )
        if not language_check.ok:
            logger.warning(
                "Grouped draft category {} rewrite not in Vietnamese ({}); retrying once",
                category,
                ", ".join(language_check.problems),
            )
            retry_note = (
                ((editor_note or "").strip() + "\n").lstrip()
                + "LANGUAGE: the previous attempt was not in Vietnamese. Write title, summary, content, seo_title, "
                "seo_description and tags ONLY in Vietnamese (tiếng Việt); keep Slovak words only for proper names."
            )
            try:
                rewritten = await article_rewriter.rewrite(
                    title=raw_articles[0].title_original,
                    text="\n\n".join(raw_article.text_original for raw_article in raw_articles),
                    source_url=raw_articles[0].original_url,
                    categories=[category],
                    priority=priority,
                    output_language=DEFAULT_REWRITE_LANGUAGE,
                    source_articles=source_articles,
                    request_image_prompt=not source_images,
                    correlation_id=correlation_id,
                    editor_note=retry_note,
                )
            except Exception:
                logger.exception("Grouped draft category {} language retry failed; keeping first draft", category)
            language_check = check_vietnamese_article(
                title=rewritten.title,
                summary=rewritten.summary,
                content=rewritten.content,
                seo_title=rewritten.seo_title,
                seo_description=rewritten.seo_description,
            )
        if not language_check.ok:
            logger.warning(
                "Grouped draft category {} still not in Vietnamese ({}); forcing human review",
                category,
                ", ".join(language_check.problems),
            )
            force_review = True
            extra_flags = list(extra_flags or []) + ["not_vietnamese"]
        slug = article_rewriter.make_slug(rewritten.title)
        article_id = uuid7()
        generated_image: GeneratedImageResult | None = None
        logger.info(
            "Grouped draft category {} rewrite complete: title={}, slug={}, image_prompt_requested={}",
            category,
            rewritten.title,
            slug,
            not source_images,
        )
        if not source_images:
            logger.info("Grouped draft category {} starting image generation", category)
            try:
                generated_image = await image_generator.generate_image(
                    rewritten.image_prompt or "",
                    article_id,
                    correlation_id=correlation_id,
                )
                source_images = [generated_image.source_image_snapshot()]
                logger.info(
                    "Grouped draft category {} image generation complete: generated_image_id={}",
                    category,
                    generated_image.id,
                )
            except Exception:
                # Do not lose the whole draft because the illustration failed;
                # the editor (or the WordPress category default) supplies an image.
                logger.exception("Image generation failed for category {}; continuing without image", category)
                generated_image = None
                source_images = []
                flags = sorted(set(flags) | {"no_image"})

        verification = await article_verifier.verify(
            title=rewritten.title,
            content=rewritten.content,
            sources=[(raw_article.original_url, raw_article.text_original or "") for raw_article in raw_articles],
            correlation_id=correlation_id,
        )
        flags = sorted(set(flags) | set(verification.flags))
        logger.info("Grouped draft category {} verification: {}", category, verification.status)

        publish_recommendation = ArticleRewriter.normalize_publish_recommendation(
            getattr(rewritten, "publish_recommendation", None),
        )
        # Audit 2026-12: the rewriting model must not approve its own text.
        # Auto-approval only when explicitly enabled, the score is high enough and
        # the category is not a sensitive one (residency, visa, tax, ...).
        sensitive = category in set(settings.review_required_categories)
        official = all(
            int(getattr(ctx["source"], "trust_score", 0) or 0) >= settings.official_source_min_trust
            for ctx in article_contexts
        )
        flags = sorted(
            set(flags)
            | set(extra_flags or [])
            | ({"sensitive"} if sensitive else set())
            | ({"official_source"} if official else set())
        )
        auto_ok = CrawlerPipelineService.auto_approve_decision(
            overall=float(scores.get("overall", 0)),
            sensitive=sensitive,
            official=official,
            verification_status=verification.status,
            publish_recommendation=publish_recommendation,
            force_review=force_review,
        )
        needs_human_review = not auto_ok
        status = ProcessedStatus.APPROVED if auto_ok else ProcessedStatus.DRAFT
        if needs_human_review:
            flags = sorted(set(flags) | {"needs_review"})
        else:
            flags = sorted(flag for flag in flags if flag != "needs_review")

        images_generated = generated_image.historical_metadata() if generated_image else {}
        try:
            logger.info("Grouped draft category {} persisting processed article {}", category, article_id)
            async with in_transaction() as connection:
                article = await ArticleProcessedRepository.create_one(
                    {
                        "id": article_id,
                        "language": DEFAULT_REWRITE_LANGUAGE,
                        "title": rewritten.title,
                        "summary": rewritten.summary,
                        "content": CrawlerPipelineService.with_photo_credit(rewritten.content, source_images),
                        "images_generated": images_generated,
                        "source_images": source_images,
                        "categories": [category],
                        "tags": rewritten.tags or tags,
                        "priority": priority,
                        "needs_human_review": needs_human_review,
                        "status": status,
                        "slug": slug,
                        "scores": scores,
                        "seo_title": rewritten.seo_title or rewritten.title,
                        "seo_description": rewritten.seo_description or rewritten.summary,
                        "flags": flags,
                        "recommendation_what_happened": getattr(rewritten, "what_happened", ""),
                        "recommendation_impact": getattr(rewritten, "impact_to_vietnamese_in_slovakia", ""),
                        "recommendation_publish": publish_recommendation,
                        "recommendation_reason": "\n\n".join(
                            part
                            for part in (
                                getattr(rewritten, "recommendation_reason", ""),
                                f"[verification: {verification.status}] {verification.report}".strip(),
                            )
                            if part
                        ),
                    },
                    using_db=connection,
                )
                logger.debug(
                    "Grouped draft category {} created processed article {} and linking {} raw articles",
                    category,
                    article.id,
                    len(raw_articles),
                )
                if generated_image:
                    await GeneratedImageRepository.create_one(
                        generated_image.database_payload(article.id),
                        using_db=connection,
                    )
                for index, raw_article in enumerate(raw_articles):
                    source_role = "primary" if index == 0 else "supporting"
                    await ArticleProcessedRepository.link_raw(
                        article.id,
                        raw_article.id,
                        source_role=source_role,
                        using_db=connection,
                    )
        except Exception as e:
            logger.error("Grouped draft category {} failed during persistence: {}", category, str(e))
            if generated_image:
                await image_generator.delete_file(generated_image.local_path)
            raise

        await llm_usage_service.link_correlation(correlation_id, article.id)
        logger.info(
            "Grouped draft category {} completed successfully: processed_article_id={}, raw_count={}",
            category,
            article.id,
            len(raw_articles),
        )
        return article

    @staticmethod
    def auto_approve_decision(
        *,
        overall: float,
        sensitive: bool,
        official: bool,
        verification_status: str,
        publish_recommendation: str,
        force_review: bool = False,
    ) -> bool:
        """Return whether a draft is approved without a human.

        Regular lane: AUTO_APPROVE, score >= AUTO_APPROVE_MIN_OVERALL, not a sensitive category.
        Fast lane: every source is official (trust >= OFFICIAL_SOURCE_MIN_TRUST), the fact check
        really ran and passed, score >= AUTO_APPROVE_OFFICIAL_MIN_OVERALL -> sensitive topics too.
        Editor tips (force_review) and drafts the writer itself flags for review never auto-approve.
        """
        if force_review or publish_recommendation != "publish":
            return False
        regular_lane = (
            settings.auto_approve
            and verification_status in {"passed", "disabled"}
            and overall >= settings.auto_approve_min_overall
            and not sensitive
        )
        official_lane = (
            settings.auto_approve_official
            and official
            and verification_status == "passed"
            and overall >= settings.auto_approve_official_min_overall
        )
        return bool(regular_lane or official_lane)

    @staticmethod
    async def _notify_run(started_at: datetime, stats: dict[str, Any], warnings: list[str]) -> None:
        """Webhook digest + e-mail with one-click review links for drafts of this run."""
        created = await ArticleProcessed.filter(created_at__gte=started_at).order_by("-created_at")
        needs_review = [a for a in created if a.status == ProcessedStatus.DRAFT and a.needs_human_review]
        auto_approved = [a for a in created if a.status == ProcessedStatus.APPROVED]
        waiting = await ArticleProcessed.filter(status=ProcessedStatus.DRAFT, needs_human_review=True).count()
        message, is_alert = build_run_digest(stats, warnings, waiting)
        await send_alert(message, email=False)
        if needs_review or auto_approved or is_alert:
            alerts = message.split("POZOR: ", 1)[1].split("; ") if "POZOR: " in message else []
            subject, text, html = build_digest_email(needs_review, auto_approved, alerts, run_label(started_at))
            await send_email(subject, text, html)

    @staticmethod
    async def process_tip(
        url: str,
        category: str | None = None,
        editor_note: str | None = None,
        pasted_text: str | None = None,
    ) -> dict[str, Any]:
        """Turn one link pasted by an editor into a draft waiting in Review.

        The editor already decided the story is relevant, so the routing threshold
        is skipped; extraction, classification (for category/tags), rewrite,
        fact verification and image generation run as for crawled news, and the
        draft always needs human review. ``pasted_text`` is used when the page
        cannot be read (paywall, Facebook, PDF) or is shorter than the pasted text.
        """
        month = datetime.now(timezone.utc).strftime("%Y-%m")
        budget = await BudgetRepository.get_month_summary(month, settings.monthly_budget_usd)
        if budget.spent_usd >= settings.monthly_budget_usd * settings.budget_stop_ratio:
            raise TipError("Mesačný rozpočet na AI je vyčerpaný.")

        normalized_url = url_normalizer.normalize(url.strip())
        url_hash = url_normalizer.hash_url(normalized_url)
        raw_article = await ArticleRaw.get_or_none(url_hash=url_hash)
        if raw_article is not None:
            processed_ids = list(await ArticleRawRepository.get_processed_ids(raw_article.id))
            if processed_ids:
                existing = await ArticleProcessed.get(id=processed_ids[0])
                return {"status": "exists", "article_id": str(existing.id), "title": existing.title}

        text = (pasted_text or "").strip()
        if raw_article is None:
            extracted = None
            try:
                extracted = await article_extractor.extract(normalized_url)
            except ShortTextError:
                if not text:
                    raise TipError("Text stránky sa nedá prečítať (paywall alebo JavaScript). Vložte text článku do poľa Text.")
            except Exception as exc:
                if not text:
                    raise TipError(f"Stránku sa nepodarilo stiahnuť ({type(exc).__name__}). Vložte text článku do poľa Text.") from exc
            body = extracted.text if extracted and len(extracted.text) >= len(text) else text
            title = (extracted.title if extracted else "") or body.split("\n", 1)[0][:200]
            source = await CrawlerPipelineService._tips_source()
            raw_article = await ArticleRawRepository.create_one(
                {
                    "source_id": source.id,
                    "original_url": normalized_url,
                    "url_hash": url_hash,
                    "title_original": title,
                    "text_original": body,
                    "raw_html": extracted.raw_html if extracted else None,
                    "source_categories": extracted.source_categories if extracted else [],
                    "source_tags": extracted.source_tags if extracted else [],
                    "metadata_extracted_at": datetime.now(timezone.utc),
                    "language": source.language,
                    "published_at": extracted.published_at if extracted else None,
                }
            )
            if extracted and settings.use_source_images:
                await source_image_service.store_candidates(raw_article.id, source.id, extracted.image_candidates)
        elif text and len(text) > len(raw_article.text_original or ""):
            await ArticleRawRepository.update(raw_article.id, {"text_original": text})
            raw_article.text_original = text

        active_categories = await CategoryRepository.get_active()
        category_slugs = {item.slug for item in active_categories}
        classification = ClassificationResult(raw_article_id=str(raw_article.id), is_rejected=False)
        try:
            batch = await article_classifier.classify(
                [ClassificationInput(raw_article_id=str(raw_article.id), title=raw_article.title_original, text=raw_article.text_original or "")],
                [ClassificationCategory(slug=item.slug, label_vi=item.label_vi) for item in active_categories],
                correlation_id=uuid7(),
            )
            if batch.items:
                classification = batch.items[0]
        except Exception:
            logger.exception("Tip classification failed for {}; continuing with editor category", normalized_url)
        chosen = category if category in category_slugs else (classification.categories[0] if classification.categories else "community-news")
        classification.categories = [chosen]

        source = await CrawlerPipelineService._get_raw_source(raw_article)
        scores = article_scorer.score(source.trust_score, raw_article.published_at, classification)
        await ArticleRawRepository.update(
            raw_article.id,
            {
                "routing_decision": RawRoutingDecision.GENERATE_DRAFT,
                "routing_score": scores["vietnam_relevance"],
                "routing_score_payload": scores,
                "rewrite_failure_reason": None,
            },
        )
        context = {
            "raw_article": raw_article,
            "classification": classification,
            "scores": scores,
            "source": source,
            "category": chosen,
        }
        article = await CrawlerPipelineService._create_grouped_draft(
            chosen,
            [context],
            editor_note=editor_note,
            force_review=True,
            extra_flags=["editor_tip"] + (["classifier_rejected"] if classification.is_rejected else []),
        )
        return {"status": "created", "article_id": str(article.id), "title": article.title}

    @staticmethod
    async def _tips_source() -> Source:
        """Inactive pseudo-source that owns editor tips (never crawled)."""
        source = await Source.get_or_none(url=TIPS_SOURCE_URL)
        if source is None:
            source = await Source.create(
                name="Tipy redakcie",
                url=TIPS_SOURCE_URL,
                source_type=SourceType.LISTING_PAGE,
                active=False,
                trust_score=8,
                language=Language.SK,
            )
        return source

    @staticmethod
    async def _get_raw_source(raw_article: ArticleRaw) -> Source:
        """Return the source for a raw article in ORM and test contexts."""
        source = raw_article.source
        if isawaitable(source):
            return await source
        return source

    @staticmethod
    def _photo_rules(sources: list[Any]) -> dict[str, str]:
        """Map source id -> photo credit for sources whose photos may be republished."""
        rules: dict[str, str] = {}
        for source in sources:
            config = getattr(source, "config", None) or {}
            if settings.use_source_images or config.get("images_allowed") is True:
                credit = str(config.get("image_credit") or "").strip() or str(getattr(source, "name", "") or "")
                rules[str(source.id)] = credit
        return rules

    @staticmethod
    async def _source_image_snapshot(
        raw_articles: list[ArticleRaw],
        photo_rules: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        """Return verified source images (only from permitted sources) with one cover, primary-first."""
        images: list[dict[str, Any]] = []
        for raw_article in raw_articles:
            source_id = str(getattr(raw_article, "source_id", "") or "")
            if photo_rules is not None and source_id not in photo_rules:
                continue
            credit = (photo_rules or {}).get(source_id, "")
            for image in await ArticleRawRepository.get_images(raw_article.id):
                serialized = source_image_service.serialize(image)
                serialized["raw_article_id"] = str(raw_article.id)
                serialized["image_origin"] = "source"
                serialized["credit"] = credit
                serialized["is_cover"] = len(images) == 0
                images.append(serialized)
        return images

    @staticmethod
    def photo_credit_line(source_images: list[dict[str, Any]]) -> str:
        """'Ảnh: TASR' for the cover photo taken from a permitted source, else ''."""
        cover = next((img for img in source_images if img.get("is_cover")), source_images[0] if source_images else None)
        if not cover or cover.get("image_origin") != "source" or not cover.get("credit"):
            return ""
        return f"Ảnh: {cover['credit']}"

    @staticmethod
    def with_photo_credit(content: str, source_images: list[dict[str, Any]]) -> str:
        """Append the photo credit line to the article body once."""
        line = CrawlerPipelineService.photo_credit_line(source_images)
        if not line or line in (content or ""):
            return content
        return (content or "").rstrip() + "\n\n" + line

    @staticmethod
    def _max_priority(priorities: list[Priority]) -> Priority:
        """Return the highest editorial priority from a list."""
        priority_rank = {
            Priority.LOW: 0,
            Priority.MEDIUM: 1,
            Priority.HIGH: 2,
            Priority.HOT_NEWS: 3,
        }
        return max(priorities, key=lambda priority: priority_rank[priority]) if priorities else Priority.MEDIUM

    @staticmethod
    def _aggregate_scores(score_items: list[dict[str, float]]) -> dict[str, float]:
        """Average score components for a grouped draft."""
        if not score_items:
            return {}
        keys = sorted({key for scores in score_items for key in scores})
        aggregated = {
            key: round(sum(float(scores.get(key, 0.0)) for scores in score_items) / len(score_items), 2)
            for key in keys
        }
        aggregated["source_count"] = float(len(score_items))
        return aggregated

crawler_pipeline_service = CrawlerPipelineService()
