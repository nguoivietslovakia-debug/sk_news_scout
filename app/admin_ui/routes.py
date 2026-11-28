"""Server-rendered admin UI routes."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.api.deps import require_admin
from app.repositories.article_repository import ArticleProcessedRepository
from app.repositories.base import Pagination
from app.repositories.source_repository import SourceRepository

templates = Jinja2Templates(directory="app/admin_ui/templates")
router = APIRouter(prefix="/admin/ui", tags=["admin-ui"], dependencies=[Depends(require_admin)])


@router.get("", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    """Render admin dashboard."""
    sources, source_count = await SourceRepository.get_list(Pagination(page=1, size=10))
    drafts, draft_count = await ArticleProcessedRepository.get_list(Pagination(page=1, size=10), public_only=False)
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "sources": sources,
            "source_count": source_count,
            "drafts": drafts,
            "draft_count": draft_count,
        },
    )
