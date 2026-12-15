"""One-click review from e-mail: confirmation page (GET) + action (POST).

GET never changes anything (mail scanners open links); the POST is triggered
by the button on the page. The signed token limits each link to one article,
one action and EMAIL_ACTION_TTL_HOURS.
"""

from html import escape

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from app.config.constants import ProcessedStatus
from app.crawler.language_check import NOT_VIETNAMESE_MESSAGE, processed_article_language_problems
from app.models.article import ArticleProcessed
from app.repositories.audit_repository import AuditLogRepository
from app.services.email_service import admin_url, read_action_token

router = APIRouter(prefix="/email-actions", tags=["email-actions"], include_in_schema=False)

_LABEL = {"approve": ("Schváliť", "#15803d"), "reject": ("Zamietnuť", "#b91c1c")}


def _page(title: str, body: str, status_code: int = 200) -> HTMLResponse:
    html = (
        "<!doctype html><html lang='sk'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'><meta name='robots' content='noindex'>"
        f"<title>{escape(title)}</title></head>"
        "<body style=\"font-family:Arial,Helvetica,sans-serif;max-width:640px;margin:32px auto;padding:0 16px;color:#0f172a\">"
        f"{body}</body></html>"
    )
    return HTMLResponse(html, status_code=status_code, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


async def _load(token: str):
    try:
        article_id, action = read_action_token(token)
    except ValueError as exc:
        return None, None, _page("Neplatný odkaz", f"<h2>Odkaz nefunguje</h2><p>{escape(str(exc))}</p>", 400)
    article = await ArticleProcessed.get_or_none(id=article_id)
    if article is None:
        return None, None, _page("Nenájdené", "<h2>Článok neexistuje</h2>", 404)
    return article, action, None


@router.get("/{token}", response_class=HTMLResponse)
async def confirm_page(token: str) -> HTMLResponse:
    """Show the article and a single confirmation button."""
    article, action, error = await _load(token)
    if error:
        return error
    label, color = _LABEL[action]
    state = article.status.value if hasattr(article.status, "value") else str(article.status)
    if state != ProcessedStatus.DRAFT.value:
        return _page(
            "Už vybavené",
            f"<h2>{escape(article.title)}</h2><p>Článok už má stav <strong>{escape(state)}</strong>, nič netreba robiť.</p>"
            f"<p><a href='{escape(admin_url(str(article.id)))}'>Otvoriť v admine</a></p>",
        )
    return _page(
        label,
        f"<p style='color:#64748b;font-size:13px'>{escape(', '.join(article.categories or []))}</p>"
        f"<h2>{escape(article.title)}</h2><p>{escape((article.summary or '')[:600])}</p>"
        f"<form method='post'><button type='submit' style=\"background:{color};color:#fff;border:0;border-radius:8px;"
        f"padding:12px 22px;font-size:16px;font-weight:bold;cursor:pointer\">{label}</button></form>"
        f"<p style='margin-top:18px'><a href='{escape(admin_url(str(article.id)))}'>Najprv upraviť v admine</a></p>",
    )


@router.post("/{token}", response_class=HTMLResponse)
async def perform_action(token: str) -> HTMLResponse:
    """Apply the action if the article is still a draft (idempotent)."""
    article, action, error = await _load(token)
    if error:
        return error
    state = article.status.value if hasattr(article.status, "value") else str(article.status)
    if state != ProcessedStatus.DRAFT.value:
        return _page("Už vybavené", f"<h2>{escape(article.title)}</h2><p>Stav: <strong>{escape(state)}</strong>.</p>")
    if action == "approve" and (problems := processed_article_language_problems(article)):
        return _page(
            "Nedá sa schváliť",
            f"<h2>{escape(article.title)}</h2><p>{escape(NOT_VIETNAMESE_MESSAGE.format(fields=', '.join(problems)))}</p>",
            422,
        )
    if action == "approve":
        article.status = ProcessedStatus.APPROVED
        article.needs_human_review = False
        await article.save(update_fields=["status", "needs_human_review"])
        result = "Schválené. Článok sa objaví na webe pri najbližšom importe do WordPressu."
    else:
        article.status = ProcessedStatus.REJECTED
        await article.save(update_fields=["status"])
        result = "Zamietnuté. Článok sa nezverejní."
    await AuditLogRepository.record(
        action=f"article_{'approved' if action == 'approve' else 'rejected'}",
        processed_article_id=str(article.id),
        metadata={"resource_type": "article", "via": "email_link"},
    )
    return _page(_LABEL[action][0], f"<h2>{escape(article.title)}</h2><p>{escape(result)}</p>")
