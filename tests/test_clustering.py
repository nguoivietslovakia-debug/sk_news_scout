"""Event clustering tests (lexical fallback path, no network)."""

import asyncio
from types import SimpleNamespace

from app.config.settings import settings
from app.crawler.clustering import EventClusterer, is_repeat_of_recent, lexical_similarity


def ctx(title, relevance=60, impact=40, category="legal", source="s1"):
    return {
        "raw_article": SimpleNamespace(title_original=title, text_original=""),
        "scores": {"vietnam_relevance": relevance, "slovakia_impact": impact, "overall": 50},
        "source": SimpleNamespace(id=source),
        "category": category,
        "classification": None,
    }


def run(contexts):
    clusterer = EventClusterer()
    clusterer.client = None  # force lexical path
    return asyncio.run(clusterer.cluster(contexts))


def test_same_event_from_two_media_is_one_cluster():
    clusters = run([
        ctx("Vláda schválila zvýšenie minimálnej mzdy na rok 2027", 80, source="teraz"),
        ctx("Minimálna mzda sa v roku 2027 zvýši, schválila vláda", 60, source="aktuality"),
        ctx("Slovan Bratislava zdolal Trnavu v derby", 60, category="sports"),
    ])
    assert len(clusters) == 2
    assert len(clusters[0].contexts) == 2  # corroborated event ranks first
    assert clusters[0].category == "legal"


def test_cluster_size_is_capped():
    contexts = [ctx(f"Cudzinecká polícia mení otváracie hodiny pracoviska {i}") for i in range(8)]
    clusters = run(contexts)
    assert max(len(c.contexts) for c in clusters) <= settings.max_sources_per_draft


def test_repeat_detection_and_similarity_ignores_diacritics():
    assert lexical_similarity("Daňové priznanie do 31. marca", "danove priznanie do 31 marca") == 1.0
    assert is_repeat_of_recent("Minimálna mzda 2027 schválená vládou", ["Vláda schválila minimálnu mzdu 2027"])
    assert not is_repeat_of_recent("Nový cestovný poriadok vlakov", ["Vláda schválila minimálnu mzdu 2027"])
