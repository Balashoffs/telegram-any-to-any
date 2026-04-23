from pathlib import Path

import pytest

from app.bot.concurrency import ConcurrencyTracker
from app.bot.dispatcher import build_dispatcher
from app.config import Settings
from app.storage.db import Database


@pytest.fixture
async def wired(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "fake:token")
    monkeypatch.setenv("ADMIN_USER_ID", "100")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "b.db"))
    db = Database(str(tmp_path / "b.db"))
    await db.connect()
    await db.migrate()
    settings = Settings()
    tracker = ConcurrencyTracker()
    dp = build_dispatcher(db=db, settings=settings, concurrency=tracker)
    try:
        yield dp
    finally:
        await db.close()


def test_dispatcher_has_message_and_callback_handlers(wired) -> None:
    """Smoke test — build_dispatcher wires at least one of each."""
    assert wired.message.handlers, "expected at least one message handler"
    assert wired.callback_query.handlers, "expected at least one callback handler"
