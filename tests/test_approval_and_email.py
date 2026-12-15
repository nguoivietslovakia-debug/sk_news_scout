"""Auto-approval lanes, signed e-mail links and the one-click review pages."""

import asyncio
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import email_actions
from app.config.constants import ProcessedStatus
from app.config.settings import settings
from app.services import email_service
from app.services.crawler_pipeline_service import CrawlerPipelineService
from app.services.review_notifications import build_review_email

decide = CrawlerPipelineService.auto_approve_decision


@pytest.fixture
def lanes(monkeypatch):
    monkeypatch.setattr(settings, "auto_approve", False)
    monkeypatch.setattr(settings, "auto_approve_official", True)
    monkeypatch.setattr(settings, "auto_approve_official_min_overall", 60.0)
    monkeypatch.setattr(settings, "auto_approve_min_overall", 75.0)


def test_official_source_sensitive_topic_goes_live_when_fact_check_passed(lanes):
    assert decide(overall=65, sensitive=True, official=True, verification_status="passed", publish_recommendation="publish")


def test_official_lane_needs_a_real_fact_check(lanes):
    for status in ("failed", "unavailable", "disabled"):
        assert not decide(overall=90, sensitive=True, official=True, verification_status=status, publish_recommendation="publish")


def test_media_sensitive_topic_always_waits(lanes, monkeypatch):
    monkeypatch.setattr(settings, "auto_approve", True)
    assert not decide(overall=95, sensitive=True, official=False, verification_status="passed", publish_recommendation="publish")
    assert decide(overall=80, sensitive=False, official=False, verification_status="passed", publish_recommendation="publish")


def test_tips_and_writer_review_never_auto_approve(lanes):
    assert not decide(overall=99, sensitive=False, official=True, verification_status="passed", publish_recommendation="publish", force_review=True)
    assert not decide(overall=99, sensitive=False, official=True, verification_status="passed", publish_recommendation="review")


def test_token_roundtrip_tamper_and_expiry():
    token = email_service.make_action_token("art-1", "approve", now=1_000_000)
    assert email_service.read_action_token(token, now=1_000_100) == ("art-1", "approve")
    payload, signature = token.split(".")
    forged = email_service.make_action_token("art-1", "reject", now=1_000_000).split(".")[0] + "." + signature
    with pytest.raises(ValueError):
        email_service.read_action_token(forged, now=1_000_100)
    with pytest.raises(ValueError, match="vypršala"):
        email_service.read_action_token(token, now=1_000_000 + settings.email_action_ttl_hours * 3600 + 1)


def _article(**kwargs):
    base = dict(id="art-1", title="Hạn gia hạn cư trú", summary="Tóm tắt", categories=["residency"], language="vi",
                content="Bộ Nội vụ Slovakia thông báo hạn gia hạn giấy phép cư trú cho người nước ngoài.",
                status=ProcessedStatus.DRAFT, needs_human_review=True, flags=["sensitive"], scores={"overall": 70},
                recommendation_reason="[verification: failed] Fact-check problems:\n- [contradicted] 30/4")
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_review_email_lists_sensitive_first_with_links():
    other = _article(id="art-2", title="Lễ hội Giáng sinh", categories=["culture"], flags=[], scores={"overall": 80})
    sensitive = _article()
    subject, text, html = build_review_email([other, sensitive], [], ["zdroj 'MV SR' nevrátil nič"], "3. 12. 2026 09:00")
    assert subject.startswith("POZOR") and "2 na schválenie (1 citlivé)" in subject
    assert html.index("Hạn gia hạn cư trú") < html.index("Lễ hội Giáng sinh")
    assert "/api/v1/email-actions/" in html and "Schváliť" in html and "contradicted" in html
    assert "/review/art-1" in text


def test_email_link_get_shows_page_and_post_approves(monkeypatch):
    article = _article(flags=[])
    saved = {}

    async def get_or_none(id):
        return article if id == "art-1" else None

    async def save(update_fields):
        saved["fields"] = update_fields

    async def record(**kwargs):
        saved["audit"] = kwargs

    article.save = save
    monkeypatch.setattr(email_actions.ArticleProcessed, "get_or_none", staticmethod(get_or_none))
    monkeypatch.setattr(email_actions.AuditLogRepository, "record", staticmethod(record))
    app = FastAPI()
    app.include_router(email_actions.router, prefix="/api/v1")
    client = TestClient(app)
    token = email_service.make_action_token("art-1", "approve")

    page = client.get(f"/api/v1/email-actions/{token}")
    assert page.status_code == 200 and "<form method='post'>" in page.text
    assert article.status == ProcessedStatus.DRAFT and "fields" not in saved  # GET changes nothing

    done = client.post(f"/api/v1/email-actions/{token}")
    assert done.status_code == 200 and "Schválené" in done.text
    assert article.status == ProcessedStatus.APPROVED and article.needs_human_review is False
    assert saved["audit"]["metadata"]["via"] == "email_link"

    again = client.post(f"/api/v1/email-actions/{token}")
    assert "Stav" in again.text  # idempotent

    assert client.get("/api/v1/email-actions/garbage").status_code == 400


def test_send_email_skips_without_smtp(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", None)
    assert asyncio.run(email_service.send_email("s", "t")) is False


def test_compact_email_is_short_plain_text_with_one_link(monkeypatch):
    from app.services import review_notifications as rn

    monkeypatch.setattr(rn.settings, "admin_base_url", "http://admin.example:5173")
    other = _article(id="art-2", title="Lễ hội Giáng sinh", categories=["culture"], flags=[], scores={"overall": 80},
                     recommendation_reason="[verification: passed] OK: 5 claims supported.")
    sensitive = _article()
    subject, text, html = rn.build_compact_email([other, sensitive], [], [], "3. 12. 2026 09:00")
    assert html is None
    assert subject == "SK Scout: 2 na schválenie (1 citlivé)"
    assert text.index("Hạn gia hạn cư trú") < text.index("Lễ hội Giáng sinh")
    assert "CITLIVÉ" in text and "fakty nesedia (1)" in text and "overenie OK" in text
    assert text.count("http") == 1 and "http://admin.example:5173/review" in text
    assert len(text) < 2000


def test_digest_mode_switch(monkeypatch):
    from app.services import review_notifications as rn

    monkeypatch.setattr(rn.settings, "email_digest_mode", "full")
    assert rn.build_digest_email([_article()], [], [], "x")[2] is not None
    monkeypatch.setattr(rn.settings, "email_digest_mode", "compact")
    assert rn.build_digest_email([_article()], [], [], "x")[2] is None


def test_sent_email_has_date_and_message_id(monkeypatch):
    from app.services import email_service as es

    sent = {}

    class FakeSMTP:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def login(self, *a):
            pass

        def starttls(self):
            pass

        def send_message(self, message):
            sent["m"] = message

    monkeypatch.setattr(es.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setattr(es.settings, "smtp_ssl", True)
    monkeypatch.setattr(es.settings, "smtp_host", "smtp.example")
    monkeypatch.setattr(es.settings, "smtp_user", "news@example.sk")
    monkeypatch.setattr(es.settings, "mail_from", "news@example.sk")
    monkeypatch.setattr(es.settings, "notify_emails_raw", "info@example.sk")
    es._send_sync("s", "t", None)
    assert sent["m"]["Date"] and sent["m"]["Message-ID"].endswith("@example.sk>")


def test_email_link_refuses_slovak_text_for_vietnamese_site(monkeypatch):
    article = _article(flags=[], title="Zamestnávatelia získajú prístup k vízovému portálu",
                       content="Slovenský vízový portál sa od januára otvorí aj pre zamestnávateľov.")

    async def get_or_none(id):
        return article

    async def save(update_fields):
        raise AssertionError("must not save")

    article.save = save
    monkeypatch.setattr(email_actions.ArticleProcessed, "get_or_none", staticmethod(get_or_none))
    app = FastAPI()
    app.include_router(email_actions.router, prefix="/api/v1")
    client = TestClient(app)
    token = email_service.make_action_token("art-1", "approve")
    refused = client.post(f"/api/v1/email-actions/{token}")
    assert refused.status_code == 422 and "nie je po vietnamsky" in refused.text
    assert article.status == ProcessedStatus.DRAFT
