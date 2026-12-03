"""Pipeline routing + event grouping with repositories mocked (no database)."""

import asyncio
from types import SimpleNamespace

from app.config.constants import Priority, RawRoutingDecision
from app.crawler import clustering
from app.crawler.classifier import ClassificationResult
from app.services import crawler_pipeline_service as svc


def raw(i, title):
    return SimpleNamespace(id=f"r{i}", title_original=title, text_original="", published_at=None, original_url=f"https://x.sk/{i}")


def cls(i, relevance_hits, impact_hits, categories):
    return ClassificationResult(
        raw_article_id=f"r{i}", is_rejected=False, categories=categories, priority=Priority.MEDIUM,
        relevance_hits=relevance_hits, impact_hits=impact_hits,
    )


def test_routing_grouping_repeat_and_cap(monkeypatch):
    updates, drafts = {}, []

    async def fake_update(raw_id, data):
        updates.setdefault(raw_id, {}).update(data)

    async def fake_source(_raw):
        return SimpleNamespace(id="src", trust_score=9, name="Teraz")

    async def fake_recent(exclude_ids):
        return ["Polícia varuje pred podvodmi s balíkmi"]

    async def fake_draft(category, contexts):
        drafts.append((category, [ctx["raw_article"].id for ctx in contexts]))

    monkeypatch.setattr(svc.ArticleRawRepository, "update", staticmethod(fake_update))
    monkeypatch.setattr(svc.CrawlerPipelineService, "_get_raw_source", staticmethod(fake_source))
    monkeypatch.setattr(svc.CrawlerPipelineService, "_recent_drafted_titles", staticmethod(fake_recent))
    monkeypatch.setattr(svc.CrawlerPipelineService, "_create_grouped_draft", staticmethod(fake_draft))
    monkeypatch.setattr(svc.event_clusterer, "client", None)
    monkeypatch.setattr(svc.settings, "max_drafts_per_run", 1)

    pairs = [
        (raw(1, "Vláda schválila zvýšenie minimálnej mzdy na rok 2027"), cls(1, 4, 3, ["business", "legal"])),
        (raw(2, "Minimálna mzda sa v roku 2027 zvýši, schválila vláda"), cls(2, 3, 2, ["business"])),
        (raw(3, "Bundesliga: Freiburg remizoval s Lipskom"), cls(3, 2, 0, ["sports"])),          # below thresholds
        (raw(4, "Polícia varuje pred podvodmi s balíkmi"), cls(4, 4, 3, ["community-news"])),     # repeat of recent
        (raw(5, "Nový cestovný poriadok vlakov od decembra"), cls(5, 3, 3, ["travel"])),          # over the cap
    ]
    stats = asyncio.run(svc.CrawlerPipelineService._process_raw_article(pairs))

    assert updates["r3"]["routing_decision"] == RawRoutingDecision.REJECT
    assert drafts == [("business", ["r1", "r2"])]  # one event, two media, primary category only
    assert updates["r4"]["rewrite_failure_reason"] == "repeat_of_recent_event"
    assert updates["r5"]["rewrite_failure_reason"] == "daily_draft_cap"
    assert stats["drafted"] == 1 and stats["rejected"] == 1 and stats["archived"] == 2
