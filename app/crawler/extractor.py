"""Article detail-page content, metadata, and image discovery."""

import json
from datetime import datetime
from typing import Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field


MAX_SOURCE_METADATA_ITEMS = 30
MIN_ARTICLE_TEXT_CHARS = 400


class ShortTextError(ValueError):
    """Extracted text is a teaser only (paywall or JavaScript-rendered page)."""


class SourceImageCandidate(BaseModel):
    """Unverified source image discovered in article metadata or content."""

    original_url: str
    resolved_url: str
    alt_text: str = ""
    caption: str = ""
    position: int = 0
    priority: int = 2


class ExtractedArticle(BaseModel):
    """Extracted article detail content."""

    title: str
    text: str
    raw_html: str
    published_at: Optional[datetime] = None
    source_categories: list[str] = Field(default_factory=list)
    source_tags: list[str] = Field(default_factory=list)
    image_candidates: list[SourceImageCandidate] = Field(default_factory=list)


class ArticleExtractor:
    """Fetch and extract readable text from article pages."""

    @staticmethod
    async def extract(url: str, fallback_title: str = "", fallback_summary: str = "") -> ExtractedArticle:
        """Fetch a page and return extracted title, text, publication date and raw HTML."""
        from app.crawler.rss import http_get

        response = await http_get(url)

        soup = BeautifulSoup(response.text, "html.parser")
        json_ld = ArticleExtractor._json_ld_payloads(soup)
        published_at = ArticleExtractor._extract_published_at(soup, json_ld)
        json_ld_body = ArticleExtractor._json_ld_article_body(json_ld)
        for element in soup(["script", "style", "noscript"]):
            element.decompose()

        title = fallback_title or ArticleExtractor._extract_title(soup)
        html_text = ArticleExtractor._extract_text(soup)
        # Audit 2026-12: prefer the publisher's own JSON-LD articleBody when it is
        # longer than what the <p> heuristic found (common on news sites).
        text = json_ld_body if len(json_ld_body) > len(html_text) else html_text
        text = text or fallback_summary
        if len(text) < MIN_ARTICLE_TEXT_CHARS:
            # Paywalled or JS-only pages yield a teaser; refuse to rewrite a teaser.
            raise ShortTextError(f"Extracted text too short ({len(text)} chars) - paywall or JS-rendered page: {url}")
        source_categories, source_tags = ArticleExtractor._extract_source_metadata(soup)
        text = ArticleExtractor.prepend_source_metadata(text, source_categories, source_tags)
        return ExtractedArticle(
            title=title,
            text=text,
            raw_html=response.text,
            published_at=published_at,
            source_categories=source_categories,
            source_tags=source_tags,
            image_candidates=ArticleExtractor._extract_image_candidates(soup, str(response.url)),
        )

    @staticmethod
    def _extract_published_at(soup: BeautifulSoup, json_ld: list[dict]) -> Optional[datetime]:
        """Return the publication time from meta tags, JSON-LD or <time> elements."""
        from app.crawler.rss import parse_datetime

        selectors = (
            'meta[property="article:published_time"]',
            'meta[name="article:published_time"]',
            'meta[itemprop="datePublished"]',
            'meta[name="pubdate"]',
            'meta[name="date"]',
            'meta[property="og:updated_time"]',
        )
        for selector in selectors:
            meta = soup.select_one(selector)
            if meta is not None and (value := parse_datetime(str(meta.get("content") or ""))):
                return value
        for payload in json_ld:
            if value := parse_datetime(str(payload.get("datePublished") or "")):
                return value
        time_tag = soup.find("time", attrs={"datetime": True})
        if time_tag is not None:
            return parse_datetime(str(time_tag.get("datetime")))
        return None

    @staticmethod
    def _json_ld_article_body(json_ld: list[dict]) -> str:
        """Return the longest JSON-LD articleBody, if the publisher provides one."""
        bodies = [str(payload.get("articleBody") or "").strip() for payload in json_ld]
        return max(bodies, key=len, default="")

    @staticmethod
    def prepend_source_metadata(text: str, categories: list[str], tags: list[str]) -> str:
        """Return article text with a deterministic source metadata header."""
        category_text = ", ".join(categories)
        tag_text = ", ".join(tags)
        return f"Source categories: {category_text}\nSource tags: {tag_text}\n\nOriginal content:\n{text}".rstrip()

    @staticmethod
    def _extract_title(soup: BeautifulSoup) -> str:
        """Extract title from HTML."""
        if soup.title and soup.title.string:
            return soup.title.string.strip()
        heading = soup.find("h1")
        return heading.get_text(" ", strip=True) if heading else ""

    @staticmethod
    def _extract_text(soup: BeautifulSoup) -> str:
        """Extract readable article text from HTML."""
        article = soup.find("article") or soup.find("main") or soup.body
        if article is None:
            return ""
        paragraphs = [p.get_text(" ", strip=True) for p in article.find_all("p")]
        paragraphs = [paragraph for paragraph in paragraphs if len(paragraph) > 40]
        return "\n\n".join(paragraphs)

    @staticmethod
    def _extract_source_metadata(soup: BeautifulSoup) -> tuple[list[str], list[str]]:
        """Extract normalized source categories and tags from common metadata."""
        categories: list[str] = []
        tags: list[str] = []
        for meta in soup.find_all("meta"):
            key = str(meta.get("property") or meta.get("name") or "").strip().lower()
            content = str(meta.get("content") or "").strip()
            if not content:
                continue
            if key == "article:section":
                categories.extend(ArticleExtractor._split_metadata(content))
            elif key in {"article:tag", "news_keywords", "keywords"}:
                tags.extend(ArticleExtractor._split_metadata(content))

        for link in soup.select('a[rel~="tag"], a[href*="/tag/"], a[href*="/tags/"]'):
            tags.append(link.get_text(" ", strip=True))

        for payload in ArticleExtractor._json_ld_payloads(soup):
            categories.extend(ArticleExtractor._metadata_values(payload.get("articleSection")))
            tags.extend(ArticleExtractor._metadata_values(payload.get("keywords")))
        return ArticleExtractor._normalize_values(categories), ArticleExtractor._normalize_values(tags)

    @staticmethod
    def _extract_image_candidates(soup: BeautifulSoup, base_url: str) -> list[SourceImageCandidate]:
        """Discover source images ordered by editorial cover preference."""
        candidates: list[SourceImageCandidate] = []

        def add(url: str, *, priority: int, alt_text: str = "", caption: str = "") -> None:
            resolved_url = urljoin(base_url, url.strip())
            if not url.strip() or resolved_url.lower().startswith("data:"):
                return
            candidates.append(
                SourceImageCandidate(
                    original_url=url.strip(),
                    resolved_url=resolved_url,
                    alt_text=alt_text.strip(),
                    caption=caption.strip(),
                    position=len(candidates),
                    priority=priority,
                )
            )

        for selector in ('meta[property="og:image"]', 'meta[property="og:image:url"]', 'meta[name="twitter:image"]'):
            for meta in soup.select(selector):
                add(str(meta.get("content") or ""), priority=0)

        for payload in ArticleExtractor._json_ld_payloads(soup):
            for image_url in ArticleExtractor._json_ld_images(payload.get("image")):
                add(image_url, priority=1)

        container = soup.find("article") or soup.find("main")
        if container is not None:
            for image in container.find_all("img"):
                image_url = str(
                    image.get("src")
                    or image.get("data-src")
                    or image.get("data-lazy-src")
                    or ""
                )
                figure = image.find_parent("figure")
                caption = ""
                if figure is not None:
                    figcaption = figure.find("figcaption")
                    caption = figcaption.get_text(" ", strip=True) if figcaption else ""
                add(image_url, priority=2, alt_text=str(image.get("alt") or ""), caption=caption)

        unique: dict[str, SourceImageCandidate] = {}
        for candidate in sorted(candidates, key=lambda item: (item.priority, item.position)):
            unique.setdefault(candidate.resolved_url, candidate)
        return list(unique.values())

    @staticmethod
    def _json_ld_payloads(soup: BeautifulSoup) -> list[dict]:
        """Return flattened JSON-LD dictionaries."""
        payloads: list[dict] = []
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                value = json.loads(script.string or script.get_text())
            except (TypeError, json.JSONDecodeError):
                continue
            queue = value if isinstance(value, list) else [value]
            for item in queue:
                if not isinstance(item, dict):
                    continue
                graph = item.get("@graph")
                if isinstance(graph, list):
                    payloads.extend(node for node in graph if isinstance(node, dict))
                payloads.append(item)
        return payloads

    @staticmethod
    def _json_ld_images(value: object) -> list[str]:
        """Return image URLs from common JSON-LD image shapes."""
        if isinstance(value, str):
            return [value]
        if isinstance(value, dict):
            url = value.get("url") or value.get("contentUrl")
            return [str(url)] if url else []
        if isinstance(value, list):
            return [url for item in value for url in ArticleExtractor._json_ld_images(item)]
        return []

    @staticmethod
    def _metadata_values(value: object) -> list[str]:
        """Return metadata values from JSON-LD scalar or list shapes."""
        if isinstance(value, str):
            return ArticleExtractor._split_metadata(value)
        if isinstance(value, list):
            return [str(item) for item in value if isinstance(item, (str, int, float))]
        return []

    @staticmethod
    def _split_metadata(value: str) -> list[str]:
        """Split comma-delimited metadata while preserving single values."""
        return [item.strip() for item in value.split(",") if item.strip()]

    @staticmethod
    def _normalize_values(values: list[str]) -> list[str]:
        """Normalize, deduplicate, and limit source metadata values."""
        normalized: list[str] = []
        seen: set[str] = set()
        for value in values:
            clean = " ".join(value.split()).strip(" ,;|")
            key = clean.casefold()
            if not clean or key in seen:
                continue
            seen.add(key)
            normalized.append(clean)
            if len(normalized) >= MAX_SOURCE_METADATA_ITEMS:
                break
        return normalized


article_extractor = ArticleExtractor()
