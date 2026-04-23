from pathlib import Path

import pytest

from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "test.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


async def test_migrate_creates_allowlist_table(db: Database) -> None:
    row = await db.fetch_one(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='allowlist'"
    )
    assert row is not None


async def test_migrate_creates_quota_usage_table(db: Database) -> None:
    row = await db.fetch_one(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='quota_usage'"
    )
    assert row is not None


async def test_migrate_is_idempotent(db: Database) -> None:
    await db.migrate()
    await db.migrate()


async def test_execute_insert_and_fetch(db: Database) -> None:
    await db.execute(
        "INSERT INTO allowlist (user_id, added_by, added_at_utc) VALUES (?, ?, ?)",
        42, 1, "2026-04-23T00:00:00Z",
    )
    row = await db.fetch_one("SELECT user_id, added_by FROM allowlist WHERE user_id = ?", 42)
    assert row is not None
    assert row["user_id"] == 42
    assert row["added_by"] == 1


async def test_fetch_all_returns_list(db: Database) -> None:
    await db.execute(
        "INSERT INTO allowlist (user_id, added_by, added_at_utc) VALUES (?, ?, ?)", 1, 0, "x"
    )
    await db.execute(
        "INSERT INTO allowlist (user_id, added_by, added_at_utc) VALUES (?, ?, ?)", 2, 0, "x"
    )
    rows = await db.fetch_all("SELECT user_id FROM allowlist ORDER BY user_id")
    assert [r["user_id"] for r in rows] == [1, 2]
