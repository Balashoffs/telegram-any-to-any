from app.storage.db import Database


async def get_usage(db: Database, *, user_id: int, day_utc: str) -> int:
    row = await db.fetch_one(
        "SELECT count FROM quota_usage WHERE user_id = ? AND day_utc = ?",
        user_id, day_utc,
    )
    return int(row["count"]) if row is not None else 0


async def increment(db: Database, *, user_id: int, day_utc: str) -> None:
    """Atomically bump the counter for (user_id, day_utc) by 1."""
    await db.execute(
        """
        INSERT INTO quota_usage (user_id, day_utc, count)
        VALUES (?, ?, 1)
        ON CONFLICT(user_id, day_utc) DO UPDATE SET count = count + 1
        """,
        user_id, day_utc,
    )


async def prune_old(db: Database, *, cutoff_day_utc: str) -> int:
    """Delete rows strictly older than cutoff_day_utc. Returns deleted row count."""
    before = await db.fetch_one(
        "SELECT COUNT(*) AS n FROM quota_usage WHERE day_utc < ?", cutoff_day_utc
    )
    await db.execute("DELETE FROM quota_usage WHERE day_utc < ?", cutoff_day_utc)
    return int(before["n"]) if before else 0
