"""Render the article body (light Markdown) to clean HTML for WordPress.

The rewriter writes Markdown (``## Heading``, ``- item``, ``**bold**``,
``[text](url)``). The WordPress publisher on the VPS only understood ``**bold**``
and numbered lists, so ``## Điều gì xảy ra`` was published literally and source
links showed the whole URL. ``content_html`` in the public API gives the
publisher ready HTML in which every link reads as the source article's title.

No external dependency: the subset below is all the rewriter produces.
"""

from __future__ import annotations

import html
import re
from urllib.parse import urlsplit

_LINK_MD = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")
_BARE_URL = re.compile(r"(?<![\"'=>])(https?://[^\s<>\"')\]]+)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_TRAILING = ".,;:)"


def _clean_url(url: str) -> tuple[str, str]:
    trailing = ""
    while url and url[-1] in _TRAILING:
        trailing = url[-1] + trailing
        url = url[:-1]
    return url, trailing


def _label_for(url: str, titles: dict[str, str]) -> str:
    """Source article title for a URL, else the site name (never the raw URL)."""
    key = url.split("#", 1)[0]
    for candidate in (key, key.split("?", 1)[0], key.rstrip("/")):
        if candidate in titles:
            return titles[candidate]
    host = urlsplit(url).netloc
    return host[4:] if host.startswith("www.") else host or url


def _anchor(url: str, label: str) -> str:
    return (
        f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">'
        f"{html.escape(label, quote=False)}</a>"
    )


def _inline(text: str, titles: dict[str, str]) -> str:
    """Escape text, then render **bold**, [text](url) and bare URLs as titled links."""
    placeholders: list[str] = []

    def keep(fragment: str) -> str:
        placeholders.append(fragment)
        return f"\x00{len(placeholders) - 1}\x00"

    def md_link(match: re.Match[str]) -> str:
        url, _ = _clean_url(match.group(2))
        label = match.group(1).strip()
        if label.startswith(("http://", "https://")):
            label = _label_for(url, titles)
        return keep(_anchor(url, label))

    def bare(match: re.Match[str]) -> str:
        url, trailing = _clean_url(match.group(1))
        return keep(_anchor(url, _label_for(url, titles))) + trailing

    text = _LINK_MD.sub(md_link, text)
    text = _BARE_URL.sub(bare, text)
    text = html.escape(text, quote=False)
    text = _BOLD.sub(r"<strong>\1</strong>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: placeholders[int(m.group(1))], text)


def render_content_html(content: str, link_titles: dict[str, str] | None = None) -> str:
    """Convert the article body to HTML (h2/h3, p, ul/ol, strong, a)."""
    titles = {key.split("#", 1)[0]: value for key, value in (link_titles or {}).items() if key and value}
    for key, value in list(titles.items()):
        titles.setdefault(key.split("?", 1)[0], value)
        titles.setdefault(key.rstrip("/"), value)

    blocks: list[str] = []
    paragraph: list[str] = []
    list_items: list[str] = []
    list_tag = ""

    def flush_paragraph() -> None:
        if paragraph:
            blocks.append("<p>" + "<br>".join(_inline(line, titles) for line in paragraph) + "</p>")
            paragraph.clear()

    def flush_list() -> None:
        nonlocal list_tag
        if list_items:
            blocks.append(f"<{list_tag}>" + "".join(f"<li>{item}</li>" for item in list_items) + f"</{list_tag}>")
            list_items.clear()
        list_tag = ""

    for raw_line in (content or "").replace("\r\n", "\n").split("\n"):
        line = raw_line.strip()
        if not line:
            flush_paragraph()
            flush_list()
            continue
        heading = re.match(r"^(#{1,4})\s+(.+?)\s*#*$", line)
        if heading:
            flush_paragraph()
            flush_list()
            level = 2 if len(heading.group(1)) <= 2 else 3
            blocks.append(f"<h{level}>{_inline(heading.group(2), titles)}</h{level}>")
            continue
        bullet = re.match(r"^[-*•–]\s+(.+)$", line)
        numbered = re.match(r"^\d+[.)]\s+(.+)$", line)
        if bullet or numbered:
            flush_paragraph()
            tag = "ul" if bullet else "ol"
            if list_tag and list_tag != tag:
                flush_list()
            list_tag = tag
            list_items.append(_source_item(_inline((bullet or numbered).group(1), titles)))
            continue
        flush_list()
        paragraph.append(line)
    flush_paragraph()
    flush_list()
    return "\n".join(blocks)


def _source_item(item_html: str) -> str:
    """'STVR – Title – <a>Title</a>' -> 'STVR – <a>Title</a>' (avoid the title twice)."""
    match = re.match(r"^(.*?)\s+[–-]\s+(.+?)\s+[–-]\s+(<a [^>]+>)(.+?)</a>$", item_html)
    if match and match.group(2).strip() == match.group(4).strip():
        return f"{match.group(1)} – {match.group(3)}{match.group(4)}</a>"
    return item_html
