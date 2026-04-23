from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

CALLBACK_PREFIX = "conv"


def build_output_format_keyboard(
    *, input_kind: str, options: list[tuple[str, str]]
) -> InlineKeyboardMarkup:
    """Build a vertical keyboard of output-format options.

    `options` is a list of (output_format_code, display_label). Callback data
    encodes `conv:{input_kind}:{output_format_code}` so the handler can look
    up the converter from the registry on click.
    """
    rows = [
        [InlineKeyboardButton(
            text=label,
            callback_data=f"{CALLBACK_PREFIX}:{input_kind}:{code}",
        )]
        for code, label in options
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def parse_callback_data(data: str) -> tuple[str, str] | None:
    """Parse `conv:{input_kind}:{output_format}` → (input_kind, output_format), else None."""
    parts = data.split(":")
    if len(parts) != 3 or parts[0] != CALLBACK_PREFIX:
        return None
    return parts[1], parts[2]
