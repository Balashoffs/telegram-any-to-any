import zipfile
from pathlib import Path
from unittest.mock import patch

import httpx
import respx

from app.converters.base import Source
from app.converters.url_to_md import UrlToMdConverter


async def _noop_ssrf(url: str) -> None:
    return None


@respx.mock
async def test_converter_happy_path_produces_zip(tmp_path: Path) -> None:
    respx.get("https://example.test/a").mock(
        return_value=httpx.Response(200, text="""
<html><head><title>Test Post</title></head><body>
<article>
<h1>Test Post</h1>
<p>Paragraph with enough content so trafilatura treats this as the main content of the article we are testing today and keeps it.</p>
<p>Second paragraph for good measure to keep the extractor happy and confident this page has real article content to extract.</p>
</article>
</body></html>
""", headers={"content-type": "text/html"})
    )
    converter = UrlToMdConverter()
    with patch("app.converters.url_to_md.validate_url", _noop_ssrf), \
         patch("app.converters.url_to_md._temp_root", return_value=tmp_path):
        result = await converter.convert(Source(url="https://example.test/a"))

    assert result.mime_type == "application/zip"
    assert result.artifact_path.exists()
    assert result.suggested_name.endswith(".zip")

    with zipfile.ZipFile(result.artifact_path) as zf:
        md_name = next(n for n in zf.namelist() if n.endswith(".md"))
        md = zf.read(md_name).decode()
        assert 'title: "Test Post"' in md
        assert 'source: "https://example.test/a"' in md
        assert "# Test Post" in md


def test_converter_is_registered() -> None:
    from app.converters.registry import get
    c = get("url", "md")
    assert c.input_kind == "url"
    assert c.output_format == "md"
    assert c.display_name == "Markdown (.md)"
