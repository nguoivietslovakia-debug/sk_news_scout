"""Provider-boundary LLM usage tracking and pricing."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from tortoise.transactions import in_transaction
from uuid_extensions import uuid7

from app.config.constants import MODEL_PRICING_USD_PER_1M_TOKENS
from app.models.budget import BudgetLedger, LLMUsageLog

MILLION = Decimal("1000000")
ZERO_COST = Decimal("0.00000000")
PRICING_RANK = {"exact": 0, "estimated": 1, "missing": 2, "unavailable": 3}


@dataclass(frozen=True)
class UsageAttempt:
    """Handle for one tracked provider request."""

    usage_log_id: UUID
    attempt_id: UUID
    correlation_id: UUID
    model: str


@dataclass(frozen=True)
class UsageCost:
    """Finalized token and cost values for one provider request."""

    prompt_tokens: int
    completion_tokens: int
    cost_usd: Decimal
    pricing_status: str


class LLMUsageService:
    """Track provider attempts and aggregate totals by correlation and model."""

    @staticmethod
    async def start_attempt(
        *,
        correlation_id: UUID,
        model: str,
        operation: str,
        provider: str,
        prompt_hash: str,
    ) -> UsageAttempt:
        """Create a required started step before invoking an LLM provider."""
        attempt_id = uuid7()
        now = datetime.now(timezone.utc).isoformat()
        detail = {
            "attempt_id": str(attempt_id),
            "operation": operation,
            "provider": provider,
            "status": "started",
            "prompt_hash": prompt_hash,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "token_details": {},
            "cost_usd": str(ZERO_COST),
            "pricing_status": "unavailable",
            "provider_response_id": None,
            "error_type": None,
            "started_at": now,
            "finished_at": None,
        }
        async with in_transaction() as connection:
            usage_log, created = await LLMUsageLog.get_or_create(
                correlation_id=correlation_id,
                model=model,
                defaults={
                    "prompt_hash": prompt_hash,
                    "operations": [operation],
                    "status": "started",
                    "pricing_status": "unavailable",
                    "usage_details": [detail],
                },
                using_db=connection,
            )
            if not created:
                usage_log = await LLMUsageLog.filter(id=usage_log.id).using_db(connection).select_for_update().get()
                details = [*usage_log.usage_details, detail]
                operations = list(dict.fromkeys([*usage_log.operations, operation]))
                usage_log.prompt_hash = prompt_hash
                usage_log.operations = operations
                usage_log.usage_details = details
                usage_log.status = LLMUsageService._aggregate_status(details)
                usage_log.pricing_status = LLMUsageService._aggregate_pricing_status(details)
                await usage_log.save(
                    update_fields=["prompt_hash", "operations", "usage_details", "status", "pricing_status", "updated_at"],
                    using_db=connection,
                )
        return UsageAttempt(usage_log.id, attempt_id, correlation_id, model)

    @staticmethod
    async def finalize_attempt(
        attempt: UsageAttempt,
        *,
        prompt_tokens: int,
        completion_tokens: int,
        token_details: dict[str, int] | None = None,
        provider_response_id: str | None = None,
    ) -> UsageCost:
        """Finalize a provider response and atomically add its cost to totals."""
        details = token_details or {}
        cost, pricing_status = LLMUsageService.calculate_cost(attempt.model, prompt_tokens, completion_tokens, details)
        await LLMUsageService._retry_finalize(
            attempt,
            status="completed",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            token_details=details,
            cost_usd=cost,
            pricing_status=pricing_status,
            provider_response_id=provider_response_id,
            error_type=None,
        )
        return UsageCost(prompt_tokens, completion_tokens, cost, pricing_status)

    @staticmethod
    async def fail_attempt(attempt: UsageAttempt, error: Exception) -> None:
        """Mark a provider request failed without storing sensitive error text."""
        await LLMUsageService._retry_finalize(
            attempt,
            status="failed",
            prompt_tokens=0,
            completion_tokens=0,
            token_details={},
            cost_usd=ZERO_COST,
            pricing_status="unavailable",
            provider_response_id=None,
            error_type=type(error).__name__,
        )

    @staticmethod
    async def link_correlation(correlation_id: UUID, processed_article_id: UUID | str) -> None:
        """Attach every model aggregate for a correlation to a processed article."""
        last_error: Exception | None = None
        for delay in (0.0, 0.1, 0.3):
            if delay:
                await asyncio.sleep(delay)
            try:
                await LLMUsageLog.filter(correlation_id=correlation_id).update(
                    processed_article_id=processed_article_id
                )
                return
            except Exception as exc:  # pragma: no cover - final retry behavior
                last_error = exc
        assert last_error is not None
        raise last_error

    @staticmethod
    def calculate_cost(
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        token_details: dict[str, int],
    ) -> tuple[Decimal, str]:
        """Return provider-aware cost and pricing accuracy."""
        pricing = MODEL_PRICING_USD_PER_1M_TOKENS.get(model)
        if pricing is None:
            return ZERO_COST, "missing"
        if not token_details and prompt_tokens == 0 and completion_tokens == 0:
            return ZERO_COST, "unavailable"
        if model.startswith("text-embedding"):
            cost = Decimal(prompt_tokens) * Decimal(str(pricing["input"])) / MILLION
            return cost.quantize(ZERO_COST), "exact"
        if model.startswith("gpt"):
            cached = max(token_details.get("cached_input_tokens", 0), 0)
            uncached = max(prompt_tokens - cached, 0)
            cost = (
                Decimal(uncached) * Decimal(str(pricing["input"]))
                + Decimal(cached) * Decimal(str(pricing.get("cached_input", pricing["input"])))
                + Decimal(completion_tokens) * Decimal(str(pricing["output"]))
            ) / MILLION
            return cost.quantize(ZERO_COST), "exact"
        if model.startswith("gemini"):
            output_image = token_details.get("output_image_tokens")
            output_text = token_details.get("output_text_tokens")
            thinking = token_details.get("thinking_tokens", 0)
            if output_image is None or output_text is None:
                cost = (
                    Decimal(prompt_tokens) * Decimal(str(pricing["input"]))
                    + Decimal(completion_tokens) * Decimal(str(pricing["output_image"]))
                ) / MILLION
                return cost.quantize(ZERO_COST), "estimated"
            cost = (
                Decimal(prompt_tokens) * Decimal(str(pricing["input"]))
                + Decimal(output_text + thinking) * Decimal(str(pricing["output_text"]))
                + Decimal(output_image) * Decimal(str(pricing["output_image"]))
            ) / MILLION
            return cost.quantize(ZERO_COST), "exact"
        return ZERO_COST, "missing"

    @staticmethod
    async def _retry_finalize(attempt: UsageAttempt, **values: Any) -> None:
        """Retry finalization so provider responses are not lost to transient DB errors."""
        last_error: Exception | None = None
        for delay in (0.0, 0.1, 0.3):
            if delay:
                await asyncio.sleep(delay)
            try:
                await LLMUsageService._finalize_attempt(attempt, **values)
                return
            except Exception as exc:  # pragma: no cover - final retry behavior
                last_error = exc
        assert last_error is not None
        raise last_error

    @staticmethod
    async def _finalize_attempt(
        attempt: UsageAttempt,
        *,
        status: str,
        prompt_tokens: int,
        completion_tokens: int,
        token_details: dict[str, int],
        cost_usd: Decimal,
        pricing_status: str,
        provider_response_id: str | None,
        error_type: str | None,
    ) -> None:
        """Finalize one detail once and update aggregate and ledger totals."""
        async with in_transaction() as connection:
            usage_log = await LLMUsageLog.filter(id=attempt.usage_log_id).using_db(connection).select_for_update().get()
            details = [dict(detail) for detail in usage_log.usage_details]
            detail = next(item for item in details if item["attempt_id"] == str(attempt.attempt_id))
            if detail["status"] != "started":
                return
            detail.update(
                {
                    "status": status,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "token_details": token_details,
                    "cost_usd": str(cost_usd),
                    "pricing_status": pricing_status,
                    "provider_response_id": provider_response_id,
                    "error_type": error_type,
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            usage_log.usage_details = details
            usage_log.prompt_tokens = sum(int(item.get("prompt_tokens", 0)) for item in details)
            usage_log.completion_tokens = sum(int(item.get("completion_tokens", 0)) for item in details)
            usage_log.cost_usd = sum((Decimal(str(item.get("cost_usd", "0"))) for item in details), ZERO_COST)
            usage_log.status = LLMUsageService._aggregate_status(details)
            usage_log.pricing_status = LLMUsageService._aggregate_pricing_status(details)
            await usage_log.save(
                update_fields=[
                    "usage_details",
                    "prompt_tokens",
                    "completion_tokens",
                    "cost_usd",
                    "status",
                    "pricing_status",
                    "updated_at",
                ],
                using_db=connection,
            )
            if cost_usd:
                await LLMUsageService._increment_daily_ledger(attempt.model, cost_usd, connection)

    @staticmethod
    async def _increment_daily_ledger(model: str, cost_usd: Decimal, connection: Any) -> None:
        """Atomically increment the provider ledger for one finalized step."""
        field_name = "openai_usd" if model.startswith("gpt") else "gemini_usd" if model.startswith("gemini") else None
        if field_name is None:
            return
        today = datetime.now(timezone.utc).date()
        ledger, _ = await BudgetLedger.get_or_create(day=today, using_db=connection)
        ledger = await BudgetLedger.filter(id=ledger.id).using_db(connection).select_for_update().get()
        setattr(ledger, field_name, Decimal(str(getattr(ledger, field_name))) + cost_usd)
        await ledger.save(update_fields=[field_name, "updated_at"], using_db=connection)

    @staticmethod
    def _aggregate_status(details: list[dict[str, Any]]) -> str:
        """Return aggregate status for detail steps."""
        statuses = {str(detail.get("status", "started")) for detail in details}
        if "started" in statuses:
            return "started"
        if statuses == {"completed"}:
            return "completed"
        if statuses == {"failed"}:
            return "failed"
        return "partial"

    @staticmethod
    def _aggregate_pricing_status(details: list[dict[str, Any]]) -> str:
        """Return the least accurate detail pricing status."""
        statuses = [str(detail.get("pricing_status", "unavailable")) for detail in details]
        return max(statuses, key=lambda value: PRICING_RANK.get(value, PRICING_RANK["unavailable"]))


llm_usage_service = LLMUsageService()
