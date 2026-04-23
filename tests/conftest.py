"""Shared pytest fixtures."""
import pytest


@pytest.fixture(autouse=True)
def _default_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure Settings() is constructable in all tests unless the test explicitly
    clears os.environ. Individual tests that need different values override via
    `monkeypatch.setenv` or `patch.dict(..., clear=True)`."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test:token")
    monkeypatch.setenv("ADMIN_USER_ID", "100")
