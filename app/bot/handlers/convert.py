import logging

from aiogram.types import CallbackQuery, FSInputFile, InaccessibleMessage, Message

from app.bot.concurrency import ConcurrencyTracker
from app.bot.ui import build_output_format_keyboard, parse_callback_data
from app.converters import registry
from app.converters.base import Source
from app.util.errors import (
    BlockedUrl,
    ConversionError,
    FetchFailed,
    InvalidUrl,
    NoContentExtracted,
    ResponseTooLarge,
    UnsupportedConversion,
    UploadFailed,
)

logger = logging.getLogger(__name__)

# user_id -> pending URL awaiting output-format selection.
# Keyed as (user_id,) for test-friendly patching.
_pending_urls: dict[tuple[int], str] = {}


async def handle_message(message: Message, *, concurrency: ConcurrencyTracker) -> None:
    """Entry point for all non-command text messages."""
    if message.from_user is None or not message.text:
        return

    user_id = message.from_user.id
    text = message.text.strip()

    kind = registry.detect_input_kind_from_text(text)
    if kind is None:
        return

    if concurrency.is_active(user_id):
        await message.answer("Already converting — please wait until the current job finishes.")
        return

    options = registry.outputs_for(kind)
    if not options:
        await message.answer("No converters are available for this input type right now.")
        return

    _pending_urls[(user_id,)] = text
    kb = build_output_format_keyboard(
        input_kind=kind,
        options=[(c.output_format, c.display_name) for c in options],
    )
    await message.answer("Choose output format:", reply_markup=kb)


async def handle_callback(callback: CallbackQuery, *, concurrency: ConcurrencyTracker) -> None:
    """Output-format button tap — runs the converter and uploads the artifact."""
    if callback.from_user is None or callback.data is None or callback.message is None:
        await callback.answer()
        return

    user_id = callback.from_user.id
    parsed = parse_callback_data(callback.data)
    if parsed is None:
        await callback.answer()
        return
    input_kind, output_format = parsed

    url = _pending_urls.pop((user_id,), None)
    if url is None:
        await callback.answer("This request expired — please send the URL again.", show_alert=True)
        return

    if not concurrency.begin(user_id):
        await callback.answer("Already converting — please wait.", show_alert=True)
        return

    try:
        await callback.answer()
        progress = callback.message
        if isinstance(progress, InaccessibleMessage):
            logger.warning("Callback message is inaccessible; dropping")
            return
        await progress.edit_text("Converting…")

        try:
            converter = registry.get(input_kind, output_format)
        except UnsupportedConversion:
            await progress.edit_text("That conversion isn't supported.")
            return

        try:
            result = await converter.convert(Source(url=url))
        except ConversionError as e:
            await progress.edit_text(_user_message_for(e))
            return
        except Exception:
            logger.exception("Unexpected error converting user_id=%s url=%s", user_id, url)
            await progress.edit_text("Something went wrong. The error has been logged.")
            return

        try:
            await progress.edit_text("Done. Uploading…")
            await progress.answer_document(
                document=FSInputFile(str(result.artifact_path), filename=result.suggested_name),
            )
        except Exception as e:
            logger.exception("Upload failed for user_id=%s", user_id)
            await progress.edit_text(_user_message_for(UploadFailed(str(e))))
    finally:
        concurrency.end(user_id)


def _user_message_for(exc: Exception) -> str:
    if isinstance(exc, InvalidUrl):
        return "That doesn't look like a valid http(s) URL."
    if isinstance(exc, BlockedUrl):
        return "That URL resolves to a non-public address and was blocked."
    if isinstance(exc, FetchFailed):
        if exc.kind == "dns":
            return "Couldn't resolve the domain. Is the URL correct?"
        if exc.kind == "timeout":
            return "The page took too long to respond (>15s). Try a different URL."
        if exc.kind == "network":
            return "Network error while fetching the page. Try again."
        if exc.kind == "http":
            if exc.status == 404:
                return "The page returned 404 — check the URL."
            if exc.status and exc.status >= 500:
                return f"The server returned {exc.status}. Try again later."
            return f"Couldn't fetch the page (HTTP {exc.status})."
        return "Couldn't fetch the page."
    if isinstance(exc, ResponseTooLarge):
        return "Page is too large (>10MB). Can't process."
    if isinstance(exc, NoContentExtracted):
        return ("Couldn't extract main content from this page. It might be JS-heavy "
                "or a non-article URL. (Rendered-page support is planned.)")
    if isinstance(exc, UploadFailed):
        return "Couldn't deliver the file to Telegram. Please try again."
    return "Something went wrong. The error has been logged."
