"""Check that a rewritten article is really in Vietnamese before it can go live.

2026-12: several drafts were published on the Vietnamese site with Slovak titles
or Slovak body text (the model kept the source language). These helpers are a
cheap, deterministic gate that does not depend on the model's own judgement.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Letters with diacritics that exist in Vietnamese but not in Slovak.
# (á é í ó ú ý ô are shared by both languages and are therefore ignored.)
_VI_ONLY = set(
    "ăâđêơư"
    "àảãạắằẳẵặấầẩẫậ"
    "èẻẽẹếềểễệ"
    "ìỉĩị"
    "òỏõọồổỗộốờởỡợớ"
    "ùủũụừửữựứ"
    "ỳỷỹỵ"
)
# Letters that exist in Slovak (and Czech) but never in Vietnamese.
_SK_ONLY = set("äčďĺľňŕřšťžě")

_TAGS = re.compile(r"<[^>]+>")
_URLS = re.compile(r"https?://\S+|\[[^\]]*\]\([^)]*\)")
_SOURCES = re.compile(r"(^|\n)#+\s*Nguồn[\s\S]*$", re.IGNORECASE)

# Minimum share of Vietnamese-only letters among all letters of a longer text.
# Real Vietnamese news text has ~12–20 %; Slovak text has 0 %.
MIN_VI_SHARE_TEXT = 0.05


@dataclass
class LanguageCheck:
    ok: bool
    problems: list[str] = field(default_factory=list)


def _clean(text: str | None) -> str:
    """Drop HTML, links and the source list (source titles are legitimately Slovak)."""
    text = unicodedata.normalize("NFC", text or "")
    text = _SOURCES.sub("", text)
    text = _TAGS.sub(" ", text)
    return _URLS.sub(" ", text)


def letter_counts(text: str | None) -> tuple[int, int, int]:
    """Return (letters, vietnamese_only_letters, slovak_only_letters)."""
    letters = vi = sk = 0
    for char in _clean(text).lower():
        if not char.isalpha():
            continue
        letters += 1
        if char in _VI_ONLY:
            vi += 1
        elif char in _SK_ONLY:
            sk += 1
    return letters, vi, sk


def is_vietnamese_short(text: str | None) -> bool:
    """Title-like text: at least one Vietnamese-only letter and more of them than Slovak-only ones."""
    letters, vi, sk = letter_counts(text)
    if letters == 0:
        return False
    return vi >= 1 and vi > sk


def is_vietnamese_text(text: str | None, min_share: float = MIN_VI_SHARE_TEXT) -> bool:
    """Body-like text: Vietnamese-only letters make up at least ``min_share`` of all letters."""
    letters, vi, sk = letter_counts(text)
    if letters == 0:
        return False
    return vi / letters >= min_share and vi > sk


def check_vietnamese_article(
    *,
    title: str | None,
    summary: str | None,
    content: str | None,
    seo_title: str | None = None,
    seo_description: str | None = None,
) -> LanguageCheck:
    """Every public text field of a Vietnamese article must be in Vietnamese."""
    problems: list[str] = []
    if not is_vietnamese_short(title):
        problems.append("title")
    if not is_vietnamese_text(summary):
        problems.append("summary")
    if not is_vietnamese_text(content):
        problems.append("content")
    if seo_title and not is_vietnamese_short(seo_title):
        problems.append("seo_title")
    if seo_description and not is_vietnamese_text(seo_description):
        problems.append("seo_description")
    return LanguageCheck(ok=not problems, problems=problems)


def processed_article_language_problems(article: object) -> list[str]:
    """Problems for a stored ArticleProcessed in Vietnamese; empty list for other languages."""
    language = getattr(article, "language", None)
    language = getattr(language, "value", language)
    if str(language or "vi") != "vi":
        return []
    return check_vietnamese_article(
        title=getattr(article, "title", None),
        summary=getattr(article, "summary", None),
        content=getattr(article, "content", None),
        seo_title=getattr(article, "seo_title", None),
        seo_description=getattr(article, "seo_description", None),
    ).problems


NOT_VIETNAMESE_MESSAGE = (
    "Text nie je po vietnamsky ({fields}). Článok pre vietnamskú verziu webu sa nedá schváliť – "
    "najprv ho prelož/oprav v admine."
)
