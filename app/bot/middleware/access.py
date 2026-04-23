from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.bot.concurrency import ConcurrencyTracker
from app.storage import allowlist, quota
from app.storage.db import Database

_BYPASS_COMMANDS: frozenset[str] = frozenset({"/start", "/help"})


class AccessMiddleware(BaseMiddleware):
    """Gate that enforces admin/allowlist/quota BEFORE handler execution.

    Quota is incremented for public users on pass — failed conversions still
    count. /start and /help messages bypass the gate.
    """

    def __init__(
        self,
        *,
        db: Database,
        admin_user_id: int,
        quota_per_day: int,
        concurrency: ConcurrencyTracker,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._db = db
        self._admin = admin_user_id
        self._quota_per_day = quota_per_day
        self._concurrency = concurrency
        self._now = now or (lambda: datetime.now(timezone.utc))

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None:
            return await handler(event, data)
        user_id = user.id

        text = getattr(event, "text", None) or ""
        if any(text.strip().startswith(cmd) for cmd in _BYPASS_COMMANDS):
            return await handler(event, data)

        if user_id == self._admin:
            return await handler(event, data)

        if await allowlist.contains(self._db, user_id):
            return await handler(event, data)

        day = self._now().strftime("%Y-%m-%d")
        used = await quota.get_usage(self._db, user_id=user_id, day_utc=day)
        if used >= self._quota_per_day:
            hours_to_reset = 24 - self._now().hour
            answer = getattr(event, "answer", None)
            if callable(answer):
                await answer(
                    f"Daily limit reached ({self._quota_per_day}/day). "
                    f"Resets at 00:00 UTC in ~{hours_to_reset}h. "
                    "Ask the admin for unlimited access."
                )
            return None

        await quota.increment(self._db, user_id=user_id, day_utc=day)
        return await handler(event, data)
