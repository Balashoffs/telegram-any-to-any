from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.converters.base import Converter, ConversionResult, Source
from app.converters.registry import register
from app.converters.url_to_md.extractor import fetch_and_extract
from app.converters.url_to_md.writer import build_markdown, make_slug, package_zip
from app.util.errors import ConversionError
from app.util.ssrf import validate_url


def _temp_root() -> Path:
    """Where conversion artefacts land. Patched in tests to redirect to tmp_path."""
    return Path(Settings().temp_dir)


class UrlToMdConverter(Converter):
    input_kind = "url"
    output_format = "md"
    display_name = "Markdown (.md)"

    async def convert(self, source: Source) -> ConversionResult:
        if source.url is None:
            raise ConversionError("UrlToMdConverter requires source.url")

        settings = Settings()
        page = await fetch_and_extract(
            source.url,
            max_html_bytes=settings.max_html_bytes,
            max_image_bytes=settings.max_image_bytes,
            max_images=settings.max_images_per_page,
            max_zip_bytes=settings.max_zip_bytes,
            fetch_timeout=settings.fetch_timeout_seconds,
            ssrf_validator=validate_url,
        )

        saved_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        md = build_markdown(page, saved_date=saved_date)

        out_dir = _temp_root() / f"conv-{saved_date}"
        zip_path = package_zip(page, md_content=md, out_dir=out_dir)

        slug = make_slug(page.title)
        return ConversionResult(
            artifact_path=zip_path,
            suggested_name=f"{slug}.zip",
            mime_type="application/zip",
        )


register(UrlToMdConverter())
