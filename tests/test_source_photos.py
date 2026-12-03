"""Per-source photo permission with credit (images_allowed / image_credit)."""

import asyncio
from types import SimpleNamespace

import pytest

from app.schemas.source import _validate_source_config
from app.services import crawler_pipeline_service as cps
from app.services.crawler_pipeline_service import CrawlerPipelineService


def _src(id, config, name="Src"):
    return SimpleNamespace(id=id, config=config, name=name)


def test_photo_rules_only_for_permitted_sources(monkeypatch):
    monkeypatch.setattr(cps.settings, "use_source_images", False)
    rules = CrawlerPipelineService._photo_rules([
        _src("a", {"images_allowed": True, "image_credit": "TASR"}),
        _src("b", {}),
        _src("c", {"images_allowed": True}, name="MV SR"),
    ])
    assert rules == {"a": "TASR", "c": "MV SR"}


def test_snapshot_skips_unpermitted_sources_and_adds_credit(monkeypatch):
    async def get_images(raw_id):
        return [SimpleNamespace(raw=raw_id)]

    monkeypatch.setattr(cps.ArticleRawRepository, "get_images", staticmethod(get_images))
    monkeypatch.setattr(cps.source_image_service, "serialize", lambda image: {"id": image.raw})
    raws = [SimpleNamespace(id="r1", source_id="b"), SimpleNamespace(id="r2", source_id="a")]
    images = asyncio.run(CrawlerPipelineService._source_image_snapshot(raws, {"a": "TASR"}))
    assert [img["raw_article_id"] for img in images] == ["r2"]
    assert images[0]["credit"] == "TASR" and images[0]["is_cover"] is True
    content = CrawlerPipelineService.with_photo_credit("Body", images)
    assert content.endswith("Ảnh: TASR")
    assert CrawlerPipelineService.with_photo_credit(content, images) == content


def test_no_credit_for_generated_images():
    assert CrawlerPipelineService.with_photo_credit("Body", [{"image_origin": "generated", "is_cover": True}]) == "Body"


def test_config_validation():
    assert _validate_source_config({"images_allowed": True, "image_credit": "TASR"})
    with pytest.raises(ValueError):
        _validate_source_config({"images_allowed": "yes"})
