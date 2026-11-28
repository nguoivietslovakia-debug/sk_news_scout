"""Budget and LLM usage admin API schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

LLMUsageSortField = Literal[
    "created_at",
    "model",
    "prompt_tokens",
    "completion_tokens",
    "cost_usd",
    "processed_article_id",
    "status",
    "pricing_status",
    "updated_at",
]
SortOrder = Literal["asc", "desc"]
UsageStatus = Literal["started", "completed", "partial", "failed"]
PricingStatus = Literal["exact", "estimated", "missing", "unavailable"]


class LLMUsageResponse(BaseModel):
    """LLM usage row response."""

    id: UUID
    processed_article_id: UUID | None
    model: str
    prompt_hash: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    correlation_id: UUID
    operations: list[str]
    status: str
    pricing_status: str
    step_count: int
    created_at: datetime
    updated_at: datetime


class LLMUsageDetailResponse(LLMUsageResponse):
    """LLM usage aggregate with provider-attempt details."""

    usage_details: list[dict]


class BudgetSummaryResponse(BaseModel):
    """Monthly budget summary response."""

    month: str
    budget_limit_usd: float
    spent_usd: float
    remaining_usd: float
    usage_count: int
