import asyncio
import contextlib
import logging
import signal
from datetime import UTC, datetime, timedelta

from aiogram import Bot

from app.bot.concurrency import ConcurrencyTracker
from app.bot.dispatcher import build_dispatcher
from app.config import Settings
from app.converters import url_to_md  # noqa: F401 — trigger registration
from app.storage import quota
from app.storage.db import Database

logger = logging.getLogger(__name__)


async def _prune_old_quota(db: Database) -> None:
    cutoff = (datetime.now(UTC).date() - timedelta(days=7)).isoformat()
    deleted = await quota.prune_old(db, cutoff_day_utc=cutoff)
    if deleted:
        logger.info("Pruned %d quota_usage rows older than %s", deleted, cutoff)


async def _run() -> None:
    settings = Settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    db = Database(settings.db_path)
    await db.connect()
    await db.migrate()
    await _prune_old_quota(db)

    concurrency = ConcurrencyTracker()
    bot = Bot(token=settings.telegram_bot_token)
    dp = build_dispatcher(db=db, settings=settings, concurrency=concurrency)

    stop_event = asyncio.Event()

    def _request_stop() -> None:
        logger.info("Shutdown requested")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        # Windows doesn't implement add_signal_handler for SIGTERM.
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, _request_stop)

    polling_task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))

    try:
        await stop_event.wait()
    finally:
        logger.info("Stopping polling…")
        await dp.stop_polling()
        try:
            await asyncio.wait_for(polling_task, timeout=5)
        except TimeoutError:
            polling_task.cancel()
        logger.info("Waiting up to 30s for in-flight conversions…")
        await concurrency.wait_idle(timeout=30)
        await bot.session.close()
        await db.close()
        logger.info("Shutdown complete")


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
