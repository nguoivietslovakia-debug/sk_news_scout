"""E-mail digest of new drafts after a crawl run, with one-click review links."""

from __future__ import annotations

from datetime import datetime
from html import escape
from typing import Any, Iterable

from app.config.settings import settings
from app.services.email_service import action_url, admin_url

CATEGORY_LABELS = {
    "residency": "Định cư / pobyt",
    "visa": "Visa",
    "tax": "Thuế / dane",
    "insurance": "Bảo hiểm / poistenie",
    "legal": "Pháp lý / právo",
    "jobs": "Việc làm / práca",
    "health": "Sức khỏe / zdravie",
    "education": "Giáo dục / vzdelávanie",
    "business": "Kinh doanh / podnikanie",
    "community-news": "Cộng đồng / komunita",
    "culture": "Văn hóa / kultúra",
    "travel": "Du lịch / cestovanie",
    "sports": "Thể thao / šport",
}


def _verification(article: Any) -> str:
    reason = str(getattr(article, "recommendation_reason", "") or "")
    marker = "[verification: "
    if marker not in reason:
        return ""
    return reason[reason.index(marker):].strip()


def _sort_key(article: Any) -> tuple:
    flags = set(getattr(article, "flags", []) or [])
    return (
        "sensitive" not in flags,
        "fact_check_failed" in flags,
        -float((getattr(article, "scores", {}) or {}).get("overall", 0)),
    )


def _verification_short(article: Any) -> str:
    """'overenie OK' / 'fakty nesedia (2)' – one line instead of the full report."""
    report = _verification(article)
    if not report:
        return ""
    status = report[len("[verification: "):].split("]", 1)[0]
    problems = sum(1 for line in report.splitlines() if line.lstrip().startswith("- ["))
    if status == "passed":
        return "overenie OK"
    if status == "failed":
        return f"fakty nesedia ({problems})" if problems else "fakty nesedia"
    return f"overenie: {status}"


def build_compact_email(
    needs_review: Iterable[Any],
    auto_approved: Iterable[Any],
    alerts: list[str],
    run_label: str,
) -> tuple[str, str, None]:
    """Short plain-text digest with a single link to the admin review queue.

    Production 2026-12-03: the full HTML digest (~28 kB, three links per article
    to a bare IP address) was accepted by the SMTP server but never delivered,
    while a short plain-text message with one link was. Until the admin has a
    domain with HTTPS this compact form is the default (EMAIL_DIGEST_MODE).
    """
    pending = sorted(needs_review, key=_sort_key)
    approved = list(auto_approved)
    subject = _subject(pending, approved, alerts)
    lines = [f"SK Scout – beh {run_label}", ""]
    if alerts:
        lines += ["POZOR:"] + [f"- {item}" for item in alerts] + [""]
    lines.append(f"Čaká na schválenie: {len(pending)}")
    for index, article in enumerate(pending, 1):
        flags = set(article.flags or [])
        category = (article.categories or ["–"])[0]
        label = CATEGORY_LABELS.get(category, category)
        overall = float((article.scores or {}).get("overall", 0))
        marks = [m for f, m in (("sensitive", "CITLIVÉ"), ("official_source", "ÚRAD"), ("editor_tip", "TIP")) if f in flags]
        verification = _verification_short(article)
        if verification:
            marks.append(verification)
        lines.append(f"{index}. [{label}] {article.title}")
        lines.append(f"   skóre {overall:.0f}" + (" · " + " · ".join(marks) if marks else ""))
    if approved:
        lines += ["", f"Schválené automaticky: {len(approved)}"] + [f"- {a.title}" for a in approved]
    base = (settings.admin_base_url or "").rstrip("/")
    if base:
        lines += ["", f"Schváliť alebo upraviť: {base}/review"]
    return subject, "\n".join(lines), None


def _subject(pending: list[Any], approved: list[Any], alerts: list[str]) -> str:
    sensitive_count = sum(1 for article in pending if "sensitive" in (article.flags or []))
    subject = f"SK Scout: {len(pending)} na schválenie"
    if sensitive_count:
        subject += f" ({sensitive_count} citlivé)"
    if approved:
        subject += f", {len(approved)} schválené automaticky"
    if alerts:
        subject = "POZOR – " + subject
    return subject


def build_digest_email(
    needs_review: Iterable[Any],
    auto_approved: Iterable[Any],
    alerts: list[str],
    run_label: str,
):
    """Pick the digest form by EMAIL_DIGEST_MODE ('compact' default, 'full' = one-click HTML)."""
    if settings.email_digest_mode == "full":
        return build_review_email(needs_review, auto_approved, alerts, run_label)
    return build_compact_email(needs_review, auto_approved, alerts, run_label)


def build_review_email(
    needs_review: Iterable[Any],
    auto_approved: Iterable[Any],
    alerts: list[str],
    run_label: str,
) -> tuple[str, str, str]:
    """Return (subject, text, html). Sensitive topics are listed first."""
    pending = sorted(needs_review, key=_sort_key)
    approved = list(auto_approved)
    subject = _subject(pending, approved, alerts)

    text_lines = [f"SK Scout – {run_label}", ""]
    html_parts = [
        "<div style=\"font-family:Arial,Helvetica,sans-serif;max-width:680px;color:#0f172a\">",
        f"<h2 style=\"margin:0 0 4px\">SK Scout – {escape(run_label)}</h2>",
    ]
    if alerts:
        text_lines += ["POZOR:"] + [f"- {item}" for item in alerts] + [""]
        html_parts.append(
            "<div style=\"background:#fef2f2;border:1px solid #fecaca;border-radius:8px;padding:10px 14px;margin:12px 0\">"
            "<strong>Pozor</strong><ul style=\"margin:6px 0 0 18px;padding:0\">"
            + "".join(f"<li>{escape(item)}</li>" for item in alerts)
            + "</ul></div>"
        )

    text_lines.append(f"Čaká na schválenie: {len(pending)}")
    html_parts.append(f"<h3 style=\"margin:18px 0 8px\">Čaká na schválenie ({len(pending)})</h3>")
    if not pending:
        html_parts.append("<p style=\"color:#64748b\">Nič nečaká.</p>")
    for article in pending:
        flags = set(article.flags or [])
        category = (article.categories or ["–"])[0]
        label = CATEGORY_LABELS.get(category, category)
        overall = float((article.scores or {}).get("overall", 0))
        verification = _verification(article)
        approve, reject, edit = action_url(str(article.id), "approve"), action_url(str(article.id), "reject"), admin_url(str(article.id))
        badges = []
        if "sensitive" in flags:
            badges.append(("CITLIVÉ", "#b45309", "#fef3c7"))
        if "official_source" in flags:
            badges.append(("ÚRAD", "#1d4ed8", "#dbeafe"))
        if "fact_check_failed" in flags:
            badges.append(("FAKTY NESEDIA", "#b91c1c", "#fee2e2"))
        if "editor_tip" in flags:
            badges.append(("TIP", "#475569", "#e2e8f0"))
        text_lines += [
            "",
            f"[{label}] {article.title} (skóre {overall:.0f})" + (" – " + ", ".join(b[0] for b in badges) if badges else ""),
            f"  Schváliť: {approve}",
            f"  Zamietnuť: {reject}",
            f"  Upraviť: {edit}",
        ]
        if verification:
            text_lines.append("  " + verification.replace("\n", "\n  "))
        badge_html = "".join(
            f"<span style=\"display:inline-block;font-size:11px;font-weight:bold;color:{fg};background:{bg};"
            f"border-radius:4px;padding:2px 6px;margin-right:4px\">{name}</span>"
            for name, fg, bg in badges
        )
        html_parts.append(
            "<div style=\"border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px;margin:10px 0\">"
            f"<div style=\"font-size:12px;color:#64748b\">{escape(label)} · skóre {overall:.0f} {badge_html}</div>"
            f"<div style=\"font-size:16px;font-weight:bold;margin:6px 0\">{escape(article.title)}</div>"
            f"<div style=\"font-size:14px;color:#334155\">{escape((article.summary or '')[:300])}</div>"
            + (
                f"<pre style=\"white-space:pre-wrap;font-size:12px;background:#f8fafc;border-radius:6px;padding:8px;"
                f"color:#475569\">{escape(verification[:1200])}</pre>"
                if verification
                else ""
            )
            + "<div style=\"margin-top:10px\">"
            f"<a href=\"{escape(approve)}\" style=\"background:#15803d;color:#fff;text-decoration:none;padding:8px 14px;"
            "border-radius:6px;font-weight:bold;margin-right:6px\">Schváliť</a>"
            f"<a href=\"{escape(reject)}\" style=\"background:#fff;color:#b91c1c;border:1px solid #fca5a5;text-decoration:none;"
            "padding:7px 13px;border-radius:6px;margin-right:6px\">Zamietnuť</a>"
            f"<a href=\"{escape(edit)}\" style=\"color:#1d4ed8\">Upraviť v admine</a>"
            "</div></div>"
        )

    if approved:
        text_lines += ["", f"Schválené automaticky: {len(approved)}"] + [f"- {a.title}" for a in approved]
        html_parts.append(f"<h3 style=\"margin:18px 0 8px\">Schválené automaticky ({len(approved)})</h3><ul>")
        html_parts += [
            f"<li>{escape(a.title)} – <a href=\"{escape(admin_url(str(a.id)))}\">otvoriť</a></li>" for a in approved
        ]
        html_parts.append("</ul>")

    html_parts.append(
        f"<p style=\"font-size:12px;color:#94a3b8;margin-top:20px\">Odkazy platia {settings.email_action_ttl_hours} h. "
        "Po kliknutí sa zobrazí potvrdenie; zmena nastane až po stlačení tlačidla.</p></div>"
    )
    return subject, "\n".join(text_lines), "".join(html_parts)


def run_label(started_at: datetime) -> str:
    """Human label of a run in Bratislava time, e.g. '3. 12. 2026 09:00'."""
    from zoneinfo import ZoneInfo

    local = started_at.astimezone(ZoneInfo("Europe/Bratislava")) if started_at.tzinfo else started_at
    return f"{local.day}. {local.month}. {local.year} {local:%H:%M}"
