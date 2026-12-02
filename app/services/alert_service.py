"""Operational alerts and run digest via a generic JSON webhook.

Audit 2026-12: outages (e.g. 23.-27. 11. 2026 with no articles) and sources
that silently returned nothing went unnoticed. After each crawl run a short
digest is POSTed to ALERT_WEBHOOK_URL. The payload carries both `text` (Slack,
Google Chat, Mattermost, n8n/Make) and `content` (Discord).
"""

from __future__ import annotations

from typing import Any

import httpx
from loguru import logger

from app.config.settings import settings


def build_run_digest(stats: dict[str, Any], warnings: list[str], waiting_review: int) -> tuple[str, bool]:
    """Return (message, is_alert) for one crawl run."""
    candidates = int(stats.get("candidates", 0))
    failed = int(stats.get("failed", 0))
    drafted = int(stats.get("drafted", 0))
    problems = list(warnings)
    if candidates and failed / max(candidates, 1) > settings.alert_failed_ratio:
        problems.append(f"chybovosť {failed}/{candidates} ({failed / candidates:.0%})")
    if stats.get("sources_due", 0) and candidates == 0:
        problems.append("žiadny zdroj nevrátil kandidátov")
    lines = [
        f"SK Scout: {drafted} nových článkov, {waiting_review} čaká na kontrolu",
        f"kandidáti {candidates}, nové {stats.get('raw_created', 0)}, duplicity {stats.get('duplicates', 0)}, "
        f"mimo záber {stats.get('out_of_scope', 0)}, paywall {stats.get('paywall', 0)}, odložené {stats.get('archived', 0)}, chyby {failed}",
    ]
    if problems:
        lines.append("POZOR: " + "; ".join(problems))
    return "\n".join(lines), bool(problems)


async def send_alert(message: str, email: bool = True) -> bool:
    """POST a message to the webhook and (by default) e-mail it; never raises."""
    if email:
        from app.services.email_service import send_email

        first_line = message.splitlines()[0][:120] if message else "SK Scout"
        await send_email(first_line, message)
    if not settings.alert_webhook_url:
        logger.info("Alert (no webhook configured): {}", message)
        return False
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(settings.alert_webhook_url, json={"text": message, "content": message[:1900]})
            response.raise_for_status()
        return True
    except Exception as exc:  # alerting must never break the crawl
        logger.warning("Alert webhook failed: {}", type(exc).__name__)
        return False
