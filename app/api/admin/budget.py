"""Admin budget and LLM usage routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.api.deps import require_admin
from app.api.responses import error_response, pagination_meta, success_response
from app.config.settings import settings
from app.repositories.base import Pagination
from app.repositories.budget_repository import BudgetRepository
from app.schemas.budget import (
    LLMUsageDetailResponse,
    LLMUsageResponse,
    LLMUsageSortField,
    PricingStatus,
    SortOrder,
    UsageStatus,
)

router = APIRouter(prefix="/budget", tags=["admin-budget"], dependencies=[Depends(require_admin)])


@router.get("/llm-usage")
async def list_llm_usage(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=100),
    model: str | None = None,
    operation: str | None = None,
    status: UsageStatus | None = None,
    pricing_status: PricingStatus | None = None,
    sort_by: LLMUsageSortField = "created_at",
    sort_order: SortOrder = "desc",
) -> JSONResponse:
    """List LLM usage rows."""
    rows, total = await BudgetRepository.get_usage_list(
        Pagination(page=page, size=size),
        model=model,
        operation=operation,
        status=status,
        pricing_status=pricing_status,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    data = [
        LLMUsageResponse(
            id=row.id,
            processed_article_id=row.processed_article_id,
            model=row.model,
            prompt_hash=row.prompt_hash,
            prompt_tokens=row.prompt_tokens,
            completion_tokens=row.completion_tokens,
            cost_usd=float(row.cost_usd),
            correlation_id=row.correlation_id,
            operations=row.operations,
            status=row.status,
            pricing_status=row.pricing_status,
            step_count=len(row.usage_details),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]
    return success_response(data, "LLM usage retrieved successfully", pagination_meta(page, size, total))


@router.get("/llm-usage/{usage_id}")
async def get_llm_usage(usage_id: str) -> JSONResponse:
    """Return one aggregate usage row with step details."""
    row = await BudgetRepository.get_usage_one(usage_id)
    if row is None:
        return error_response("LLM usage row not found", 404)
    data = LLMUsageDetailResponse(
        id=row.id,
        processed_article_id=row.processed_article_id,
        model=row.model,
        prompt_hash=row.prompt_hash,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        cost_usd=float(row.cost_usd),
        correlation_id=row.correlation_id,
        operations=row.operations,
        status=row.status,
        pricing_status=row.pricing_status,
        step_count=len(row.usage_details),
        usage_details=row.usage_details,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
    return success_response(data, "LLM usage retrieved successfully")


@router.get("/llm-models")
async def list_llm_models() -> JSONResponse:
    """List distinct models recorded in LLM usage logs."""
    models = await BudgetRepository.get_usage_models()
    return success_response(models, "LLM usage models retrieved successfully")


@router.get("/llm-operations")
async def list_llm_operations() -> JSONResponse:
    """List distinct operations recorded in LLM usage logs."""
    operations = await BudgetRepository.get_usage_operations()
    return success_response(operations, "LLM usage operations retrieved successfully")


@router.get("/summary")
async def get_budget_summary(month: str | None = Query(default=None)) -> JSONResponse:
    """Return budget summary for a month."""
    target_month = month or datetime.now(timezone.utc).strftime("%Y-%m")
    summary = await BudgetRepository.get_month_summary(target_month, settings.monthly_budget_usd)
    return success_response(summary, "Budget summary retrieved successfully")
