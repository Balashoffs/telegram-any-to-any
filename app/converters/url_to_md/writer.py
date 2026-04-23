import zipfile
from dataclasses import dataclass
from pathlib import Path

from markdownify import markdownify
from slugify import slugify


@dataclass(frozen=True)
class ExtractedPage:
    """Intermediate representation between the extractor and writer.

    `html_body` must already have image srcs rewritten to zip-local paths
    (e.g., 'images/abc1234.png'); the writer does not rewrite URLs.
    """
    title: str
    author: str | None
    published: str | None
    site_name: str | None
    source_url: str
    html_body: str
    images: list[tuple[str, bytes]]
    truncated_images: int


def make_slug(title: str, max_len: int = 80) -> str:
    """Produce a filename-safe slug. Falls back to 'page' when the title is empty
    or becomes empty after slugification."""
    slug = slugify(title or "", max_length=max_len, word_boundary=True)
    return slug or "page"


def build_markdown(page: ExtractedPage, *, saved_date: str) -> str:
    """Assemble YAML front-matter + H1 title + body."""
    fm_lines: list[str] = ["---"]
    fm_lines.append(f'title: {_yaml_str(page.title)}')
    fm_lines.append(f'source: {_yaml_str(page.source_url)}')
    if page.author:
        fm_lines.append(f'author: {_yaml_str(page.author)}')
    if page.published:
        fm_lines.append(f'published: {_yaml_str(page.published)}')
    if page.site_name:
        fm_lines.append(f'site_name: {_yaml_str(page.site_name)}')
    fm_lines.append(f'saved: {_yaml_str(saved_date)}')
    fm_lines.append("---")

    body_md = markdownify(page.html_body, heading_style="ATX").strip()

    sections: list[str] = ["\n".join(fm_lines), "", f"# {page.title}", "", body_md]
    if page.truncated_images > 0:
        sections.extend([
            "",
            f"<!-- {page.truncated_images} additional images skipped (size limit) -->",
        ])
    return "\n".join(sections) + "\n"


def package_zip(page: ExtractedPage, *, md_content: str, out_dir: Path) -> Path:
    """Write a zip file containing the .md at root + images/ folder. Returns its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = make_slug(page.title)
    zip_path = out_dir / f"{slug}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{slug}.md", md_content)
        for local_path, content in page.images:
            zf.writestr(local_path, content)
    return zip_path


def _yaml_str(value: str) -> str:
    """Quote a string for a single-line YAML scalar, escaping embedded quotes."""
    escaped = value.replace("\\", "\\\\").replace('"', r'\"')
    return f'"{escaped}"'
