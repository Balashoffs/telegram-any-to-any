from pathlib import Path
from typing import Any

import aiosqlite

_SCHEMA: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS allowlist (
        user_id      INTEGER PRIMARY KEY,
        added_by     INTEGER NOT NULL,
        added_at_utc TEXT    NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS quota_usage (
        user_id   INTEGER NOT NULL,
        day_utc   TEXT    NOT NULL,
        count     INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, day_utc)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_quota_day ON quota_usage(day_utc)",
)


class Database:
    """Thin async wrapper over aiosqlite with row-as-dict results."""

    def __init__(self, path: str) -> None:
        self._path = path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self._path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA foreign_keys=ON")

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def migrate(self) -> None:
        assert self._conn is not None, "call connect() first"
        for stmt in _SCHEMA:
            await self._conn.execute(stmt)
        await self._conn.commit()

    async def execute(self, sql: str, *params: Any) -> None:
        assert self._conn is not None
        await self._conn.execute(sql, params)
        await self._conn.commit()

    async def fetch_one(self, sql: str, *params: Any) -> dict[str, Any] | None:
        assert self._conn is not None
        cursor = await self._conn.execute(sql, params)
        row = await cursor.fetchone()
        await cursor.close()
        return dict(row) if row is not None else None

    async def fetch_all(self, sql: str, *params: Any) -> list[dict[str, Any]]:
        assert self._conn is not None
        cursor = await self._conn.execute(sql, params)
        rows = await cursor.fetchall()
        await cursor.close()
        return [dict(r) for r in rows]
