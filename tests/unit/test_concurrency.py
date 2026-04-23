import asyncio

from app.bot.concurrency import ConcurrencyTracker


async def test_new_tracker_is_idle() -> None:
    t = ConcurrencyTracker()
    assert t.is_active(1) is False
    assert await t.wait_idle(timeout=0.1) is True


async def test_begin_marks_active_returns_true() -> None:
    t = ConcurrencyTracker()
    assert t.begin(1) is True
    assert t.is_active(1) is True


async def test_begin_returns_false_when_already_active() -> None:
    t = ConcurrencyTracker()
    t.begin(1)
    assert t.begin(1) is False


async def test_end_releases_user_and_sets_idle_when_last() -> None:
    t = ConcurrencyTracker()
    t.begin(1)
    t.begin(2)
    t.end(1)
    assert t.is_active(1) is False
    assert t.is_active(2) is True
    assert await t.wait_idle(timeout=0.1) is False
    t.end(2)
    assert await t.wait_idle(timeout=0.1) is True


async def test_end_is_safe_when_user_not_active() -> None:
    t = ConcurrencyTracker()
    t.end(99)


async def test_wait_idle_times_out_when_not_idle() -> None:
    t = ConcurrencyTracker()
    t.begin(1)
    assert await t.wait_idle(timeout=0.1) is False


async def test_wait_idle_returns_true_after_completion() -> None:
    t = ConcurrencyTracker()
    t.begin(1)

    async def _release_soon() -> None:
        await asyncio.sleep(0.05)
        t.end(1)

    _task = asyncio.create_task(_release_soon())
    assert await t.wait_idle(timeout=1.0) is True
    await _task
