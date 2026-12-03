"""Event clustering: group raw articles that report the SAME event.

Audit 2026-12: drafts used to be built per *category* ("category catch-up"),
so one article mixed unrelated stories. Newsroom aggregators (Google News,
Particle, Semafor Signals) cluster by *event* instead. This module does that
with OpenAI embeddings and falls back to a lexical title similarity when no
API key is configured or the embedding call fails.

The result is a list of ``EventCluster`` ordered by editorial value; the
pipeline creates at most ``MAX_DRAFTS_PER_RUN`` drafts from the top clusters.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Sequence
from uuid import UUID

from loguru import logger
from uuid_extensions import uuid7

from app.config.settings import settings

try:
    from openai import AsyncOpenAI
except ModuleNotFoundError:  # pragma: no cover
    AsyncOpenAI = None

EMBEDDING_MODEL = "text-embedding-3-small"

# Short Slovak/English function words that carry no event identity.
_STOPWORDS = {
    "a", "aj", "ako", "alebo", "ale", "ani", "az", "bez", "by", "co", "do", "ho", "i", "ich", "je", "jej", "jeho",
    "ju", "k", "ku", "ma", "maju", "mu", "na", "nad", "nie", "o", "od", "po", "pod", "pre", "pri", "s", "sa", "si",
    "so", "su", "ta", "tak", "to", "tu", "u", "uz", "v", "vo", "z", "za", "ze", "zo", "the", "of", "and", "in", "to",
    "for", "on", "is", "bude", "budu", "bol", "bola", "boli", "este", "len", "dnes", "vcera", "zajtra", "rok", "roku",
}


@dataclass
class EventCluster:
    """A group of raw-article contexts about one event."""

    contexts: list[dict[str, Any]] = field(default_factory=list)
    vectors: list[list[float]] = field(default_factory=list)

    @property
    def seed(self) -> dict[str, Any]:
        """The most relevant article, which defines the cluster."""
        return self.contexts[0]

    @property
    def category(self) -> str:
        """Most common primary category across members (seed wins ties)."""
        primaries = [ctx["category"] for ctx in self.contexts]
        counts = Counter(primaries)
        best = max(counts.values())
        return next(category for category in primaries if counts[category] == best)

    @property
    def priority_score(self) -> float:
        """Editorial value: best relevance + impact, small bonus for corroboration."""
        seed_scores = self.seed["scores"]
        corroboration = min(len({ctx["source"].id for ctx in self.contexts}) - 1, 3) * 5.0
        return float(seed_scores.get("vietnam_relevance", 0)) + float(seed_scores.get("slovakia_impact", 0)) + corroboration


def normalize_tokens(text: str) -> set[str]:
    """Lower-case, strip diacritics, drop stopwords and crude-stem to 6 characters."""
    folded = unicodedata.normalize("NFKD", text.lower())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    words = re.findall(r"[a-z0-9]+", folded)
    return {word[:6] for word in words if len(word) > 2 and word not in _STOPWORDS}


def lexical_similarity(left: str, right: str) -> float:
    """Overlap coefficient of normalized title tokens (robust to length differences)."""
    a, b = normalize_tokens(left), normalize_tokens(right)
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def cosine(left: Sequence[float], right: Sequence[float]) -> float:
    """Cosine similarity of two vectors."""
    dot = sum(x * y for x, y in zip(left, right))
    norm = math.sqrt(sum(x * x for x in left)) * math.sqrt(sum(y * y for y in right))
    return dot / norm if norm else 0.0


def _context_text(ctx: dict[str, Any]) -> str:
    raw = ctx["raw_article"]
    return f"{raw.title_original}\n{(raw.text_original or '')[:600]}"


class EventClusterer:
    """Greedy single-pass clustering, seeded by the most relevant articles."""

    def __init__(self) -> None:
        self.client = AsyncOpenAI(api_key=settings.openai_api_key) if settings.openai_api_key and AsyncOpenAI else None

    async def cluster(
        self,
        contexts: list[dict[str, Any]],
        correlation_id: UUID | None = None,
    ) -> list[EventCluster]:
        """Return event clusters ordered by editorial value."""
        if not contexts:
            return []
        ordered = sorted(
            contexts,
            key=lambda ctx: (ctx["scores"].get("vietnam_relevance", 0), ctx["scores"].get("overall", 0)),
            reverse=True,
        )
        vectors = await self._embed([_context_text(ctx) for ctx in ordered], correlation_id)
        clusters: list[EventCluster] = []
        for index, ctx in enumerate(ordered):
            vector = vectors[index] if vectors else []
            target = self._best_cluster(ctx, vector, clusters)
            if target is None:
                clusters.append(EventCluster(contexts=[ctx], vectors=[vector]))
            else:
                target.contexts.append(ctx)
                target.vectors.append(vector)
        clusters.sort(key=lambda cluster: cluster.priority_score, reverse=True)
        logger.info(
            "Event clustering: {} articles -> {} clusters (method={})",
            len(ordered),
            len(clusters),
            "embeddings" if vectors else "lexical",
        )
        return clusters

    @staticmethod
    def _best_cluster(ctx: dict[str, Any], vector: list[float], clusters: list[EventCluster]) -> EventCluster | None:
        best: EventCluster | None = None
        best_score = 0.0
        for cluster in clusters:
            if len(cluster.contexts) >= max(1, settings.max_sources_per_draft):
                continue
            if vector and cluster.vectors[0]:
                score = cosine(vector, cluster.vectors[0])
                threshold = settings.cluster_embedding_threshold
            else:
                score = lexical_similarity(ctx["raw_article"].title_original, cluster.seed["raw_article"].title_original)
                threshold = settings.cluster_lexical_threshold
            if score >= threshold and score > best_score:
                best, best_score = cluster, score
        return best

    async def _embed(self, texts: list[str], correlation_id: UUID | None) -> list[list[float]]:
        """Embed texts; return [] (lexical fallback) when unavailable."""
        if self.client is None or not settings.cluster_use_embeddings:
            return []
        from app.services.llm_usage_service import llm_usage_service

        attempt = await llm_usage_service.start_attempt(
            correlation_id=correlation_id or uuid7(),
            model=EMBEDDING_MODEL,
            operation="embedding",
            provider="openai",
            prompt_hash=str(len(texts)),
        )
        try:
            response = await self.client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
        except Exception as exc:
            await llm_usage_service.fail_attempt(attempt, exc)
            logger.warning("Embedding call failed ({}); using lexical clustering", type(exc).__name__)
            return []
        usage = getattr(response, "usage", None)
        tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        await llm_usage_service.finalize_attempt(
            attempt,
            prompt_tokens=tokens,
            completion_tokens=0,
            token_details={"input_tokens": tokens, "cached_input_tokens": 0, "output_tokens": 0},
        )
        return [item.embedding for item in response.data]


def is_repeat_of_recent(title: str, recent_titles: Sequence[str]) -> bool:
    """Return whether a cluster seed repeats an event drafted in recent runs."""
    return any(lexical_similarity(title, recent) >= settings.repeat_event_threshold for recent in recent_titles)


event_clusterer = EventClusterer()
