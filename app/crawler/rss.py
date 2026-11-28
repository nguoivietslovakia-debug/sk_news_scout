"""RSS source fetcher."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel

try:
    import feedparser
except ModuleNotFoundError:  # pragma: no cover - exercised only in minimal local envs
    feedparser = None


class ArticleCandidate(BaseModel):
    """Article candidate discovered from a source endpoint."""

    url: str
    title: str
    published_at: Optional[datetime] = None
    summary: str = ""


class RSSFetcher:
    """Fetch article candidates from RSS feeds."""

    @staticmethod
    async def fetch(url: str) -> list[ArticleCandidate]:
        """Fetch and parse RSS feed entries."""
        if feedparser is None:
            raise RuntimeError("feedparser is not installed; install requirements.txt before crawling RSS sources")
        parsed: Any = feedparser.parse(url)
        candidates: list[ArticleCandidate] = []
        for entry in parsed.entries:
            published_at = None
            if getattr(entry, "published_parsed", None):
                published_at = datetime(*entry.published_parsed[:6])
            candidates.append(
                ArticleCandidate(
                    url=getattr(entry, "link", ""),
                    title=getattr(entry, "title", ""),
                    published_at=published_at,
                    summary=getattr(entry, "summary", ""),
                )
            )
        return [candidate for candidate in candidates if candidate.url]


rss_fetcher = RSSFetcher()
