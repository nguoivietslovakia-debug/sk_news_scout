"""Admin crawl control routes."""

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user, require_admin
from app.api.responses import pagination_meta, success_response
from app.models.user import User
from app.repositories.audit_repository import AuditLogRepository
from app.repositories.base import Pagination
from app.repositories.crawl_run_repository import CrawlRunRepository
from app.schemas.crawl import CrawlRunResponse
from app.services.crawler_pipeline_service import crawler_pipeline_service

router = APIRouter(prefix="/crawl", tags=["admin-crawl"], dependencies=[Depends(require_admin)])


@router.post("/run")
async def run_crawl_now(user: User = Depends(get_current_user)) -> JSONResponse:
    """Run a crawl cycle immediately in-process."""
    result = await crawler_pipeline_service.run_crawl_cycle(triggered_by="manual")
    await AuditLogRepository.record(
        action="crawl_triggered",
        actor_user_id=str(user.id),
        metadata={"resource_type": "crawl", "triggered_by": "manual", "result": result},
    )
    return success_response(result, "Crawl run completed")


@router.get("/runs")
async def list_crawl_runs(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
) -> JSONResponse:
    """List crawl runs."""
    rows, total = await CrawlRunRepository.get_list(Pagination(page=page, size=size))
    data = [CrawlRunResponse.model_validate(row) for row in rows]
    return success_response(data, "Crawl runs retrieved successfully", pagination_meta(page, size, total))
