"""Vietnamese article rewriting service."""

from hashlib import sha256
from uuid import UUID

from pydantic import BaseModel, Field, field_validator
from slugify import slugify
from uuid_extensions import uuid7

from app.config.constants import DEFAULT_REWRITE_LANGUAGE, Language, OPENAI_REWRITE_MODEL, Priority
from app.config.settings import settings
from app.services.llm_usage_service import llm_usage_service

try:
    from openai import AsyncOpenAI
except ModuleNotFoundError:  # pragma: no cover - exercised only in minimal local envs
    AsyncOpenAI = None


class RewriteError(RuntimeError):
    """Raised when article rewriting cannot be completed."""


class UsageMetadata(BaseModel):
    """Token usage metadata for one model call."""

    model: str
    prompt_hash: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class RewrittenArticle(BaseModel):
    """Structured LLM rewrite output."""

    title: str
    summary: str
    content: str
    tags: list[str] = Field(default_factory=list)
    seo_title: str = ""
    seo_description: str = ""
    what_happened: str
    impact_to_vietnamese_in_slovakia: str
    publish_recommendation: str
    recommendation_reason: str
    image_prompt: str | None = None
    usage: UsageMetadata | None = None

    @field_validator("publish_recommendation", mode="before")
    @classmethod
    def validate_publish_recommendation(cls, value: object) -> str:
        """Normalize unsafe recommendation values to review."""
        return ArticleRewriter.normalize_publish_recommendation(value)


class RewriteSourceArticle(BaseModel):
    """Source article included in a grouped rewrite."""

    title: str
    text: str
    source_url: str
    language: str = ""
    published_at: str = ""


class ArticleRewriter:
    """Rewrite original source content into Vietnamese newsroom posts."""

    def __init__(self) -> None:
        """Initialize optional OpenAI client."""
        self.client = AsyncOpenAI(api_key=settings.openai_api_key) if settings.openai_api_key and AsyncOpenAI else None

    async def rewrite(
        self,
        title: str,
        text: str,
        source_url: str,
        categories: list[str],
        priority: Priority,
        output_language: Language = DEFAULT_REWRITE_LANGUAGE,
        source_articles: list[RewriteSourceArticle] | None = None,
        request_image_prompt: bool = False,
        correlation_id: UUID | None = None,
        editor_note: str | None = None,
    ) -> RewrittenArticle:
        """Rewrite article with OpenAI and return structured editorial text."""
        if self.client is None:
            raise RewriteError("OpenAI client is not configured")

        prompt = self._build_prompt(
            title,
            text,
            source_url,
            categories,
            priority,
            output_language,
            source_articles=source_articles,
            request_image_prompt=request_image_prompt,
            editor_note=editor_note,
        )
        prompt_hash = self.prompt_hash(prompt)
        attempt = await llm_usage_service.start_attempt(
            correlation_id=correlation_id or uuid7(),
            model=OPENAI_REWRITE_MODEL,
            operation="rewrite",
            provider="openai",
            prompt_hash=prompt_hash,
        )
        try:
            completion = await self.client.beta.chat.completions.parse(
                model=OPENAI_REWRITE_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an editor for NguoiViet.sk. Return only valid structured output.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format=RewrittenArticle,
                temperature=0.2,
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
            raise RewriteError("OpenAI did not return a parsed rewrite")
        source_urls = [article.source_url for article in source_articles] if source_articles else [source_url]
        parsed = self._ensure_source_citations(parsed, source_urls)
        if request_image_prompt and not (parsed.image_prompt or "").strip():
            # Audit 2026-12: do not throw away a finished rewrite for a missing prompt.
            parsed.image_prompt = f"Neutral editorial illustration, no text, no logos, no real persons: {parsed.title}"
        if not request_image_prompt:
            parsed.image_prompt = None
        usage = completion.usage
        parsed.usage = UsageMetadata(
            model=OPENAI_REWRITE_MODEL,
            prompt_hash=prompt_hash,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) if usage else 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) if usage else 0,
        )
        return parsed

    @staticmethod
    def normalize_publish_recommendation(value: object) -> str:
        """Return a strict publish/review recommendation with fail-closed default."""
        if value == "publish":
            return "publish"
        if value == "review":
            return "review"
        return "review"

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
        """Return prompt hash for audit logs."""
        return sha256(prompt.encode("utf-8")).hexdigest()

    @staticmethod
    def make_slug(title: str) -> str:
        """Return ASCII URL slug."""
        return slugify(title, max_length=60, word_boundary=True) or "tin-slovakia"

    def _build_prompt(
        self,
        title: str,
        text: str,
        source_url: str,
        categories: list[str],
        priority: Priority,
        output_language: Language,
        source_articles: list[RewriteSourceArticle] | None = None,
        request_image_prompt: bool = False,
        editor_note: str | None = None,
    ) -> str:
        """Build editorial rewrite prompt."""
        importance_instruction = ""
        # Audit 2026-12: the extra "Tại sao điều này quan trọng với bạn?" section was
        # where the model invented advice -> most fact checks failed. Dropped.
        source_block = ArticleRewriter._source_articles_block(title, text, source_url, source_articles)
        audience_instruction = ArticleRewriter._audience_instruction(output_language)
        image_instruction = ""
        output_fields = "title, 3-6 sentence summary, 150-300 word content, 5-10 tags, SEO title, and SEO description"
        if request_image_prompt:
            output_fields += ", and exactly one image_prompt"
            image_instruction = (
                "The image_prompt must describe one concrete factual editorial image that represents the rewritten "
                "article's headers and summary. Avoid logos, copyrighted characters, text-heavy images, and invented facts.\n"
            )
        return (
            f"You are the Tổng biên tập for NguoiViet.sk. Rewrite these source articles into {ArticleRewriter._language_name(output_language)} "
            "as a Vietnamese editorial article, not a sentence-by-sentence translation. "
            f"{audience_instruction}\n"
            "Write natural, fluent Vietnamese with a neutral, objective, professional digital-news tone. "
            "LANGUAGE RULE (checked automatically; a draft that breaks it is never published): title, summary, "
            "content, seo_title, seo_description and tags must be written entirely in Vietnamese (tiếng Việt) even "
            "though the sources are in Slovak. Never copy Slovak sentences or a Slovak headline. Slovak words are "
            "allowed only for proper names, place names and official names of offices or laws, ideally with a "
            "Vietnamese explanation. Only the original article titles in the '## Nguồn' list stay in Slovak.\n"
            "Use only verified facts from the provided source materials. Do not invent dates, numbers, names, "
            "policy facts, quotes, context, or next steps. Do not speculate or add personal opinions.\n"
            "Avoid clickbait and never use these phrases: gây sốc, không thể tin nổi, ai cũng bất ngờ, bạn phải xem ngay.\n"
            "Prioritize practical meaning for Vietnamese people living in Slovakia: what happened and who is affected. "
            "Minimize administrative jargon; explain necessary official terms simply. Write concise, mobile-readable "
            "paragraphs.\n"
            "STRICT SOURCING (a second model checks every sentence against the sources; unsupported sentences block "
            "publication): every sentence must be directly supported by the source articles. Do NOT add advice, tips, "
            "recommendations, warnings or calls to action (e.g. 'check your bank account', 'contact the office', "
            "'be careful', 'follow the news') unless the source itself says so. Do NOT claim that Vietnamese people "
            "are affected, targeted or interested unless the source says so; instead state factually which group the "
            "source names (e.g. 'all pensioners in Slovakia', 'Slovak citizens abroad'). Do NOT evaluate importance "
            "('this is important support'). Keep tense exact: 'will sign' is not 'signed'. Fewer sentences are "
            "better than one unsupported sentence.\n"
            "Write about ONE event or topic only: the most important one for Vietnamese readers in Slovakia among the "
            "provided sources. Ignore sources about other topics. Never write a catch-up/round-up of unrelated news.\n"
            "Title: concrete (who, what, where), max 70 characters, never start with 'Tổng hợp', 'Cập nhật' or "
            "'Tin tức'. Use Vietnamese names for countries (e.g. Hungary, not Maďarsko) and explain Slovak offices "
            "in Vietnamese on first mention.\n"
            "Structure of content (Markdown): a 2-sentence lead; '## Điều gì xảy ra'; '## Ảnh hưởng đến người Việt' "
            "with only the concrete deadlines, obligations, amounts, conditions or places that the source states and "
            "which group of residents they apply to; '## Nguồn' as a Markdown list, one line per source used: "
            "'- Medium – [original article title](URL)'. Never write a bare URL. "
            "If you cannot state any concrete impact for Vietnamese residents, set publish_recommendation to review.\n"
            "Never name private persons in connection with illness, death, crime or accidents; never name children.\n"
            "Cite only the sources you actually used.\n"
            "Also return internal editorial metadata that is not part of the public article body: "
            "what_happened (answer \"Chuyện gì đã xảy ra?\"), "
            "impact_to_vietnamese_in_slovakia (answer \"Việc này ảnh hưởng gì đến người Việt tại Slovakia?\"), "
            "publish_recommendation (must be exactly publish or review), and "
            "recommendation_reason (answer \"Lý do là gì?\").\n"
            f"Output: {output_fields}, what_happened, impact_to_vietnamese_in_slovakia, "
            "publish_recommendation, and recommendation_reason.\n"
            f"{image_instruction}"
            "Keep title short and natural, ideally under 90 characters. Keep seo_title short for search, ideally under "
            "70 characters. Keep seo_description to one compact sentence, ideally under 155 characters.\n"
            f"{importance_instruction}\n"
            + (
                "Editor's instruction for this article (focus/angle only; it is NOT a source of facts, never take "
                f"facts from it): {editor_note.strip()[:500]}\n"
                if editor_note and editor_note.strip()
                else ""
            )
            + f"Categories: {categories}\n"
            f"Working title: {title}\n"
            f"Source articles:\n{source_block}"
        )

    @staticmethod
    def _language_name(output_language: Language) -> str:
        """Human language name for the prompt (the bare code 'vi' was sometimes ignored)."""
        return {
            Language.VI: "Vietnamese (tiếng Việt)",
            Language.SK: "Slovak",
            Language.EN: "English",
        }.get(output_language, str(getattr(output_language, "value", output_language)))

    @staticmethod
    def _audience_instruction(output_language: Language) -> str:
        """Return language-specific audience guidance for rewrite prompts."""
        if output_language == Language.SK:
            return "Write in Slovak for readers in Slovakia."
        if output_language == Language.EN:
            return "Write in clear English for readers following Slovakia-related news."
        return "Write for Vietnamese people in Slovakia."

    @staticmethod
    def _source_articles_block(
        title: str,
        text: str,
        source_url: str,
        source_articles: list[RewriteSourceArticle] | None,
    ) -> str:
        """Return a prompt block for one or more source articles."""
        articles = source_articles or [
            RewriteSourceArticle(title=title, text=text, source_url=source_url),
        ]
        blocks = []
        for index, article in enumerate(articles, start=1):
            blocks.append(
                "\n".join(
                    [
                        f"Source {index}",
                        f"URL: {article.source_url}",
                        f"Language: {article.language or 'unknown'}",
                        f"Published at: {article.published_at or 'unknown'}",
                        f"Title: {article.title}",
                        f"Text excerpt:\n{article.text[:6000]}",
                    ]
                )
            )
        return "\n\n---\n\n".join(blocks)

    @staticmethod
    def _ensure_source_citations(article: RewrittenArticle, source_urls: list[str]) -> RewrittenArticle:
        """Append any source URLs omitted by the LLM output."""
        # Audit 2026-12: append a fallback only when the model cited no source at
        # all (previously every unused URL was appended -> duplicate "Nguồn:" lines).
        if any(source_url and source_url in article.content for source_url in source_urls):
            return article
        missing_urls = [source_url for source_url in source_urls if source_url]
        if not missing_urls:
            return article
        article.content = f"{article.content.rstrip()}\n\nNguồn: {', '.join(missing_urls)}"
        return article


article_rewriter = ArticleRewriter()
