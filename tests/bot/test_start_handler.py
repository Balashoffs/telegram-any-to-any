from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.bot.handlers.start import handle_help, handle_start


async def test_start_greets_and_shows_user_id() -> None:
    msg = SimpleNamespace(
        from_user=SimpleNamespace(id=42, first_name="Alice"),
        answer=AsyncMock(),
    )
    await handle_start(msg)
    msg.answer.assert_awaited_once()
    reply = msg.answer.await_args.args[0]
    assert "42" in reply
    assert "Alice" in reply or "hi" in reply.lower() or "welcome" in reply.lower()


async def test_help_lists_usage() -> None:
    msg = SimpleNamespace(answer=AsyncMock())
    await handle_help(msg)
    msg.answer.assert_awaited_once()
    reply = msg.answer.await_args.args[0]
    assert "url" in reply.lower()
