from app.bot.ui import build_output_format_keyboard


def test_build_output_format_keyboard_includes_all_options() -> None:
    kb = build_output_format_keyboard(
        input_kind="url",
        options=[("md", "Markdown (.md)"), ("txt", "Plain text (.txt)")],
    )
    assert kb.inline_keyboard
    labels = [btn.text for row in kb.inline_keyboard for btn in row]
    assert "Markdown (.md)" in labels
    assert "Plain text (.txt)" in labels


def test_callback_data_encodes_input_and_output() -> None:
    kb = build_output_format_keyboard(
        input_kind="url", options=[("md", "Markdown (.md)")]
    )
    btn = kb.inline_keyboard[0][0]
    assert btn.callback_data == "conv:url:md"
