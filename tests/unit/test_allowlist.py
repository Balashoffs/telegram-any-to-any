from pathlib import Path

import pytest

from app.storage import allowlist
from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "a.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


async def test_add_and_contains(db: Database) -> None:
    assert await allowlist.contains(db, 42) is False
    await allowlist.add(db, user_id=42, added_by=1, now_iso="2026-04-23T12:00:00Z")
    assert await allowlist.contains(db, 42) is True


async def test_add_is_idempotent(db: Database) -> None:
    await allowlist.add(db, user_id=42, added_by=1, now_iso="x")
    await allowlist.add(db, user_id=42, added_by=1, now_iso="y")
    assert await allowlist.contains(db, 42) is True


async def test_remove_returns_true_when_present(db: Database) -> None:
    await allowlist.add(db, user_id=42, added_by=1, now_iso="x")
    assert await allowlist.remove(db, 42) is True
    assert await allowlist.contains(db, 42) is False


async def test_remove_returns_false_when_absent(db: Database) -> None:
    assert await allowlist.remove(db, 99) is False


async def test_list_all_returns_sorted_entries(db: Database) -> None:
    await allowlist.add(db, user_id=2, added_by=1, now_iso="2026-04-23T10:00:00Z")
    await allowlist.add(db, user_id=1, added_by=1, now_iso="2026-04-23T11:00:00Z")
    entries = await allowlist.list_all(db)
    assert [e["user_id"] for e in entries] == [1, 2]
    assert entries[0]["added_at_utc"] == "2026-04-23T11:00:00Z"
