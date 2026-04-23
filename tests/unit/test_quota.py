from pathlib import Path

import pytest

from app.storage import quota
from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "q.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


async def test_get_usage_returns_zero_when_no_row(db: Database) -> None:
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 0


async def test_increment_creates_row_with_count_one(db: Database) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 1


async def test_increment_bumps_existing_count(db: Database) -> None:
    for _ in range(3):
        await quota.increment(db, user_id=1, day_utc="2026-04-23")
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 3


async def test_per_day_isolation(db: Database) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-22")
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-22") == 1
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 1


async def test_per_user_isolation(db: Database) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    await quota.increment(db, user_id=2, day_utc="2026-04-23")
    await quota.increment(db, user_id=2, day_utc="2026-04-23")
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 1
    assert await quota.get_usage(db, user_id=2, day_utc="2026-04-23") == 2


async def test_prune_deletes_old_rows(db: Database) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-10")
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    deleted = await quota.prune_old(db, cutoff_day_utc="2026-04-16")
    assert deleted == 1
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-10") == 0
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 1
