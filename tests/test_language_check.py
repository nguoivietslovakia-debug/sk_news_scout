"""Language gate: Slovak text must never be approved for the Vietnamese site (2026-12)."""

from types import SimpleNamespace

from app.crawler.language_check import (
    check_vietnamese_article,
    is_vietnamese_short,
    is_vietnamese_text,
    processed_article_language_problems,
)

SK_TITLE = "Zamestnávatelia na Slovensku získajú prístup k vízovému portálu od 2027"
SK_TEXT = (
    "Slovenský vízový portál, ktorý doteraz slúžil najmä vysokým školám na evidenciu zahraničných študentov, "
    "sa od 1. januára 2027 otvorí aj pre zamestnávateľov so sídlom na Slovensku. Tento krok má uľahčiť a "
    "spriehľadniť proces získavania zahraničných pracovníkov pre slovenské firmy."
)
VI_TITLE = "Từ năm 2027, chủ lao động tại Slovakia được tiếp cận cổng thông tin thị thực"
VI_TEXT = (
    "Cổng thông tin thị thực của Slovakia, vốn đến nay chủ yếu được các trường đại học sử dụng, từ ngày "
    "1/1/2027 sẽ mở cả cho các chủ lao động có trụ sở tại Slovakia. Bước đi này nhằm giúp quá trình tuyển "
    "dụng lao động nước ngoài dễ dàng và minh bạch hơn.\n\n"
    "## Nguồn\n- STVR – [Zamestnávatelia získajú prístup k vízovému portálu](https://spravy.stvr.sk/x)"
)


def test_slovak_title_and_text_are_rejected():
    assert not is_vietnamese_short(SK_TITLE)
    assert not is_vietnamese_text(SK_TEXT)


def test_vietnamese_title_and_text_pass_even_with_slovak_source_titles():
    assert is_vietnamese_short(VI_TITLE)
    assert is_vietnamese_text(VI_TEXT)


def test_slovak_names_inside_vietnamese_text_are_fine():
    text = "Ủy viên Stavrovská ký sửa đổi luật về trợ cấp trẻ em; Národná rada sẽ họp lại vào thứ Ba tại Bratislava."
    assert is_vietnamese_text(text)


def test_mixed_article_lists_every_slovak_field():
    result = check_vietnamese_article(title=SK_TITLE, summary=VI_TEXT, content=VI_TEXT, seo_title=SK_TITLE)
    assert not result.ok
    assert result.problems == ["title", "seo_title"]


def test_fully_vietnamese_article_passes():
    result = check_vietnamese_article(
        title=VI_TITLE, summary=VI_TEXT, content=VI_TEXT, seo_title=VI_TITLE, seo_description=VI_TEXT
    )
    assert result.ok and result.problems == []


def test_html_content_is_checked_without_tags():
    assert is_vietnamese_text("<h2>Điều gì xảy ra</h2><p>" + VI_TEXT + "</p>")
    assert not is_vietnamese_text("<h2>Čo sa stalo</h2><p>" + SK_TEXT + "</p>")


def test_stored_article_gate_only_for_vietnamese():
    sk_draft = SimpleNamespace(language="vi", title=SK_TITLE, summary=SK_TEXT, content=SK_TEXT, seo_title="", seo_description="")
    assert processed_article_language_problems(sk_draft) == ["title", "summary", "content"]
    slovak_language = SimpleNamespace(language=SimpleNamespace(value="sk"), title=SK_TITLE, summary=SK_TEXT, content=SK_TEXT)
    assert processed_article_language_problems(slovak_language) == []
