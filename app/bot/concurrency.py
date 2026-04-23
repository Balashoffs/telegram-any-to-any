import asyncio


class ConcurrencyTracker:
    """In-memory set of user_ids currently running a conversion, plus an
    `asyncio.Event` that's set whenever the set is empty. The event is used
    by the graceful-shutdown path.

    Single-process tracking only. For a multi-replica deployment this would
    need to move to SQLite or Redis.
    """

    def __init__(self) -> None:
        self._active: set[int] = set()
        self._idle = asyncio.Event()
        self._idle.set()

    def begin(self, user_id: int) -> bool:
        """Return True if the user was not already active (and is now).
        Return False if the user was already running a conversion."""
        if user_id in self._active:
            return False
        self._active.add(user_id)
        self._idle.clear()
        return True

    def end(self, user_id: int) -> None:
        self._active.discard(user_id)
        if not self._active:
            self._idle.set()

    def is_active(self, user_id: int) -> bool:
        return user_id in self._active

    async def wait_idle(self, timeout: float) -> bool:
        """Return True when the active set becomes empty within `timeout` seconds,
        False otherwise."""
        try:
            await asyncio.wait_for(self._idle.wait(), timeout=timeout)
            return True
        except asyncio.TimeoutError:
            return False
