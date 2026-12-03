"""Editor tips: paste a link, get a draft in the Review queue."""

from typing import Optional

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from loguru import logger
from pydantic import BaseModel, Field, field_validator

from app.api.deps import require_editor
from app.api.responses import error_response, success_response
from app.models.user import User
from app.repositories.audit_repository import AuditLogRepository
from app.services.crawler_pipeline_service import TipError, crawler_pipeline_service

router = APIRouter(prefix="/tips", tags=["admin-tips"])


class TipRequest(BaseModel):
    """A link (and optionally its text) suggested by an editor."""

    url: str = Field(..., min_length=10, max_length=2000)
    category: Optional[str] = Field(default=None, max_length=64)
    editor_note: Optional[str] = Field(default=None, max_length=500)
    text: Optional[str] = Field(default=None, max_length=30000)

    @field_validator("url")
    @classmethod
    def http_only(cls, value: str) -> str:
        value = value.strip()
        if not value.lower().startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return value


@router.post("")
async def submit_tip(payload: TipRequest, user: User = Depends(require_editor)) -> JSONResponse:
    """Process one tip synchronously (usually 20-60 s: read, rewrite, fact-check, image)."""
    try:
        result = await crawler_pipeline_service.process_tip(
            payload.url,
            category=payload.category or None,
            editor_note=payload.editor_note,
            pasted_text=payload.text,
        )
    except TipError as exc:
        return error_response(str(exc), status.HTTP_422_UNPROCESSABLE_ENTITY)
    except Exception as exc:
        logger.exception("Tip processing failed for {}", payload.url)
        return error_response(f"Spracovanie zlyhalo ({type(exc).__name__}). Skúste znova alebo vložte text.", status.HTTP_502_BAD_GATEWAY)
    await AuditLogRepository.record(
        action="tip_submitted",
        actor_user_id=str(user.id),
        processed_article_id=result["article_id"],
        metadata={"resource_type": "article", "url": payload.url, "status": result["status"], "note": payload.editor_note or ""},
    )
    message = "Článok už existuje" if result["status"] == "exists" else "Koncept vytvorený a čaká v Review"
    return success_response(result, message)
