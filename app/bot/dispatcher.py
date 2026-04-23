from aiogram import Dispatcher, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.bot.concurrency import ConcurrencyTracker
from app.bot.handlers import admin as admin_h
from app.bot.handlers import convert as convert_h
from app.bot.handlers import start as start_h
from app.bot.middleware.access import AccessMiddleware
from app.config import Settings
from app.storage.db import Database


def build_dispatcher(
    *, db: Database, settings: Settings, concurrency: ConcurrencyTracker
) -> Dispatcher:
    dp = Dispatcher()

    mw = AccessMiddleware(
        db=db,
        admin_user_id=settings.admin_user_id,
        quota_per_day=settings.quota_per_day,
        concurrency=concurrency,
    )
    dp.message.middleware(mw)
    dp.callback_query.middleware(mw)

    dp.message.register(start_h.handle_start, Command("start"))
    dp.message.register(start_h.handle_help, Command("help"))

    async def _allow(m: Message) -> None:
        await admin_h.handle_allow(m, db=db, admin_user_id=settings.admin_user_id)
    async def _revoke(m: Message) -> None:
        await admin_h.handle_revoke(m, db=db, admin_user_id=settings.admin_user_id)
    async def _allowed(m: Message) -> None:
        await admin_h.handle_allowed(m, db=db, admin_user_id=settings.admin_user_id)
    async def _stats(m: Message) -> None:
        await admin_h.handle_stats(m, db=db, admin_user_id=settings.admin_user_id)
    dp.message.register(_allow, Command("allow"))
    dp.message.register(_revoke, Command("revoke"))
    dp.message.register(_allowed, Command("allowed"))
    dp.message.register(_stats, Command("stats"))

    async def _msg(m: Message) -> None:
        await convert_h.handle_message(m, concurrency=concurrency)
    dp.message.register(_msg, F.text & ~F.text.startswith("/"))

    async def _cb(cb: CallbackQuery) -> None:
        await convert_h.handle_callback(cb, concurrency=concurrency)
    dp.callback_query.register(_cb, F.data.startswith("conv:"))

    return dp
