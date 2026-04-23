from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.bot.handlers.admin import handle_allow, handle_allowed, handle_revoke, handle_stats
from app.storage import allowlist, quota
from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "adm.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


def _msg(user_id: int, text: str) -> SimpleNamespace:
    return SimpleNamespace(
        from_user=SimpleNamespace(id=user_id),
        text=text,
        answer=AsyncMock(),
    )


async def test_non_admin_allow_is_silent(db) -> None:
    msg = _msg(user_id=50, text="/allow 42")
    await handle_allow(msg, db=db, admin_user_id=100)
    msg.answer.assert_not_awaited()
    assert await allowlist.contains(db, 42) is False


async def test_admin_allow_adds_user(db) -> None:
    now = lambda: datetime(2026, 4, 23, 12, 0, tzinfo=timezone.utc)
    msg = _msg(user_id=100, text="/allow 42")
    await handle_allow(msg, db=db, admin_user_id=100, now=now)
    assert await allowlist.contains(db, 42) is True
    msg.answer.assert_awaited_once()
    assert "42" in msg.answer.await_args.args[0]


async def test_admin_allow_rejects_bad_syntax(db) -> None:
    msg = _msg(user_id=100, text="/allow not-a-number")
    await handle_allow(msg, db=db, admin_user_id=100)
    msg.answer.assert_awaited_once()
    assert "usage" in msg.answer.await_args.args[0].lower()


async def test_admin_revoke_removes_user(db) -> None:
    await allowlist.add(db, user_id=42, added_by=100, now_iso="x")
    msg = _msg(user_id=100, text="/revoke 42")
    await handle_revoke(msg, db=db, admin_user_id=100)
    assert await allowlist.contains(db, 42) is False
    reply = msg.answer.await_args.args[0]
    assert "42" in reply or "removed" in reply.lower()


async def test_admin_revoke_not_on_list(db) -> None:
    msg = _msg(user_id=100, text="/revoke 99")
    await handle_revoke(msg, db=db, admin_user_id=100)
    assert "not" in msg.answer.await_args.args[0].lower()


async def test_admin_allowed_lists_users(db) -> None:
    await allowlist.add(db, user_id=10, added_by=100, now_iso="2026-04-23T10:00:00Z")
    await allowlist.add(db, user_id=20, added_by=100, now_iso="2026-04-23T11:00:00Z")
    msg = _msg(user_id=100, text="/allowed")
    await handle_allowed(msg, db=db, admin_user_id=100)
    reply = msg.answer.await_args.args[0]
    assert "10" in reply and "20" in reply


async def test_admin_allowed_empty_list(db) -> None:
    msg = _msg(user_id=100, text="/allowed")
    await handle_allowed(msg, db=db, admin_user_id=100)
    reply = msg.answer.await_args.args[0].lower()
    assert "no" in reply or "empty" in reply


async def test_admin_stats_shows_today(db) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    await quota.increment(db, user_id=2, day_utc="2026-04-23")
    await allowlist.add(db, user_id=99, added_by=100, now_iso="x")
    now = lambda: datetime(2026, 4, 23, 12, 0, tzinfo=timezone.utc)
    msg = _msg(user_id=100, text="/stats")
    await handle_stats(msg, db=db, admin_user_id=100, now=now)
    reply = msg.answer.await_args.args[0]
    assert "3" in reply
    assert "2" in reply
    assert "1" in reply
    assert "2026-04-23" in reply
