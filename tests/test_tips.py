"""Editor tip flow with repositories and models mocked (no database, no network)."""

import asyncio
from types import SimpleNamespace

import pytest

from app.crawler.classifier import BatchClassificationResult, ClassificationResult
from app.crawler.extractor import ShortTextError
from app.services import crawler_pipeline_service as svc


@pytest.fixture
def env(monkeypatch):
    calls = {}

    async def budget(month, limit):
        return SimpleNamespace(spent_usd=0.5)

    async def no_raw(**kwargs):
        return None

    async def paywall(url, *args, **kwargs):
        raise ShortTextError("teaser only")

    async def create_raw(data):
        calls["raw"] = data
        return SimpleNamespace(id="raw-1", title_original=data["title_original"], text_original=data["text_original"],
                               published_at=None, source=SimpleNamespace(id="tips", trust_score=8))

    async def tips_source():
        return SimpleNamespace(id="tips", language="sk", trust_score=8)

    async def categories():
        return [SimpleNamespace(slug="tax", label_vi="Thuế"), SimpleNamespace(slug="legal", label_vi="Pháp lý")]

    async def classify(inputs, cats, correlation_id=None):
        return BatchClassificationResult(items=[ClassificationResult(raw_article_id="raw-1", is_rejected=True, categories=["legal"])])

    async def update(raw_id, data):
        calls.setdefault("updates", []).append(data)

    async def draft(category, contexts, editor_note=None, force_review=False, extra_flags=None):
        calls["draft"] = dict(category=category, note=editor_note, force=force_review, flags=extra_flags)
        return SimpleNamespace(id="art-1", title="Hạn nộp thuế")

    monkeypatch.setattr(svc.BudgetRepository, "get_month_summary", staticmethod(budget))
    monkeypatch.setattr(svc.ArticleRaw, "get_or_none", staticmethod(no_raw))
    monkeypatch.setattr(svc.article_extractor, "extract", paywall)
    monkeypatch.setattr(svc.ArticleRawRepository, "create_one", staticmethod(create_raw))
    monkeypatch.setattr(svc.ArticleRawRepository, "update", staticmethod(update))
    monkeypatch.setattr(svc.CrawlerPipelineService, "_tips_source", staticmethod(tips_source))
    monkeypatch.setattr(svc.CategoryRepository, "get_active", staticmethod(categories))
    monkeypatch.setattr(svc.article_classifier, "classify", classify)
    monkeypatch.setattr(svc.CrawlerPipelineService, "_create_grouped_draft", staticmethod(draft))
    return calls


def test_paywalled_link_without_text_asks_for_text(env):
    with pytest.raises(svc.TipError, match="Vložte text"):
        asyncio.run(svc.CrawlerPipelineService.process_tip("https://www.sme.sk/clanok/123"))


def test_paywalled_link_with_pasted_text_creates_reviewed_draft(env):
    text = "Finančná správa pripomína termín podania daňového priznania do 31. marca 2027.\nViac textu " * 5
    result = asyncio.run(
        svc.CrawlerPipelineService.process_tip(
            "https://www.sme.sk/clanok/123", category="tax", editor_note="zdôrazni živnostníkov", pasted_text=text
        )
    )
    assert result == {"status": "created", "article_id": "art-1", "title": "Hạn nộp thuế"}
    assert env["raw"]["text_original"] == text.strip()
    assert env["draft"]["category"] == "tax"            # editor's category wins over classifier
    assert env["draft"]["force"] is True                 # tips never auto-approve
    assert env["draft"]["note"] == "zdôrazni živnostníkov"
    assert set(env["draft"]["flags"]) == {"editor_tip", "classifier_rejected"}


def test_existing_processed_link_is_not_rewritten_again(env, monkeypatch):
    async def existing_raw(**kwargs):
        return SimpleNamespace(id="raw-9")

    async def processed_ids(raw_id):
        return ["art-9"]

    async def get_article(id):
        return SimpleNamespace(id="art-9", title="Đã có")

    monkeypatch.setattr(svc.ArticleRaw, "get_or_none", staticmethod(existing_raw))
    monkeypatch.setattr(svc.ArticleRawRepository, "get_processed_ids", staticmethod(processed_ids))
    monkeypatch.setattr(svc.ArticleProcessed, "get", staticmethod(get_article))
    result = asyncio.run(svc.CrawlerPipelineService.process_tip("https://www.minv.sk/?tlacove-spravy-1&sprava=x"))
    assert result["status"] == "exists" and result["article_id"] == "art-9"
    assert "draft" not in env


def test_budget_exhausted_blocks_tip(env, monkeypatch):
    async def spent(month, limit):
        return SimpleNamespace(spent_usd=999)

    monkeypatch.setattr(svc.BudgetRepository, "get_month_summary", staticmethod(spent))
    with pytest.raises(svc.TipError, match="rozpočet"):
        asyncio.run(svc.CrawlerPipelineService.process_tip("https://www.teraz.sk/x"))
