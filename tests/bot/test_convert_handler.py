from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.bot.concurrency import ConcurrencyTracker
from app.bot.handlers.convert import handle_callback, handle_message
from app.converters.base import ConversionResult, Source
from app.converters.registry import register
from app.util.errors import (
    BlockedUrl,
    FetchFailed,
    InvalidUrl,
    NoContentExtracted,
    ResponseTooLarge,
)


@pytest.fixture(autouse=True)
def _clean():
    """Save-and-restore the registry and pending-URL state around each test."""
    from app.bot.handlers.convert import _pending_urls
    from app.converters.registry import _CONVERTERS as C
    from app.converters.registry import FILE_EXT_TO_KIND as F
    saved_c, saved_f, saved_p = dict(C), dict(F), dict(_pending_urls)
    C.clear(); F.clear(); _pending_urls.clear()
    yield
    C.clear(); F.clear(); _pending_urls.clear()
    C.update(saved_c); F.update(saved_f); _pending_urls.update(saved_p)


class _FakeConverter:
    input_kind = "url"
    output_format = "md"
    display_name = "Markdown (.md)"

    def __init__(self, result: ConversionResult | Exception) -> None:
        self._result = result

    async def convert(self, source: Source) -> ConversionResult:
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _msg(text: str = "https://example.com/x") -> MagicMock:
    m = MagicMock()
    m.text = text
    m.from_user = SimpleNamespace(id=1)
    m.answer = AsyncMock()
    m.answer_document = AsyncMock()
    m.chat = SimpleNamespace(id=99)
    return m


async def test_non_url_message_is_ignored() -> None:
    msg = _msg(text="hello world")
    concurrency = ConcurrencyTracker()
    await handle_message(msg, concurrency=concurrency)
    msg.answer.assert_not_awaited()


async def test_url_message_replies_with_output_format_keyboard() -> None:
    register(_FakeConverter(ConversionResult(Path("/tmp/x"), "x.zip", "application/zip")))
    msg = _msg(text="https://example.com/x")
    concurrency = ConcurrencyTracker()
    await handle_message(msg, concurrency=concurrency)
    msg.answer.assert_awaited_once()
    kwargs = msg.answer.await_args.kwargs
    assert "reply_markup" in kwargs
    kb = kwargs["reply_markup"]
    labels = [b.text for r in kb.inline_keyboard for b in r]
    assert "Markdown (.md)" in labels


async def test_concurrent_message_from_same_user_is_rejected() -> None:
    register(_FakeConverter(ConversionResult(Path("/tmp/x"), "x.zip", "application/zip")))
    msg = _msg()
    concurrency = ConcurrencyTracker()
    concurrency.begin(1)
    await handle_message(msg, concurrency=concurrency)
    reply = msg.answer.await_args.args[0]
    assert "already converting" in reply.lower()


async def test_callback_runs_converter_and_uploads(tmp_path: Path) -> None:
    zip_path = tmp_path / "result.zip"
    zip_path.write_bytes(b"PK\x03\x04")
    register(_FakeConverter(ConversionResult(zip_path, "result.zip", "application/zip")))

    cb = MagicMock()
    cb.data = "conv:url:md"
    cb.from_user = SimpleNamespace(id=1)
    cb.message = MagicMock()
    cb.message.answer_document = AsyncMock()
    cb.message.edit_text = AsyncMock()
    cb.answer = AsyncMock()
    cb.bot = MagicMock()

    from app.bot.handlers.convert import _pending_urls
    _pending_urls[(cb.from_user.id,)] = "https://example.com/x"

    with patch("app.bot.handlers.convert.FSInputFile", return_value="FSFILE"):
        await handle_callback(cb, concurrency=ConcurrencyTracker())

    cb.message.edit_text.assert_awaited()
    cb.message.answer_document.assert_awaited_once()


@pytest.mark.parametrize("exc,phrase", [
    (InvalidUrl("bad"), "valid http"),
    (BlockedUrl("blocked"), "non-public"),
    (FetchFailed(kind="dns"), "resolve"),
    (FetchFailed(kind="timeout"), "too long"),
    (FetchFailed(kind="http", status=404), "404"),
    (FetchFailed(kind="http", status=502), "502"),
    (ResponseTooLarge("too big"), "too large"),
    (NoContentExtracted("empty"), "extract"),
])
async def test_callback_maps_errors_to_user_messages(exc: Exception, phrase: str) -> None:
    register(_FakeConverter(exc))

    cb = MagicMock()
    cb.data = "conv:url:md"
    cb.from_user = SimpleNamespace(id=1)
    cb.message = MagicMock()
    cb.message.answer_document = AsyncMock()
    cb.message.edit_text = AsyncMock()
    cb.answer = AsyncMock()

    from app.bot.handlers.convert import _pending_urls
    _pending_urls[(cb.from_user.id,)] = "https://example.com/x"

    await handle_callback(cb, concurrency=ConcurrencyTracker())

    calls = [c.args[0].lower() for c in cb.message.edit_text.await_args_list]
    assert any(phrase.lower() in txt for txt in calls), f"Expected {phrase!r} in messages, got {calls}"
