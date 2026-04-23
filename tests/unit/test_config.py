import os
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.config import Settings


def test_settings_require_bot_token_and_admin_id() -> None:
    with patch.dict(os.environ, {}, clear=True):
        with pytest.raises(ValidationError):
            Settings(_env_file=None)


def test_settings_parse_from_env() -> None:
    env = {
        "TELEGRAM_BOT_TOKEN": "abc:123",
        "ADMIN_USER_ID": "987654321",
        "QUOTA_PER_DAY": "7",
        "LOG_LEVEL": "DEBUG",
    }
    with patch.dict(os.environ, env, clear=True):
        s = Settings(_env_file=None)
    assert s.telegram_bot_token == "abc:123"
    assert s.admin_user_id == 987654321
    assert s.quota_per_day == 7
    assert s.log_level == "DEBUG"


def test_settings_have_sensible_defaults() -> None:
    env = {"TELEGRAM_BOT_TOKEN": "x", "ADMIN_USER_ID": "1"}
    with patch.dict(os.environ, env, clear=True):
        s = Settings(_env_file=None)
    assert s.quota_per_day == 5
    assert s.max_html_bytes == 10 * 1024 * 1024
    assert s.max_image_bytes == 5 * 1024 * 1024
    assert s.max_images_per_page == 20
    assert s.max_zip_bytes == 40 * 1024 * 1024
    assert s.fetch_timeout_seconds == 15
    assert s.log_level == "INFO"
