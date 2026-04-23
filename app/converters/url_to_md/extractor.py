import hashlib
from collections.abc import Awaitable, Callable
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura
from bs4 import BeautifulSoup

from app.converters.url_to_md.writer import ExtractedPage
from app.util.errors import FetchFailed, NoContentExtracted, ResponseTooLarge

SsrfValidator = Callable[[str], Awaitable[None]]

_IMAGE_EXT_BY_CT = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/svg+xml": "svg",
}


async def fetch_and_extract(
    url: str,
    *,
    max_html_bytes: int,
    max_image_bytes: int,
    max_images: int,
    max_zip_bytes: int,
    fetch_timeout: int,
    ssrf_validator: SsrfValidator,
) -> ExtractedPage:
    """Fetch URL, extract main content, download images, rewrite srcs. Returns ExtractedPage.

    Raises one of: FetchFailed, ResponseTooLarge, NoContentExtracted.
    """
    html = await _fetch_html(url, max_html_bytes, fetch_timeout, ssrf_validator)

    extracted = trafilatura.extract(
        html, output_format="html", with_metadata=True,
        include_images=True, include_links=True,
    )
    if not extracted:
        raise NoContentExtracted(f"trafilatura returned empty for {url!r}")

    metadata = trafilatura.extract_metadata(html)
    title = (metadata.title if metadata else None) or _fallback_title(html) or "Untitled"
    author = metadata.author if metadata else None
    published = metadata.date if metadata else None
    site_name = metadata.sitename if metadata else None

    rewritten_body, images, truncated = await _process_images(
        extracted_html=extracted,
        page_url=url,
        max_image_bytes=max_image_bytes,
        max_images=max_images,
        max_zip_bytes=max_zip_bytes,
        fetch_timeout=fetch_timeout,
        ssrf_validator=ssrf_validator,
    )

    return ExtractedPage(
        title=title, author=author, published=published, site_name=site_name,
        source_url=url, html_body=rewritten_body,
        images=images, truncated_images=truncated,
    )


async def _fetch_html(
    url: str, max_bytes: int, timeout: int, ssrf_validator: SsrfValidator
) -> str:
    """Fetch HTML with size cap, manual redirect loop (re-validating SSRF each hop)."""
    current_url = url
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        for _ in range(5):
            await ssrf_validator(current_url)
            try:
                async with client.stream("GET", current_url) as resp:
                    if 300 <= resp.status_code < 400 and "location" in resp.headers:
                        current_url = urljoin(current_url, resp.headers["location"])
                        continue
                    if resp.status_code >= 400:
                        raise FetchFailed(kind="http", status=resp.status_code)
                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in resp.aiter_bytes(chunk_size=16 * 1024):
                        total += len(chunk)
                        if total > max_bytes:
                            raise ResponseTooLarge(
                                f"response exceeded {max_bytes} bytes"
                            )
                        chunks.append(chunk)
                    return b"".join(chunks).decode(
                        resp.encoding or "utf-8", errors="replace"
                    )
            except httpx.TimeoutException as e:
                raise FetchFailed(kind="timeout") from e
            except httpx.TransportError as e:
                raise FetchFailed(kind="network") from e
        raise FetchFailed(kind="http", status=None)


async def _process_images(
    *,
    extracted_html: str,
    page_url: str,
    max_image_bytes: int,
    max_images: int,
    max_zip_bytes: int,
    fetch_timeout: int,
    ssrf_validator: SsrfValidator,
) -> tuple[str, list[tuple[str, bytes]], int]:
    soup = BeautifulSoup(extracted_html, "html.parser")
    # trafilatura v2 emits <graphic> (TEI-style) rather than <img>; accept both.
    img_tags = soup.find_all(["img", "graphic"])
    images: list[tuple[str, bytes]] = []
    total_bytes = 0
    truncated = 0

    async with httpx.AsyncClient(timeout=fetch_timeout, follow_redirects=True) as client:
        for tag in img_tags:
            # bs4 Tag.get can return list[str] for multi-valued attrs; src isn't one, but the type says otherwise.
            src_raw = tag.get("src", "")
            if not src_raw:
                continue
            src = src_raw if isinstance(src_raw, str) else " ".join(src_raw)
            absolute = urljoin(page_url, src)
            if len(images) >= max_images:
                truncated += 1
                tag.decompose()
                continue
            try:
                await ssrf_validator(absolute)
            except Exception:
                truncated += 1
                tag.decompose()
                continue
            try:
                resp = await client.get(absolute)
                resp.raise_for_status()
            except (httpx.HTTPError, httpx.TransportError):
                truncated += 1
                tag.decompose()
                continue
            if len(resp.content) > max_image_bytes:
                truncated += 1
                tag.decompose()
                continue
            if total_bytes + len(resp.content) > max_zip_bytes:
                truncated += 1
                tag.decompose()
                continue

            ext = _ext_for(resp.headers.get("content-type", ""), absolute)
            name_hash = hashlib.sha1(absolute.encode()).hexdigest()[:8]
            local_path = f"images/{name_hash}.{ext}"
            images.append((local_path, resp.content))
            total_bytes += len(resp.content)
            # Normalize to <img> so the downstream markdownify produces ![](…) syntax
            # (trafilatura v2 emits <graphic> which markdownify ignores).
            tag.name = "img"
            tag["src"] = local_path

    return str(soup), images, truncated


def _ext_for(content_type: str, url: str) -> str:
    ct = content_type.split(";")[0].strip().lower()
    if ct in _IMAGE_EXT_BY_CT:
        return _IMAGE_EXT_BY_CT[ct]
    path = urlparse(url).path
    if "." in path:
        return path.rsplit(".", 1)[-1].lower()[:5] or "bin"
    return "bin"


def _fallback_title(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    return None
