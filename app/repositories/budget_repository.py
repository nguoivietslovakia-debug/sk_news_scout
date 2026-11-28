"""Repository for LLM usage and budget views."""

from datetime import datetime, timezone
from decimal import Decimal

from app.models.budget import LLMUsageLog
from app.repositories.base import Pagination
from app.schemas.budget import BudgetSummaryResponse, LLMUsageSortField, SortOrder
from app.services.llm_usage_service import LLMUsageService


def calculate_model_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> Decimal:
    """Return backward-compatible estimated model cost."""
    cost, _ = LLMUsageService.calculate_cost(model, prompt_tokens, completion_tokens, {})
    return cost


class BudgetRepository:
    """Database operations for LLM usage and budget summaries."""

    @staticmethod
    async def get_usage_list(
        pagination: Pagination,
        model: str | None = None,
        operation: str | None = None,
        status: str | None = None,
        pricing_status: str | None = None,
        sort_by: LLMUsageSortField = "created_at",
        sort_order: SortOrder = "desc",
    ) -> tuple[list[LLMUsageLog], int]:
        """Return paginated LLM usage rows."""
        query = LLMUsageLog.all().select_related("processed_article")
        if model:
            query = query.filter(model=model)
        if operation:
            query = query.filter(operations__contains=[operation])
        if status:
            query = query.filter(status=status)
        if pricing_status:
            query = query.filter(pricing_status=pricing_status)
        total = await query.count()
        orm_sort_field = "processed_article__id" if sort_by == "processed_article_id" else sort_by
        order_field = f"-{orm_sort_field}" if sort_order == "desc" else orm_sort_field
        order_fields = [order_field] if sort_by == "created_at" else [order_field, "-created_at"]
        rows = await query.order_by(*order_fields).offset(pagination.offset).limit(pagination.limit)
        return rows, total

    @staticmethod
    async def get_usage_one(usage_id: str) -> LLMUsageLog | None:
        """Return one aggregate usage row."""
        return await LLMUsageLog.get_or_none(id=usage_id)

    @staticmethod
    async def get_usage_operations() -> list[str]:
        """Return distinct operations present in aggregate usage rows."""
        rows = await LLMUsageLog.all().values_list("operations", flat=True)
        return sorted({operation for operations in rows for operation in operations})

    @staticmethod
    async def get_usage_models() -> list[str]:
        """Return distinct model names in alphabetical order."""
        models = await LLMUsageLog.all().distinct().order_by("model").values_list("model", flat=True)
        return list(models)

    @staticmethod
    async def get_month_summary(month: str, budget_limit_usd: float) -> BudgetSummaryResponse:
        """Return budget summary for a given YYYY-MM month."""
        year, month_number = [int(part) for part in month.split("-", 1)]
        start = datetime(year, month_number, 1, tzinfo=timezone.utc)
        if month_number == 12:
            end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
        else:
            end = datetime(year, month_number + 1, 1, tzinfo=timezone.utc)

        usage_rows = await LLMUsageLog.filter(created_at__gte=start, created_at__lt=end)
        spent = sum((Decimal(row.cost_usd) for row in usage_rows), Decimal("0"))
        spent_float = float(spent)
        remaining = max(budget_limit_usd - spent_float, 0.0)
        return BudgetSummaryResponse(
            month=month,
            budget_limit_usd=budget_limit_usd,
            spent_usd=spent_float,
            remaining_usd=remaining,
            usage_count=sum(len(row.usage_details) for row in usage_rows),
        )
