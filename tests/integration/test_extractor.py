from pathlib import Path

import httpx
import pytest
import respx

from app.converters.url_to_md.extractor import fetch_and_extract
from app.util.errors import (
    FetchFailed,
    NoContentExtracted,
    ResponseTooLarge,
)

FIXTURES = Path(__file__).parent / "fixtures"


async def _noop_ssrf(url: str) -> None:
    return None


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@respx.mock
async def test_fetch_and_extract_simple_article() -> None:
    respx.get("https://example.test/a").mock(
        return_value=httpx.Response(200, text=_read("simple-article.html"),
                                    headers={"content-type": "text/html"})
    )
    page = await fetch_and_extract(
        "https://example.test/a",
        max_html_bytes=1_000_000, max_image_bytes=1_000_000,
        max_images=10, max_zip_bytes=10_000_000,
        fetch_timeout=15, ssrf_validator=_noop_ssrf,
    )
    assert page.title == "Simple Article"
    assert page.author == "Alice Example"
    assert page.published == "2025-11-14"
    assert page.site_name == "Example Blog"
    assert page.source_url == "https://example.test/a"
    assert "SHOULD NOT APPEAR" not in page.html_body
    assert "simple article" in page.html_body.lower()
    assert page.images == []


@respx.mock
async def test_fetch_and_extract_downloads_and_rewrites_images() -> None:
    respx.get("https://example.test/x").mock(
        return_value=httpx.Response(200, text=_read("article-with-images.html"),
                                    headers={"content-type": "text/html"})
    )
    respx.get("https://img.example.test/a.png").mock(
        return_value=httpx.Response(200, content=b"\x89PNG-A-DATA",
                                    headers={"content-type": "image/png"})
    )
    respx.get("https://img.example.test/b.jpg").mock(
        return_value=httpx.Response(200, content=b"JPEG-B-DATA",
                                    headers={"content-type": "image/jpeg"})
    )
    page = await fetch_and_extract(
        "https://example.test/x",
        max_html_bytes=1_000_000, max_image_bytes=1_000_000,
        max_images=10, max_zip_bytes=10_000_000,
        fetch_timeout=15, ssrf_validator=_noop_ssrf,
    )
    assert len(page.images) == 2
    local_paths = {p for p, _ in page.images}
    for path in local_paths:
        assert path.startswith("images/")
        assert path.endswith(".png") or path.endswith(".jpg")
        assert path in page.html_body
    assert page.truncated_images == 0


@respx.mock
async def test_image_cap_triggers_truncated_images() -> None:
    respx.get("https://example.test/x").mock(
        return_value=httpx.Response(200, text=_read("article-with-images.html"),
                                    headers={"content-type": "text/html"})
    )
    respx.get("https://img.example.test/a.png").mock(
        return_value=httpx.Response(200, content=b"\x89PNG", headers={"content-type": "image/png"})
    )
    respx.get("https://img.example.test/b.jpg").mock(
        return_value=httpx.Response(200, content=b"JPEG", headers={"content-type": "image/jpeg"})
    )
    page = await fetch_and_extract(
        "https://example.test/x",
        max_html_bytes=1_000_000, max_image_bytes=1_000_000,
        max_images=1, max_zip_bytes=10_000_000,
        fetch_timeout=15, ssrf_validator=_noop_ssrf,
    )
    assert len(page.images) == 1
    assert page.truncated_images == 1


@respx.mock
async def test_404_raises_fetch_failed_http() -> None:
    respx.get("https://example.test/404").mock(return_value=httpx.Response(404))
    with pytest.raises(FetchFailed) as exc:
        await fetch_and_extract(
            "https://example.test/404",
            max_html_bytes=1_000_000, max_image_bytes=1_000_000,
            max_images=10, max_zip_bytes=10_000_000,
            fetch_timeout=15, ssrf_validator=_noop_ssrf,
        )
    assert exc.value.kind == "http"
    assert exc.value.status == 404


@respx.mock
async def test_timeout_raises_fetch_failed_timeout() -> None:
    respx.get("https://example.test/slow").mock(side_effect=httpx.ReadTimeout("too slow"))
    with pytest.raises(FetchFailed) as exc:
        await fetch_and_extract(
            "https://example.test/slow",
            max_html_bytes=1_000_000, max_image_bytes=1_000_000,
            max_images=10, max_zip_bytes=10_000_000,
            fetch_timeout=15, ssrf_validator=_noop_ssrf,
        )
    assert exc.value.kind == "timeout"


@respx.mock
async def test_response_too_large_raises() -> None:
    oversized = "<html><body>" + "x" * 2_000 + "</body></html>"
    respx.get("https://example.test/big").mock(
        return_value=httpx.Response(200, text=oversized, headers={"content-type": "text/html"})
    )
    with pytest.raises(ResponseTooLarge):
        await fetch_and_extract(
            "https://example.test/big",
            max_html_bytes=1_000, max_image_bytes=1_000_000,
            max_images=10, max_zip_bytes=10_000_000,
            fetch_timeout=15, ssrf_validator=_noop_ssrf,
        )


@respx.mock
async def test_empty_body_raises_no_content_extracted() -> None:
    respx.get("https://example.test/spa").mock(
        return_value=httpx.Response(200, text=_read("empty-body.html"),
                                    headers={"content-type": "text/html"})
    )
    with pytest.raises(NoContentExtracted):
        await fetch_and_extract(
            "https://example.test/spa",
            max_html_bytes=1_000_000, max_image_bytes=1_000_000,
            max_images=10, max_zip_bytes=10_000_000,
            fetch_timeout=15, ssrf_validator=_noop_ssrf,
        )
