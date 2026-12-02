"""LLM-based batch article classifier."""

from hashlib import sha256
from uuid import UUID

from pydantic import BaseModel, Field
from uuid_extensions import uuid7

from app.config.constants import OPENAI_CLASSIFIER_MODEL, Priority
from app.config.settings import settings
from app.services.llm_usage_service import llm_usage_service

try:
    from openai import AsyncOpenAI
except ModuleNotFoundError:  # pragma: no cover - exercised only in minimal local envs
    AsyncOpenAI = None


class ClassificationError(RuntimeError):
    """Raised when article classification cannot be completed."""


class ClassificationInput(BaseModel):
    """Input item for LLM batch classification."""

    raw_article_id: str
    title: str
    text: str


class ClassificationCategory(BaseModel):
    """Active database category exposed to the LLM classifier."""

    slug: str
    label_vi: str


class ClassificationResult(BaseModel):
    """Classification result for one raw article."""

    raw_article_id: str
    is_rejected: bool
    categories: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    priority: Priority = Priority.LOW
    flags: list[str] = Field(default_factory=list)
    relevance_hits: int = Field(default=0, ge=0)
    impact_hits: int = Field(default=0, ge=0)


class BatchClassificationResult(BaseModel):
    """Structured LLM classification output for a batch."""

    items: list[ClassificationResult]


class ArticleClassifier:
    """Classify raw articles into editorial categories with an LLM."""

    def __init__(self) -> None:
        """Initialize optional OpenAI client."""
        self.client = (
            AsyncOpenAI(api_key=settings.openai_api_key)
            if settings.openai_api_key and AsyncOpenAI
            else None
        )

    async def classify(
        self,
        articles: list[ClassificationInput],
        categories: list[ClassificationCategory],
        correlation_id: UUID | None = None,
    ) -> BatchClassificationResult:
        """Classify a batch of raw articles into section-6 categories."""
        if not articles:
            return BatchClassificationResult(items=[])
        if not categories:
            raise ClassificationError("No active database categories are configured")
        if self.client is None:
            raise ClassificationError("OpenAI client is not configured")

        prompt = self._build_prompt(articles, categories)
        attempt = await llm_usage_service.start_attempt(
            correlation_id=correlation_id or uuid7(),
            model=OPENAI_CLASSIFIER_MODEL,
            operation="classification",
            provider="openai",
            prompt_hash=self.prompt_hash(prompt),
        )
        try:
            completion = await self.client.beta.chat.completions.parse(
                model=OPENAI_CLASSIFIER_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an editor for NguoiViet.sk. Return only valid structured output.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format=BatchClassificationResult,
                temperature=0,
            )
        except Exception as exc:
            await llm_usage_service.fail_attempt(attempt, exc)
            raise
        usage = getattr(completion, "usage", None)
        await llm_usage_service.finalize_attempt(
            attempt,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) if usage else 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) if usage else 0,
            token_details=self._openai_token_details(usage),
            provider_response_id=str(getattr(completion, "id", "") or "") or None,
        )
        parsed = completion.choices[0].message.parsed
        if parsed is None:
            raise ClassificationError("OpenAI did not return parsed classifications")
        return self._normalize_result(parsed, categories)

    @staticmethod
    def _openai_token_details(usage: object | None) -> dict[str, int]:
        """Return billable OpenAI token categories from a completion usage object."""
        if usage is None:
            return {}
        prompt_details = getattr(usage, "prompt_tokens_details", None)
        return {
            "input_tokens": getattr(usage, "prompt_tokens", 0),
            "cached_input_tokens": getattr(prompt_details, "cached_tokens", 0) if prompt_details else 0,
            "output_tokens": getattr(usage, "completion_tokens", 0),
        }

    @staticmethod
    def prompt_hash(prompt: str) -> str:
        """Return prompt hash for audit/debug logging."""
        return sha256(prompt.encode("utf-8")).hexdigest()

    @staticmethod
    def _build_prompt(articles: list[ClassificationInput], categories: list[ClassificationCategory]) -> str:
        """Build the batch classification prompt."""
        category_lines = "\n".join(f"- {category.slug}: {category.label_vi}" for category in categories)
        article_lines = []
        for article in articles:
            article_lines.append(
                "\n".join(
                    [
                        f"ID: {article.raw_article_id}",
                        f"Title: {article.title}",
                        f"Text excerpt: {article.text[:2500]}",
                    ]
                )
            )
        articles_block = "\n\n---\n\n".join(article_lines)
        return (
            "Classify each raw article for Vietnamese people living in Slovakia.\n"
            "Use only these real categories from the product taxonomy:\n"
            f"{category_lines}\n\n"
            "Return category slugs exactly as shown before each category label.\n"
            "Be strict: only a small share of articles should be accepted. General Slovak public-service news can be "
            "relevant even when Vietnamese people are not named directly, but only with a concrete effect on daily "
            "life, rights, obligations, money, documents or safety of residents in Slovakia.\n"
            "Treat immigration, residence permits, work, tax, healthcare, education, school safety, weather alerts, "
            "transport, public administration, government services, legal or police issues, social benefits, housing, "
            "consumer costs, and community-impact topics as relevant to Vietnamese people living in Slovakia when "
            "they affect daily life, rights, obligations, safety, money, documents, or access to services.\n"
            "Always reject: foreign sports results and foreign leagues, stock markets and exchange rates, foreign "
            "politics or economy without a direct effect on Slovakia, crime and accidents without practical "
            "consequences, stories about illness or death of identifiable private persons, opinion pieces.\n"
            "Use relevance_hits from 0 to 5: 0 means no practical relevance, 1 means weak indirect relevance, "
            "2 means useful general-resident relevance, 3 means clear practical relevance, 4 means strong direct "
            "relevance, and 5 means urgent or essential relevance for Vietnamese readers in Slovakia.\n"
            "Reject tabloid, horoscope, relationship drama, gossip, rumor, clickbait, unrelated foreign news, or "
            "pure politics without practical resident impact.\n"
            "For every non-rejected article, return at least one category. If an article fits multiple categories, "
            "return all relevant categories in priority order. Include concise tags, priority, flags, relevance_hits, "
            "and impact_hits. Preserve each input ID exactly as raw_article_id.\n\n"
            "Articles:\n"
            f"{articles_block}"
        )

    @staticmethod
    def _normalize_result(
        result: BatchClassificationResult,
        categories: list[ClassificationCategory],
    ) -> BatchClassificationResult:
        """Keep active category slugs and reject accepted items without one."""
        valid_slugs = {category.slug.strip().lower() for category in categories}
        for item in result.items:
            normalized_categories: list[str] = []
            for category in item.categories:
                slug = category.strip().lower()
                if slug in valid_slugs and slug not in normalized_categories:
                    normalized_categories.append(slug)
            item.categories = normalized_categories
            if not item.is_rejected and not item.categories:
                item.is_rejected = True
        return result


article_classifier = ArticleClassifier()
