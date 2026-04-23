from aiogram.types import Message

_HELP = (
    "Send me a URL and I'll return the page as Markdown (zipped with local images).\n\n"
    "Daily limit: 5 conversions for non-allowlisted users, resets at 00:00 UTC.\n"
    "Type /start to see your Telegram user ID (share it to request allowlist access)."
)


async def handle_start(message: Message) -> None:
    name = message.from_user.first_name if message.from_user else "there"
    uid = message.from_user.id if message.from_user else "?"
    await message.answer(
        f"Hi {name}! Your Telegram user ID is `{uid}`.\n\n{_HELP}",
        parse_mode="Markdown",
    )


async def handle_help(message: Message) -> None:
    await message.answer(_HELP)
