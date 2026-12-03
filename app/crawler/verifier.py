"""Fact verification of a rewritten article by an independent model.

Audit 2026-12: the article that was published was approved by the same model
that wrote it. Following the "two independent agents + automated checks"
pattern used by AI-native newsrooms, a second (stronger) model now compares
every factual claim of the Vietnamese draft with the Slovak source texts.

Any claim that is contradicted or not found in the sources sends the draft to
human review. A verification error never blocks the pipeline: the draft is
simply marked for review ("verification_unavailable").
"""

from __future__ import annotations

from hashlib import sha256
from typing import Literal
from uuid import UUID

from loguru import logger
from pydantic import BaseModel, Field
from uuid_extensions import uuid7

from app.config.settings import settings

try:
    from openai import AsyncOpenAI
except ModuleNotFoundError:  # pragma: no cover
    AsyncOpenAI = None


class ClaimCheck(BaseModel):
    """One factual claim from the draft and its verdict."""

    claim: str
    verdict: Literal["supported", "contradicted", "not_in_sources"]
    note: str = ""


class VerificationResult(BaseModel):
    """Structured verifier output."""

    claims: list[ClaimCheck] = Field(default_factory=list)
    names_private_person: bool = False
    summary: str = ""

    @property
    def problems(self) -> list[ClaimCheck]:
        """Claims that are not supported by the sources."""
        return [claim for claim in self.claims if claim.verdict != "supported"]

    @property
    def passed(self) -> bool:
        """True when every claim is supported and no private person is exposed."""
        return not self.problems and not self.names_private_person


class VerificationOutcome(BaseModel):
    """What the pipeline stores: pass/fail, flags and a short report."""

    status: Literal["passed", "failed", "unavailable", "disabled"]
    flags: list[str] = Field(default_factory=list)
    report: str = ""


class ArticleVerifier:
    """Compare a Vietnamese draft with its Slovak sources."""

    def __init__(self) -> None:
        self.client = AsyncOpenAI(api_key=settings.openai_api_key) if settings.openai_api_key and AsyncOpenAI else None

    async def verify(
        self,
        *,
        title: str,
        content: str,
        sources: list[tuple[str, str]],
        correlation_id: UUID | None = None,
    ) -> VerificationOutcome:
        """Return the verification outcome for a draft (never raises)."""
        if not settings.verify_enabled:
            return VerificationOutcome(status="disabled")
        if self.client is None:
            return VerificationOutcome(status="unavailable", flags=["verification_unavailable"])
        from app.services.llm_usage_service import llm_usage_service

        prompt = self.build_prompt(title, content, sources)
        attempt = await llm_usage_service.start_attempt(
            correlation_id=correlation_id or uuid7(),
            model=settings.verify_model,
            operation="verification",
            provider="openai",
            prompt_hash=sha256(prompt.encode("utf-8")).hexdigest(),
        )
        try:
            completion = await self.client.beta.chat.completions.parse(
                model=settings.verify_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a meticulous fact-checker. You only compare texts; you never add facts.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format=VerificationResult,
                temperature=0,
            )
        except Exception as exc:
            await llm_usage_service.fail_attempt(attempt, exc)
            logger.warning("Verification call failed ({}); draft goes to review", type(exc).__name__)
            return VerificationOutcome(status="unavailable", flags=["verification_unavailable"])
        usage = getattr(completion, "usage", None)
        details = getattr(usage, "prompt_tokens_details", None) if usage else None
        await llm_usage_service.finalize_attempt(
            attempt,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) if usage else 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) if usage else 0,
            token_details={
                "input_tokens": getattr(usage, "prompt_tokens", 0) if usage else 0,
                "cached_input_tokens": getattr(details, "cached_tokens", 0) if details else 0,
                "output_tokens": getattr(usage, "completion_tokens", 0) if usage else 0,
            },
            provider_response_id=str(getattr(completion, "id", "") or "") or None,
        )
        parsed = completion.choices[0].message.parsed
        if parsed is None:
            return VerificationOutcome(status="unavailable", flags=["verification_unavailable"])
        return self.to_outcome(parsed)

    @staticmethod
    def to_outcome(result: VerificationResult) -> VerificationOutcome:
        """Convert the model output into pipeline flags and a readable report."""
        if result.passed:
            return VerificationOutcome(status="passed", report=f"OK: {len(result.claims)} claims supported.")
        flags = ["fact_check_failed"]
        if result.names_private_person:
            flags.append("private_person")
        lines = [f"- [{claim.verdict}] {claim.claim}" + (f" ({claim.note})" if claim.note else "") for claim in result.problems]
        if result.names_private_person:
            lines.append("- names an identifiable private person (illness, death, crime, accident or a child)")
        return VerificationOutcome(status="failed", flags=flags, report="Fact-check problems:\n" + "\n".join(lines))

    @staticmethod
    def build_prompt(title: str, content: str, sources: list[tuple[str, str]]) -> str:
        """Build the verification prompt (draft in Vietnamese, sources mostly Slovak)."""
        source_block = "\n\n---\n\n".join(f"Source URL: {url}\n{text[:6000]}" for url, text in sources)
        return (
            "Compare the Vietnamese news DRAFT with the SOURCE texts (mostly Slovak).\n"
            "1. List every factual claim in the draft that a reader could act on or quote: numbers, amounts, dates, "
            "deadlines, names of people/institutions/places, what changed and who is affected. Write each claim in "
            "Vietnamese as it appears in the draft.\n"
            "2. For each claim decide: supported (the sources state it, translation differences are fine), "
            "contradicted (the sources state something different) or not_in_sources (the sources do not say it). "
            "Advice such as 'readers should check with the office' counts as supported if it is generic.\n"
            "3. names_private_person = true if the draft names a private individual in connection with illness, "
            "death, crime, an accident, or names a child.\n"
            "Be strict about numbers and dates. Do not judge style.\n\n"
            f"DRAFT TITLE: {title}\n\nDRAFT:\n{content}\n\nSOURCES:\n{source_block}"
        )


article_verifier = ArticleVerifier()
