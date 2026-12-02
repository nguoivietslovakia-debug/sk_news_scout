"""Unit tests for sitemap and listing-page discovery (audit 2026-12)."""

from datetime import datetime, timezone

from app.crawler.rss import ListingPageFetcher, SitemapFetcher, SourceConfig, _limit, ArticleCandidate, parse_datetime

SITEMAP = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">
  <url><loc>https://example.sk/clanok/novy-zakon-o-pobyte-cudzincov</loc>
    <news:news><news:publication_date>2026-12-01T08:00:00+01:00</news:publication_date>
    <news:title>Novy zakon o pobyte cudzincov</news:title></news:news></url>
  <url><loc>https://example.sk/clanok/stary</loc><lastmod>2026-10-01</lastmod></url>
</urlset>"""

INDEX = b"""<?xml version="1.0"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<sitemap><loc>https://example.sk/sitemap-1.xml</loc></sitemap></sitemapindex>"""

LISTING = """<html><body>
<nav><a href="/kontakt">Kontakt na ministerstvo vnutra SR a podatelna</a></nav>
<div class="news">
  <a href="/?tlacove-spravy-1&sprava=policia-upozornuje-na-podvody">Policia upozornuje na nove podvody s balikmi</a>
  <a href="/?tlacove-spravy&sprava=x">Kratke</a>
  <a href="https://facebook.com/minv">Sledujte nas na Facebooku a Instagrame</a>
  <a href="/subor.pdf">Vyrocna sprava ministerstva za rok 2025 v PDF</a>
</div></body></html>"""


def test_sitemap_filters_old_entries_and_reads_news_title():
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)
    items, children = SitemapFetcher().parse(SITEMAP, SourceConfig(max_age_days=3), now=now)
    assert children == []
    assert [item.url for item in items] == ["https://example.sk/clanok/novy-zakon-o-pobyte-cudzincov"]
    assert items[0].title == "Novy zakon o pobyte cudzincov"


def test_sitemap_index_returns_children():
    items, children = SitemapFetcher().parse(INDEX, SourceConfig())
    assert items == [] and children == ["https://example.sk/sitemap-1.xml"]


def test_listing_heuristic_keeps_query_detail_pages_only():
    items = ListingPageFetcher().parse(LISTING, "https://www.minv.sk/?tlacove-spravy", SourceConfig())
    assert [item.url for item in items] == ["https://www.minv.sk/?tlacove-spravy-1&sprava=policia-upozornuje-na-podvody"]


def test_listing_selector_and_patterns():
    config = SourceConfig(link_selector=".news a", exclude_pattern=r"\.pdf$|facebook")
    items = _limit(ListingPageFetcher().parse(LISTING, "https://www.minv.sk/?tlacove-spravy", config), config)
    assert len(items) == 2  # selector keeps all news links, patterns drop pdf + facebook


def test_limit_dedupes_and_caps():
    items = [ArticleCandidate(url=f"https://a.sk/{i % 3}#x", title="t") for i in range(10)]
    assert len(_limit(items, SourceConfig(max_items=2))) == 2


def test_config_from_raw_ignores_garbage():
    assert SourceConfig.from_raw({"max_items": "abc"}).max_items == 30
    assert SourceConfig.from_raw(None).include_pattern == ""


def test_parse_datetime_variants():
    assert parse_datetime("2026-12-01T08:00:00Z").tzinfo is not None
    assert parse_datetime("2026-12-01").day == 1
    assert parse_datetime("nonsense") is None
