"""Article scoring service."""

from datetime import datetime, timezone

from app.config.constants import Priority, RawRoutingDecision
from app.crawler.classifier import ClassificationResult

# Mapping from editorial priority to SEO score (0-100 scale).
_PRIORITY_SEO_SCORE: dict[Priority, float] = {
    Priority.LOW: 25.0,
    Priority.MEDIUM: 50.0,
    Priority.HIGH: 75.0,
    Priority.HOT_NEWS: 100.0,
}


class ArticleScorer:
    """Compute six-factor 0-100 scores and deterministic routing decisions."""

    @staticmethod
    def score(
        trust_score: int,
        published_at: datetime | None,
        classification: ClassificationResult,
        now: datetime | None = None,
    ) -> dict[str, float]:
        """Return a six-factor score payload for a candidate article.

        Factors
        -------
        vietnam_relevance
            How relevant the article is for Vietnamese people in Slovakia.
            Derived from ``classification.relevance_hits`` (each hit = 20 points,
            capped at 100).
        slovakia_impact
            How impactful the event is for life in Slovakia.
            Derived from ``classification.impact_hits`` (each hit = 20 points,
            capped at 100).
        freshness
            Time-decay score (0-100).  Articles within 6 hours score 100;
            articles 72+ hours old score 0; between 6-72 hours decay linearly.
        source_quality
            Trust level of the originating source scaled to 0-100.
            ``trust_score`` (0-10) is multiplied by 10.
        seo_score
            Editorial discoverability proxy derived from classifier priority
            (LOW=25, MEDIUM=50, HIGH=75, HOT_NEWS=100).
        community_interest
            Engagement signal based on tag and flag count.
            Each tag or flag contributes 10 points, capped at 100.
        overall
            Equal-weight arithmetic mean of the six dimensions above.
        """
        current_time = now or datetime.now(timezone.utc)

        vietnam_relevance = min(100.0, max(0.0, float(classification.relevance_hits) * 20.0))
        slovakia_impact = min(100.0, max(0.0, float(classification.impact_hits) * 20.0))
        freshness = max(0.0, min(100.0, ArticleScorer._freshness_score_100(published_at, current_time)))
        source_quality = min(100.0, max(0.0, float(trust_score) * 10.0))
        seo_score = _PRIORITY_SEO_SCORE.get(classification.priority, 50.0)
        community_interest = min(
            100.0,
            max(0.0, (len(classification.tags) + len(classification.flags)) * 10.0),
        )
        overall = (
            vietnam_relevance + slovakia_impact + freshness + source_quality + seo_score + community_interest
        ) / 6.0

        return {
            "vietnam_relevance": round(vietnam_relevance, 2),
            "slovakia_impact": round(slovakia_impact, 2),
            "freshness": round(freshness, 2),
            "source_quality": round(source_quality, 2),
            "seo_score": round(seo_score, 2),
            "community_interest": round(community_interest, 2),
            "overall": round(overall, 2),
        }

    @staticmethod
    def route(vietnam_relevance: float, slovakia_impact: float = 100.0) -> RawRoutingDecision:
        """Return the routing decision for a raw article based on vietnam_relevance.

        Thresholds (exact, boundary-inclusive on the lower bound):

        ============  ===========  =================
        Lower bound   Upper bound  Decision
        ============  ===========  =================
        relevance >= ROUTING_MIN_RELEVANCE AND impact >= ROUTING_MIN_IMPACT -> generate_draft
        otherwise                                                           -> reject
        ============  ===========  =================

        Audit 2026-12: the former single threshold (relevance >= 30) let ~94 % of
        candidates through. Both thresholds now come from settings
        (ROUTING_MIN_RELEVANCE, default 60 = 3 relevance hits; ROUTING_MIN_IMPACT,
        default 40 = 2 impact hits).
        """
        from app.config.settings import settings

        if vietnam_relevance >= settings.routing_min_relevance and slovakia_impact >= settings.routing_min_impact:
            return RawRoutingDecision.GENERATE_DRAFT
        return RawRoutingDecision.REJECT

    @staticmethod
    def _freshness_score_100(published_at: datetime | None, now: datetime) -> float:
        """Return freshness score on the 0-100 scale with 72-hour decay."""
        if published_at is None:
            return 50.0
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)
        hours = max(0.0, (now - published_at).total_seconds() / 3600)
        if hours <= 6:
            return 100.0
        if hours >= 72:
            return 0.0
        return round(100.0 * (1.0 - ((hours - 6.0) / 66.0)), 2)


article_scorer = ArticleScorer()
