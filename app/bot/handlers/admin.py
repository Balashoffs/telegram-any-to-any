from collections.abc import Callable
from datetime import datetime, timezone

from aiogram.types import Message

from app.storage import allowlist
from app.storage.db import Database


def _is_admin(msg: Message, admin_user_id: int) -> bool:
    return msg.from_user is not None and msg.from_user.id == admin_user_id


async def handle_allow(
    message: Message,
    *,
    db: Database,
    admin_user_id: int,
    now: Callable[[], datetime] | None = None,
) -> None:
    if not _is_admin(message, admin_user_id):
        return
    now = now or (lambda: datetime.now(timezone.utc))
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        await message.answer("Usage: /allow <user_id>")
        return
    target = int(parts[1])
    await allowlist.add(
        db, user_id=target, added_by=admin_user_id,
        now_iso=now().strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    await message.answer(f"Added {target} to allowlist.")


async def handle_revoke(
    message: Message, *, db: Database, admin_user_id: int,
) -> None:
    if not _is_admin(message, admin_user_id):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        await message.answer("Usage: /revoke <user_id>")
        return
    target = int(parts[1])
    removed = await allowlist.remove(db, target)
    if removed:
        await message.answer(f"Removed {target} from allowlist.")
    else:
        await message.answer(f"{target} is not on the allowlist.")


async def handle_allowed(
    message: Message, *, db: Database, admin_user_id: int,
) -> None:
    if not _is_admin(message, admin_user_id):
        return
    entries = await allowlist.list_all(db)
    if not entries:
        await message.answer("Allowlist is empty.")
        return
    lines = [f"{e['user_id']}  (added {e['added_at_utc']})" for e in entries]
    await message.answer("Allowlisted users:\n" + "\n".join(lines))


async def handle_stats(
    message: Message,
    *,
    db: Database,
    admin_user_id: int,
    now: Callable[[], datetime] | None = None,
) -> None:
    if not _is_admin(message, admin_user_id):
        return
    now = now or (lambda: datetime.now(timezone.utc))
    today = now().strftime("%Y-%m-%d")

    total_row = await db.fetch_one(
        "SELECT COALESCE(SUM(count), 0) AS total FROM quota_usage WHERE day_utc = ?", today
    )
    total = int(total_row["total"]) if total_row else 0

    unique_row = await db.fetch_one(
        "SELECT COUNT(DISTINCT user_id) AS n FROM quota_usage WHERE day_utc = ?", today
    )
    unique = int(unique_row["n"]) if unique_row else 0

    allow_row = await db.fetch_one("SELECT COUNT(*) AS n FROM allowlist")
    allow_count = int(allow_row["n"]) if allow_row else 0

    top_rows = await db.fetch_all(
        "SELECT user_id, count FROM quota_usage WHERE day_utc = ? "
        "ORDER BY count DESC LIMIT 3",
        today,
    )
    top_lines = [f"  {r['user_id']} ({r['count']})" for r in top_rows] or ["  (none)"]

    await message.answer(
        f"Today (UTC {today}):\n"
        f"  total conversions: {total}\n"
        f"  unique users: {unique}\n"
        f"  allowlist: {allow_count} users\n"
        f"  top users:\n" + "\n".join(top_lines)
    )
