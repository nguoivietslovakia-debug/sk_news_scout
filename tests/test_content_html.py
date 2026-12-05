"""Article body -> HTML for WordPress (headings, lists, titled source links)."""

from app.services.content_html import render_content_html

URL = "https://spravy.stvr.sk/2026/12/socialna-poistovna-zacala-s-vyplacanim"


def test_headings_paragraphs_and_titled_links():
    content = (
        "Lead sentence one. Lead two.\n\n## Điều gì xảy ra\nText **bold**.\n\n## Nguồn\n"
        f"- Správy STV – Seniorom začali vyplácať 13. dôchodky – {URL}\n\nẢnh: STVR"
    )
    out = render_content_html(content, {URL: "Seniorom začali vyplácať 13. dôchodky"})
    assert "##" not in out
    assert "<h2>Điều gì xảy ra</h2>" in out and "<strong>bold</strong>" in out
    assert f'<a href="{URL}" target="_blank" rel="noopener">Seniorom začali vyplácať 13. dôchodky</a>' in out
    assert f">{URL}<" not in out
    # title not repeated twice in the source line
    assert out.count("Seniorom začali vyplácať 13. dôchodky") == 1
    assert out.endswith("<p>Ảnh: STVR</p>")


def test_markdown_link_and_unknown_url_falls_back_to_site_name():
    out = render_content_html("- TASR – [Titulok](https://www.teraz.sk/a/b)\n\nNguồn: https://www.minv.sk/?x=1.")
    assert '<a href="https://www.teraz.sk/a/b" target="_blank" rel="noopener">Titulok</a>' in out
    assert '>minv.sk</a>.' in out
    assert "<ul><li>" in out


def test_html_is_escaped():
    assert "&lt;script&gt;" in render_content_html("<script>alert(1)</script>")
