from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.bot.concurrency import ConcurrencyTracker
from app.bot.middleware.access import AccessMiddleware
from app.storage import allowlist
from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "m.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


def _event(user_id: int, *, text: str | None = "hi") -> SimpleNamespace:
    msg = SimpleNamespace(
        from_user=SimpleNamespace(id=user_id),
        text=text,
        answer=AsyncMock(),
    )
    return msg


@pytest.fixture
def concurrency() -> ConcurrencyTracker:
    return ConcurrencyTracker()


async def test_admin_passes_without_quota_check(db, concurrency) -> None:
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock(return_value="ok")
    event = _event(100)
    result = await mw(handler, event, {})
    assert result == "ok"
    handler.assert_awaited_once()
    event.answer.assert_not_awaited()


async def test_allowlisted_passes(db, concurrency) -> None:
    await allowlist.add(db, user_id=50, added_by=100, now_iso="x")
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock(return_value="ok")
    result = await mw(handler, _event(50), {})
    assert result == "ok"


async def test_public_user_under_quota_passes_and_increments(db, concurrency) -> None:
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock(return_value="ok")
    await mw(handler, _event(50), {})
    await mw(handler, _event(50), {})
    from app.storage import quota
    assert await quota.get_usage(db, user_id=50, day_utc="2026-04-23") == 2


async def test_public_user_at_quota_is_rejected(db, concurrency) -> None:
    from app.storage import quota
    for _ in range(5):
        await quota.increment(db, user_id=50, day_utc="2026-04-23")
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock()
    event = _event(50)
    result = await mw(handler, event, {})
    assert result is None
    handler.assert_not_awaited()
    event.answer.assert_awaited_once()
    assert "daily limit" in event.answer.await_args.args[0].lower()


async def test_help_and_start_bypass_middleware(db, concurrency) -> None:
    from app.storage import quota
    for _ in range(5):
        await quota.increment(db, user_id=50, day_utc="2026-04-23")
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock(return_value="ok")
    for cmd in ("/start", "/help"):
        event = _event(50, text=cmd)
        result = await mw(handler, event, {})
        assert result == "ok"
