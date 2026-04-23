import zipfile
from pathlib import Path

import pytest

from app.converters.url_to_md.writer import (
    ExtractedPage,
    build_markdown,
    make_slug,
    package_zip,
)


def test_make_slug_converts_title_to_filename_friendly() -> None:
    assert make_slug("Hello, World!") == "hello-world"
    assert make_slug("  Spaces   everywhere  ") == "spaces-everywhere"
    assert make_slug("Привет мир") != ""


def test_make_slug_truncates_long_titles() -> None:
    slug = make_slug("a" * 200, max_len=40)
    assert len(slug) <= 40


def test_make_slug_falls_back_when_empty() -> None:
    assert make_slug("") == "page"
    assert make_slug("!!!") == "page"


def test_build_markdown_emits_all_front_matter_fields() -> None:
    page = ExtractedPage(
        title="Example Title",
        author="Jane Doe",
        published="2025-11-14",
        site_name="Example Blog",
        source_url="https://example.com/a",
        html_body="<p>Hello</p>",
        images=[],
        truncated_images=0,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    assert md.startswith("---\n")
    assert 'title: "Example Title"' in md
    assert 'source: "https://example.com/a"' in md
    assert 'author: "Jane Doe"' in md
    assert 'published: "2025-11-14"' in md
    assert 'saved: "2026-04-23"' in md
    assert 'site_name: "Example Blog"' in md
    assert "\n---\n" in md
    assert "# Example Title" in md
    assert "Hello" in md


def test_build_markdown_omits_missing_optional_fields() -> None:
    page = ExtractedPage(
        title="T",
        author=None,
        published=None,
        site_name=None,
        source_url="https://x/y",
        html_body="<p>body</p>",
        images=[],
        truncated_images=0,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    assert "author:" not in md
    assert "published:" not in md
    assert "site_name:" not in md


def test_build_markdown_notes_truncated_images() -> None:
    page = ExtractedPage(
        title="T", author=None, published=None, site_name=None,
        source_url="https://x", html_body="<p>body</p>",
        images=[], truncated_images=5,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    assert "<!-- 5 additional images skipped" in md


def test_build_markdown_escapes_double_quotes_in_front_matter() -> None:
    page = ExtractedPage(
        title='She said "hi"',
        author=None, published=None, site_name=None,
        source_url="https://x", html_body="<p>b</p>",
        images=[], truncated_images=0,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    assert r'title: "She said \"hi\""' in md


def test_package_zip_contains_md_and_images(tmp_path: Path) -> None:
    page = ExtractedPage(
        title="My Article", author=None, published=None, site_name=None,
        source_url="https://x", html_body="<p>b</p>",
        images=[("images/abc1234.png", b"\x89PNG\r\n\x1a\n")],
        truncated_images=0,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    zip_path = package_zip(page, md_content=md, out_dir=tmp_path)

    assert zip_path.exists()
    assert zip_path.suffix == ".zip"
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        assert "my-article.md" in names
        assert "images/abc1234.png" in names
        assert zf.read("my-article.md").decode() == md
        assert zf.read("images/abc1234.png") == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("title,expected_prefix", [
    ("Title / with slashes", "title-with-slashes"),
    ("dots.in.title", "dots-in-title"),
])
def test_slug_handles_special_chars(title: str, expected_prefix: str) -> None:
    assert make_slug(title).startswith(expected_prefix)
