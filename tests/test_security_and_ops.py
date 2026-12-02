"""Security regressions and operational helpers (no database needed)."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.admin import auth
from app.api.v1 import integrations
from app.config.settings import settings
from app.services.alert_service import build_run_digest
from app.workers.celery_app import _beat_schedule


def _client(router, prefix):
    app = FastAPI()
    app.include_router(router, prefix=prefix)
    return TestClient(app)


def test_register_with_bootstrap_header_is_forbidden():
    client = _client(auth.router, "/admin")
    response = client.post(
        "/admin/auth/register",
        headers={"x-user-role": "admin"},
        json={"email": "attacker@example.com", "password": "12345678", "role": "admin"},
    )
    assert response.status_code == 403


def test_anonymous_viewer_registration_is_forbidden():
    client = _client(auth.router, "/admin")
    response = client.post("/admin/auth/register", json={"email": "x@example.com", "password": "12345678"})
    assert response.status_code == 403


def test_integration_callback_requires_key(monkeypatch):
    monkeypatch.setattr(settings, "integration_api_key", "secret-key-123")
    client = _client(integrations.router, "/api/v1")
    body = {"slug": "abc", "wp_post_id": 5, "wp_url": "https://www.nguoiviet.sk/tintuc/abc/"}
    assert client.post("/api/v1/integrations/wordpress/published", json=body).status_code == 401
    wrong = client.post("/api/v1/integrations/wordpress/published", json=body, headers={"X-Integration-Key": "nope"})
    assert wrong.status_code == 401


def test_integration_disabled_without_configured_key(monkeypatch):
    monkeypatch.setattr(settings, "integration_api_key", None)
    client = _client(integrations.router, "/api/v1")
    body = {"slug": "abc", "wp_post_id": 5, "wp_url": "https://www.nguoiviet.sk/tintuc/abc/"}
    response = client.post("/api/v1/integrations/wordpress/published", json=body, headers={"X-Integration-Key": ""})
    assert response.status_code == 401


def test_run_digest_flags_high_failure_ratio():
    message, is_alert = build_run_digest(
        {"candidates": 100, "failed": 40, "drafted": 2, "sources_due": 5}, ["zdroj 'MV SR' nevrátil nič"], 3
    )
    assert is_alert and "40/100" in message and "MV SR" in message and "3 čaká" in message
    _, quiet = build_run_digest({"candidates": 100, "failed": 2, "drafted": 4, "sources_due": 5}, [], 1)
    assert not quiet


def test_beat_schedule_from_settings():
    schedule = _beat_schedule("09:00, 15:30")
    assert set(schedule) == {"crawl-cycle-0900", "crawl-cycle-1530"}


def test_tips_endpoint_requires_login():
    from app.api.admin import tips

    client = _client(tips.router, "/admin")
    response = client.post("/admin/tips", json={"url": "https://www.teraz.sk/clanok/1"})
    assert response.status_code in {401, 403}
