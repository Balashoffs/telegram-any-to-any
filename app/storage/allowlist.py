from typing import Any

from app.storage.db import Database


async def add(db: Database, *, user_id: int, added_by: int, now_iso: str) -> None:
    """Add a user to the allowlist. Idempotent — re-adding is a no-op."""
    await db.execute(
        """
        INSERT INTO allowlist (user_id, added_by, added_at_utc)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO NOTHING
        """,
        user_id, added_by, now_iso,
    )


async def remove(db: Database, user_id: int) -> bool:
    """Remove a user. Returns True if a row was deleted, False if absent."""
    row = await db.fetch_one(
        "SELECT 1 AS present FROM allowlist WHERE user_id = ?", user_id
    )
    if row is None:
        return False
    await db.execute("DELETE FROM allowlist WHERE user_id = ?", user_id)
    return True


async def contains(db: Database, user_id: int) -> bool:
    row = await db.fetch_one(
        "SELECT 1 AS present FROM allowlist WHERE user_id = ?", user_id
    )
    return row is not None


async def list_all(db: Database) -> list[dict[str, Any]]:
    """All allowlisted users, ordered by user_id asc."""
    return await db.fetch_all(
        "SELECT user_id, added_by, added_at_utc FROM allowlist ORDER BY user_id ASC"
    )
