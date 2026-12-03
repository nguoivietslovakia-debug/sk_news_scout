"""Source candidate fetchers: RSS/Atom, XML sitemaps and HTML listing pages.

Audit 2026-12: only RSS was implemented before ("scaffolded but not fully
implemented" for the other two types), so official sources such as the
Ministry of Interior press releases never produced a single candidate.

All fetchers share one async HTTP client configuration (timeout, User-Agent,
redirects) and return ``ArticleCandidate`` objects. Per-source tuning lives in
``Source.config`` (JSON):

``include_pattern``  regex the absolute candidate URL must match
``exclude_pattern``  regex that drops a candidate URL
``link_selector``    CSS selector for article links on a listing page
``max_items``        maximum candidates per crawl (default 30)
``max_age_days``     sitemap: ignore entries older than this (default 3)
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import urldefrag, urljoin, urlparse
from xml.etree import ElementTree

import httpx
from pydantic import BaseModel

try:
    import feedparser
except ModuleNotFoundError:  # pragma: no cover - exercised only in minimal local envs
    feedparser = None

try:
    from bs4 import BeautifulSoup
except ModuleNotFoundError:  # pragma: no cover
    BeautifulSoup = None


USER_AGENT = "NguoiViet.sk news monitor/2.0 (+https://www.nguoiviet.sk/lien-he/)"
HTTP_TIMEOUT = httpx.Timeout(20.0, connect=10.0)
DEFAULT_MAX_ITEMS = 30
DEFAULT_SITEMAP_MAX_AGE_DAYS = 3
_ASSET_SUFFIXES = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".pdf", ".doc", ".docx", ".xls", ".xlsx",
    ".zip", ".mp3", ".mp4", ".css", ".js", ".xml", ".rss",
)
_NON_ARTICLE_HINTS = (
    "/tag/", "/tags/", "/autor/", "/author/", "/kategoria/", "/category/", "/rubrika/", "/search",
    "/hladat", "/login", "/prihlasenie", "/registracia", "/kontakt", "/contact", "/archiv", "/predplatne",
    "/subscribe", "/rss", "/feed", "facebook.com", "twitter.com", "x.com/", "instagram.com", "youtube.com",
    "mailto:", "javascript:", "tel:",
)


class ArticleCandidate(BaseModel):
    """Article candidate discovered from a source endpoint."""

    url: str
    title: str
    published_at: Optional[datetime] = None
    summary: str = ""


class SourceConfig(BaseModel):
    """Normalized per-source crawl configuration (see module docstring)."""

    include_pattern: str = ""
    exclude_pattern: str = ""
    link_selector: str = ""
    max_items: int = DEFAULT_MAX_ITEMS
    max_age_days: int = DEFAULT_SITEMAP_MAX_AGE_DAYS

    @classmethod
    def from_raw(cls, raw: Any) -> "SourceConfig":
        """Build config from the JSON column, ignoring unknown or invalid keys."""
        if not isinstance(raw, dict):
            return cls()
        known = {key: raw[key] for key in cls.model_fields if key in raw and raw[key] is not None}
        try:
            return cls(**known)
        except Exception:  # invalid types in admin-entered JSON must not stop the crawl
            return cls()

    def accepts(self, url: str) -> bool:
        """Return whether a URL passes include/exclude patterns."""
        if self.include_pattern and not re.search(self.include_pattern, url):
            return False
        if self.exclude_pattern and re.search(self.exclude_pattern, url):
            return False
        return True


async def http_get(url: str) -> httpx.Response:
    """GET a URL with the crawler's shared settings and raise on HTTP errors."""
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "sk,en;q=0.8"})
        response.raise_for_status()
        return response


def _limit(candidates: list[ArticleCandidate], config: SourceConfig) -> list[ArticleCandidate]:
    """Deduplicate by URL, apply patterns and the per-source cap."""
    unique: dict[str, ArticleCandidate] = {}
    for candidate in candidates:
        url = urldefrag(candidate.url.strip())[0]
        if not url or not config.accepts(url):
            continue
        unique.setdefault(url, candidate.model_copy(update={"url": url}))
    return list(unique.values())[: max(1, config.max_items)]


class RSSFetcher:
    """Fetch article candidates from RSS/Atom feeds."""

    @staticmethod
    async def fetch(url: str, config: SourceConfig | None = None) -> list[ArticleCandidate]:
        """Download the feed with httpx (non-blocking, explicit UA) and parse it."""
        if feedparser is None:
            raise RuntimeError("feedparser is not installed; install requirements.txt before crawling RSS sources")
        config = config or SourceConfig()
        response = await http_get(url)
        parsed: Any = feedparser.parse(response.content)
        candidates: list[ArticleCandidate] = []
        for entry in parsed.entries:
            published_at = None
            struct = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
            if struct:
                published_at = datetime(*struct[:6], tzinfo=timezone.utc)
            candidates.append(
                ArticleCandidate(
                    url=getattr(entry, "link", ""),
                    title=getattr(entry, "title", ""),
                    published_at=published_at,
                    summary=getattr(entry, "summary", ""),
                )
            )
        return _limit([candidate for candidate in candidates if candidate.url], config)


class SitemapFetcher:
    """Fetch candidates from XML sitemaps, Google News sitemaps and sitemap indexes."""

    _NS = {
        "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
        "news": "http://www.google.com/schemas/sitemap-news/0.9",
    }

    async def fetch(self, url: str, config: SourceConfig | None = None, _depth: int = 0) -> list[ArticleCandidate]:
        """Return recent sitemap entries; follows at most one level of sitemap index."""
        config = config or SourceConfig()
        response = await http_get(url)
        candidates, child_sitemaps = self.parse(response.content, config)
        if child_sitemaps and _depth == 0:
            # Indexes list newest sitemaps first on most news sites; read the first three.
            for child_url in child_sitemaps[:3]:
                try:
                    candidates.extend(await self.fetch(child_url, config, _depth=1))
                except httpx.HTTPError:
                    continue
        candidates.sort(key=lambda item: item.published_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        return _limit(candidates, config)

    def parse(self, content: bytes, config: SourceConfig, now: datetime | None = None) -> tuple[list[ArticleCandidate], list[str]]:
        """Parse sitemap XML into candidates and child sitemap URLs."""
        now = now or datetime.now(timezone.utc)
        oldest = now - timedelta(days=max(1, config.max_age_days))
        root = ElementTree.fromstring(content)
        tag = root.tag.split("}")[-1]
        if tag == "sitemapindex":
            children = [loc.text.strip() for loc in root.iter() if loc.tag.endswith("loc") and loc.text]
            return [], children

        candidates: list[ArticleCandidate] = []
        for node in root.findall("sm:url", self._NS):
            loc = node.findtext("sm:loc", default="", namespaces=self._NS).strip()
            if not loc:
                continue
            title = node.findtext("news:news/news:title", default="", namespaces=self._NS).strip()
            stamp = (
                node.findtext("news:news/news:publication_date", default="", namespaces=self._NS)
                or node.findtext("sm:lastmod", default="", namespaces=self._NS)
            ).strip()
            published_at = parse_datetime(stamp)
            if published_at is not None and published_at < oldest:
                continue
            candidates.append(ArticleCandidate(url=loc, title=title, published_at=published_at))
        return candidates, []


class ListingPageFetcher:
    """Discover article links on an HTML listing page (press releases, news lists)."""

    async def fetch(self, url: str, config: SourceConfig | None = None) -> list[ArticleCandidate]:
        """Download a listing page and return probable article links."""
        config = config or SourceConfig()
        response = await http_get(url)
        return _limit(self.parse(response.text, str(response.url), config), config)

    def parse(self, html: str, base_url: str, config: SourceConfig) -> list[ArticleCandidate]:
        """Return article-like links from listing HTML.

        With ``link_selector`` only matching anchors are used. Otherwise a
        heuristic keeps same-site links whose anchor text looks like a headline
        (>= 20 characters) and whose URL looks like a detail page: a deeper path
        than the listing, a numeric/slug segment, or the listing URL plus extra
        query parameters (e.g. ``?tlacove-spravy&sprava=...`` on minv.sk).
        """
        if BeautifulSoup is None:
            raise RuntimeError("beautifulsoup4 is not installed")
        soup = BeautifulSoup(html, "html.parser")
        anchors = soup.select(config.link_selector) if config.link_selector else soup.find_all("a", href=True)
        base = urlparse(base_url)
        base_host = _site_host(base.netloc)
        candidates: list[ArticleCandidate] = []
        for anchor in anchors:
            href = str(anchor.get("href") or "").strip()
            if not href:
                continue
            absolute = urldefrag(urljoin(base_url, href))[0]
            parsed = urlparse(absolute)
            title = " ".join(anchor.get_text(" ", strip=True).split())
            if not title:
                title = str(anchor.get("title") or "").strip()
            if config.link_selector:
                if parsed.scheme in {"http", "https"}:
                    candidates.append(ArticleCandidate(url=absolute, title=title))
                continue
            if parsed.scheme not in {"http", "https"} or _site_host(parsed.netloc) != base_host:
                continue
            lowered = absolute.lower()
            if lowered.rstrip("/") == base_url.lower().rstrip("/"):
                continue
            if lowered.endswith(_ASSET_SUFFIXES) or any(hint in lowered for hint in _NON_ARTICLE_HINTS):
                continue
            if len(title) < 20:
                continue
            if not _looks_like_detail(parsed, base):
                continue
            candidates.append(ArticleCandidate(url=absolute, title=title))
        return candidates


def _site_host(netloc: str) -> str:
    """Return host without port and leading www."""
    host = netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _looks_like_detail(link: Any, listing: Any) -> bool:
    """Heuristic: is ``link`` (urlparse result) an article detail page of ``listing``?"""
    link_segments = [segment for segment in link.path.split("/") if segment]
    listing_segments = [segment for segment in listing.path.split("/") if segment]
    if listing.query and link.path == listing.path and link.query.startswith(listing.query) and len(link.query) > len(listing.query):
        return True
    if len(link_segments) > len(listing_segments) and link_segments[: len(listing_segments)] == listing_segments:
        return True
    last = link_segments[-1] if link_segments else ""
    return bool(re.search(r"\d{3,}", last) or last.count("-") >= 3)


def parse_datetime(value: str | None) -> Optional[datetime]:
    """Parse ISO-8601 / W3C datetimes used in sitemaps and article metadata."""
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        match = re.match(r"(\d{4}-\d{2}-\d{2})", text)
        if not match:
            return None
        parsed = datetime.fromisoformat(match.group(1))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


rss_fetcher = RSSFetcher()
sitemap_fetcher = SitemapFetcher()
listing_page_fetcher = ListingPageFetcher()
