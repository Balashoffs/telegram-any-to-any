# Telegram URL→Markdown Bot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a Telegram bot that converts a user-supplied URL into a downloadable zip containing the page as Markdown (with YAML front-matter) plus locally-stored images, gated by a public-with-allowlist access model.

**Architecture:** Python 3.12 + aiogram 3.x. Extensible converter plug-in system (registry + abstract base class) with one shipped converter (URL→MD). Static HTML fetch + trafilatura extraction + markdownify conversion. SQLite for quota/allowlist state. Deployed as a single Docker container with two volumes (persistent DB + disposable scratch).

**Tech Stack:** Python 3.12, aiogram 3.13+, httpx, trafilatura, markdownify, beautifulsoup4, python-slugify, aiosqlite, pydantic-settings, uv, pytest, pytest-asyncio, respx, ruff, mypy, Docker + docker-compose.

**Spec:** `docs/superpowers/specs/2026-04-23-url-to-md-bot-design.md`

---

## Task 1: Project bootstrap — git, dependencies, skeleton

**Files:**
- Create: `.gitignore`
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `app/__init__.py`
- Create: `app/bot/__init__.py`
- Create: `app/bot/handlers/__init__.py`
- Create: `app/bot/middleware/__init__.py`
- Create: `app/converters/__init__.py`
- Create: `app/converters/url_to_md/__init__.py`
- Create: `app/storage/__init__.py`
- Create: `app/util/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/unit/__init__.py`
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/fixtures/` (directory)
- Create: `tests/bot/__init__.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Initialize the git repository**

```bash
cd C:/Users/bau/PycharmProjects/telegram-any-to-any
git init
git config user.email samehhurgada@gmail.com
git config user.name "Sameh"
```

Expected: `Initialized empty Git repository in .../.git/`

- [ ] **Step 2: Write `.gitignore`**

Create `.gitignore`:

```gitignore
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
.venv/
venv/
env/
*.egg-info/
.pytest_cache/
.mypy_cache/
.ruff_cache/
htmlcov/
.coverage

# Environment & secrets
.env
.env.local

# Editor
.idea/
.vscode/
*.swp

# Runtime artefacts
/data/
/tmp/any-to-any/
*.db
*.db-journal

# Lock files are committed; temp uv caches are not
.uv_cache/
```

- [ ] **Step 3: Write `pyproject.toml`**

Create `pyproject.toml`:

```toml
[project]
name = "telegram-any-to-any"
version = "0.1.0"
description = "Telegram bot that converts URLs to Markdown zip archives."
requires-python = ">=3.12"
dependencies = [
    "aiogram>=3.13",
    "aiosqlite>=0.20",
    "httpx>=0.27",
    "trafilatura>=1.12",
    "markdownify>=0.13",
    "python-slugify>=8.0",
    "pydantic-settings>=2.5",
    "beautifulsoup4>=4.12",
]

[dependency-groups]
dev = [
    "pytest>=8.3",
    "pytest-asyncio>=0.24",
    "respx>=0.21",
    "freezegun>=1.5",
    "ruff>=0.6",
    "mypy>=1.11",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "W", "I", "B", "UP", "SIM", "RUF"]
ignore = ["E501"]  # line-length handled by formatter

[tool.mypy]
python_version = "3.12"
strict = true
warn_return_any = true
warn_unused_ignores = true
```

- [ ] **Step 4: Write `.env.example`**

Create `.env.example`:

```
TELEGRAM_BOT_TOKEN=replace-with-bot-token-from-BotFather
ADMIN_USER_ID=replace-with-your-telegram-user-id
QUOTA_PER_DAY=5
LOG_LEVEL=INFO
# All other settings take sensible defaults; override here if needed.
```

- [ ] **Step 5: Create package skeleton**

Create empty `__init__.py` files for every package listed in the Files section:

```bash
touch app/__init__.py
touch app/bot/__init__.py
touch app/bot/handlers/__init__.py
touch app/bot/middleware/__init__.py
touch app/converters/__init__.py
touch app/converters/url_to_md/__init__.py
touch app/storage/__init__.py
touch app/util/__init__.py
touch tests/__init__.py
touch tests/unit/__init__.py
touch tests/integration/__init__.py
touch tests/bot/__init__.py
mkdir -p tests/integration/fixtures
```

- [ ] **Step 6: Write `tests/conftest.py` (shared fixtures)**

Create `tests/conftest.py`:

```python
"""Shared pytest fixtures."""
import pytest


@pytest.fixture(autouse=True)
def _default_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure Settings() is constructable in all tests unless the test explicitly
    clears os.environ. Individual tests that need different values override via
    `monkeypatch.setenv` or `patch.dict(..., clear=True)`."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test:token")
    monkeypatch.setenv("ADMIN_USER_ID", "100")
```

- [ ] **Step 7: Install dependencies and verify the environment works**

```bash
uv sync
uv run pytest -q
```

Expected: `no tests ran` (zero tests is fine — we just want `pytest` to start).

- [ ] **Step 8: Commit**

```bash
git add .gitignore pyproject.toml .env.example app/ tests/
git commit -m "chore: bootstrap project skeleton and dependencies"
```

---

## Task 2: Config loader (Settings)

**Files:**
- Create: `app/config.py`
- Create: `tests/unit/test_config.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_config.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_config.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'app.config'`.

- [ ] **Step 3: Implement `app/config.py`**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    telegram_bot_token: str
    admin_user_id: int

    quota_per_day: int = 5
    max_html_bytes: int = 10 * 1024 * 1024
    max_image_bytes: int = 5 * 1024 * 1024
    max_images_per_page: int = 20
    max_zip_bytes: int = 40 * 1024 * 1024
    fetch_timeout_seconds: int = 15

    db_path: str = "/data/bot.db"
    temp_dir: str = "/tmp/any-to-any"

    log_level: str = "INFO"
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_config.py -v
```

Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add app/config.py tests/unit/test_config.py
git commit -m "feat(config): typed env-var settings loader"
```

---

## Task 3: Typed exceptions module

**Files:**
- Create: `app/util/errors.py`
- Create: `tests/unit/test_errors.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_errors.py`:

```python
import pytest

from app.util.errors import (
    BlockedUrl,
    ConversionError,
    FetchFailed,
    InvalidUrl,
    NoContentExtracted,
    ResponseTooLarge,
    UnsupportedConversion,
    UploadFailed,
)


def test_all_errors_inherit_from_conversion_error() -> None:
    for exc_class in [
        InvalidUrl, BlockedUrl, ResponseTooLarge,
        NoContentExtracted, UploadFailed, UnsupportedConversion,
    ]:
        assert issubclass(exc_class, ConversionError)
    assert issubclass(FetchFailed, ConversionError)


def test_fetch_failed_carries_kind_and_status() -> None:
    err = FetchFailed(kind="http", status=404)
    assert err.kind == "http"
    assert err.status == 404


def test_fetch_failed_allows_no_status() -> None:
    err = FetchFailed(kind="timeout")
    assert err.kind == "timeout"
    assert err.status is None


def test_fetch_failed_rejects_unknown_kind() -> None:
    with pytest.raises(ValueError):
        FetchFailed(kind="potato")
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_errors.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/util/errors.py`**

```python
from typing import Literal

FetchKind = Literal["dns", "http", "timeout", "network"]
_VALID_FETCH_KINDS: frozenset[str] = frozenset({"dns", "http", "timeout", "network"})


class ConversionError(Exception):
    """Base class for all conversion-path failures."""


class InvalidUrl(ConversionError):
    """URL is malformed or has an unsupported scheme."""


class BlockedUrl(ConversionError):
    """URL resolves to a non-public address and was blocked by SSRF guard."""


class FetchFailed(ConversionError):
    def __init__(self, kind: FetchKind, status: int | None = None) -> None:
        if kind not in _VALID_FETCH_KINDS:
            raise ValueError(f"FetchFailed kind must be one of {_VALID_FETCH_KINDS}, got {kind!r}")
        self.kind: FetchKind = kind
        self.status: int | None = status
        super().__init__(f"FetchFailed(kind={kind}, status={status})")


class ResponseTooLarge(ConversionError):
    """HTTP response body exceeded the configured size cap."""


class NoContentExtracted(ConversionError):
    """trafilatura could not extract main content from the page."""


class UploadFailed(ConversionError):
    """Telegram rejected the artifact upload."""


class UnsupportedConversion(ConversionError):
    """No converter registered for the requested (input_kind, output_format) pair."""

    def __init__(self, input_kind: str, output_format: str) -> None:
        self.input_kind = input_kind
        self.output_format = output_format
        super().__init__(f"No converter for {input_kind!r} -> {output_format!r}")
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_errors.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add app/util/errors.py tests/unit/test_errors.py
git commit -m "feat(errors): typed conversion exceptions"
```

---

## Task 4: SSRF guard

**Files:**
- Create: `app/util/ssrf.py`
- Create: `tests/unit/test_ssrf.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_ssrf.py`:

```python
from unittest.mock import patch

import pytest

from app.util.errors import BlockedUrl, InvalidUrl
from app.util.ssrf import validate_url


def _fake_getaddrinfo(ip: str):
    """Return a getaddrinfo-shaped result whose sockaddr contains `ip`."""
    import socket
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    sockaddr = (ip, 0, 0, 0) if family == socket.AF_INET6 else (ip, 0)
    return [(family, socket.SOCK_STREAM, 6, "", sockaddr)]


async def test_rejects_non_http_scheme() -> None:
    with pytest.raises(InvalidUrl):
        await validate_url("ftp://example.com/x")


async def test_rejects_malformed_url() -> None:
    with pytest.raises(InvalidUrl):
        await validate_url("not-a-url")


async def test_rejects_missing_host() -> None:
    with pytest.raises(InvalidUrl):
        await validate_url("http:///path")


@pytest.mark.parametrize("ip", [
    "127.0.0.1",
    "10.0.0.1",
    "172.16.0.1",
    "192.168.1.1",
    "169.254.169.254",   # AWS/GCP metadata
    "::1",
    "fe80::1",
    "fc00::1",
])
async def test_rejects_private_and_loopback_ips(ip: str) -> None:
    with patch("app.util.ssrf._resolve", return_value=[ip]):
        with pytest.raises(BlockedUrl):
            await validate_url("http://whatever.example/x")


@pytest.mark.parametrize("ip", ["8.8.8.8", "1.1.1.1", "2001:4860:4860::8888"])
async def test_allows_public_ips(ip: str) -> None:
    with patch("app.util.ssrf._resolve", return_value=[ip]):
        await validate_url("https://public.example/x")  # no raise


async def test_rejects_when_any_resolved_ip_is_private() -> None:
    with patch("app.util.ssrf._resolve", return_value=["8.8.8.8", "10.0.0.1"]):
        with pytest.raises(BlockedUrl):
            await validate_url("http://mixed.example/x")


async def test_rejects_multicast() -> None:
    with patch("app.util.ssrf._resolve", return_value=["224.0.0.1"]):
        with pytest.raises(BlockedUrl):
            await validate_url("http://mc.example/x")
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_ssrf.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/util/ssrf.py`**

```python
import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

from app.util.errors import BlockedUrl, InvalidUrl

_ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})


async def validate_url(url: str) -> None:
    """Raise InvalidUrl or BlockedUrl; return None if the URL is safe to fetch.

    Checks: scheme whitelist, hostname presence, and that every IP the host
    resolves to is a globally-routable public address.
    """
    parsed = urlparse(url)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise InvalidUrl(f"scheme must be http or https, got {parsed.scheme!r}")
    if not parsed.hostname:
        raise InvalidUrl("URL has no host component")

    ips = await _resolve(parsed.hostname)
    if not ips:
        raise BlockedUrl(f"no IPs resolved for host {parsed.hostname!r}")
    for ip_str in ips:
        if not _is_public(ip_str):
            raise BlockedUrl(f"host {parsed.hostname!r} resolves to non-public IP {ip_str}")


async def _resolve(hostname: str) -> list[str]:
    """Resolve A and AAAA records. Returns list of IP strings."""
    try:
        infos = await asyncio.to_thread(
            socket.getaddrinfo, hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM
        )
    except socket.gaierror:
        return []
    seen: set[str] = set()
    for family, _, _, _, sockaddr in infos:
        ip = sockaddr[0]
        if family == socket.AF_INET6 and "%" in ip:
            ip = ip.split("%")[0]  # strip zone id
        seen.add(ip)
    return list(seen)


def _is_public(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    # ip_address.is_global covers most cases but is_global is True for some
    # shared-address and carrier-grade ranges we still want to allow; and
    # False for link-local/private which we must block. Explicit checks:
    if ip.is_loopback or ip.is_private or ip.is_link_local:
        return False
    if ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        return False
    return True
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_ssrf.py -v
```

Expected: all parametrized cases pass.

- [ ] **Step 5: Commit**

```bash
git add app/util/ssrf.py tests/unit/test_ssrf.py
git commit -m "feat(ssrf): URL validator blocking non-public addresses"
```

---

## Task 5: Database wrapper + schema migrations

**Files:**
- Create: `app/storage/db.py`
- Create: `tests/unit/test_db.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_db.py`:

```python
from pathlib import Path

import pytest

from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "test.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


async def test_migrate_creates_allowlist_table(db: Database) -> None:
    row = await db.fetch_one(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='allowlist'"
    )
    assert row is not None


async def test_migrate_creates_quota_usage_table(db: Database) -> None:
    row = await db.fetch_one(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='quota_usage'"
    )
    assert row is not None


async def test_migrate_is_idempotent(db: Database) -> None:
    await db.migrate()  # second call should not raise
    await db.migrate()


async def test_execute_insert_and_fetch(db: Database) -> None:
    await db.execute(
        "INSERT INTO allowlist (user_id, added_by, added_at_utc) VALUES (?, ?, ?)",
        42, 1, "2026-04-23T00:00:00Z",
    )
    row = await db.fetch_one("SELECT user_id, added_by FROM allowlist WHERE user_id = ?", 42)
    assert row is not None
    assert row["user_id"] == 42
    assert row["added_by"] == 1


async def test_fetch_all_returns_list(db: Database) -> None:
    await db.execute(
        "INSERT INTO allowlist (user_id, added_by, added_at_utc) VALUES (?, ?, ?)", 1, 0, "x"
    )
    await db.execute(
        "INSERT INTO allowlist (user_id, added_by, added_at_utc) VALUES (?, ?, ?)", 2, 0, "x"
    )
    rows = await db.fetch_all("SELECT user_id FROM allowlist ORDER BY user_id")
    assert [r["user_id"] for r in rows] == [1, 2]
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_db.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/storage/db.py`**

```python
from pathlib import Path
from typing import Any

import aiosqlite

_SCHEMA: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS allowlist (
        user_id      INTEGER PRIMARY KEY,
        added_by     INTEGER NOT NULL,
        added_at_utc TEXT    NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS quota_usage (
        user_id   INTEGER NOT NULL,
        day_utc   TEXT    NOT NULL,
        count     INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, day_utc)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_quota_day ON quota_usage(day_utc)",
)


class Database:
    """Thin async wrapper over aiosqlite with row-as-dict results.

    A single long-lived connection is fine for our workload (single-process,
    low-QPS). If contention ever matters, switch to an aiosqlite pool.
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        # Ensure parent dir exists so `/data/bot.db` works on first run.
        Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self._path)
        self._conn.row_factory = aiosqlite.Row
        # WAL gives better concurrent-read behaviour at negligible cost.
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA foreign_keys=ON")

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def migrate(self) -> None:
        assert self._conn is not None, "call connect() first"
        for stmt in _SCHEMA:
            await self._conn.execute(stmt)
        await self._conn.commit()

    async def execute(self, sql: str, *params: Any) -> None:
        assert self._conn is not None
        await self._conn.execute(sql, params)
        await self._conn.commit()

    async def fetch_one(self, sql: str, *params: Any) -> dict[str, Any] | None:
        assert self._conn is not None
        cursor = await self._conn.execute(sql, params)
        row = await cursor.fetchone()
        await cursor.close()
        return dict(row) if row is not None else None

    async def fetch_all(self, sql: str, *params: Any) -> list[dict[str, Any]]:
        assert self._conn is not None
        cursor = await self._conn.execute(sql, params)
        rows = await cursor.fetchall()
        await cursor.close()
        return [dict(r) for r in rows]
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_db.py -v
```

Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add app/storage/db.py tests/unit/test_db.py
git commit -m "feat(storage): aiosqlite Database wrapper with schema migrations"
```

---

## Task 6: Allowlist storage

**Files:**
- Create: `app/storage/allowlist.py`
- Create: `tests/unit/test_allowlist.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_allowlist.py`:

```python
from pathlib import Path

import pytest

from app.storage import allowlist
from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "a.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


async def test_add_and_contains(db: Database) -> None:
    assert await allowlist.contains(db, 42) is False
    await allowlist.add(db, user_id=42, added_by=1, now_iso="2026-04-23T12:00:00Z")
    assert await allowlist.contains(db, 42) is True


async def test_add_is_idempotent(db: Database) -> None:
    await allowlist.add(db, user_id=42, added_by=1, now_iso="x")
    await allowlist.add(db, user_id=42, added_by=1, now_iso="y")  # no raise
    assert await allowlist.contains(db, 42) is True


async def test_remove_returns_true_when_present(db: Database) -> None:
    await allowlist.add(db, user_id=42, added_by=1, now_iso="x")
    assert await allowlist.remove(db, 42) is True
    assert await allowlist.contains(db, 42) is False


async def test_remove_returns_false_when_absent(db: Database) -> None:
    assert await allowlist.remove(db, 99) is False


async def test_list_all_returns_sorted_entries(db: Database) -> None:
    await allowlist.add(db, user_id=2, added_by=1, now_iso="2026-04-23T10:00:00Z")
    await allowlist.add(db, user_id=1, added_by=1, now_iso="2026-04-23T11:00:00Z")
    entries = await allowlist.list_all(db)
    assert [e["user_id"] for e in entries] == [1, 2]
    assert entries[0]["added_at_utc"] == "2026-04-23T11:00:00Z"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_allowlist.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/storage/allowlist.py`**

```python
from typing import Any

from app.storage.db import Database


async def add(db: Database, *, user_id: int, added_by: int, now_iso: str) -> None:
    """Add a user to the allowlist. Idempotent — re-adding an existing user is a no-op."""
    await db.execute(
        """
        INSERT INTO allowlist (user_id, added_by, added_at_utc)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO NOTHING
        """,
        user_id, added_by, now_iso,
    )


async def remove(db: Database, user_id: int) -> bool:
    """Remove a user. Returns True if a row was deleted, False if absent."""
    row = await db.fetch_one(
        "SELECT 1 AS present FROM allowlist WHERE user_id = ?", user_id
    )
    if row is None:
        return False
    await db.execute("DELETE FROM allowlist WHERE user_id = ?", user_id)
    return True


async def contains(db: Database, user_id: int) -> bool:
    row = await db.fetch_one(
        "SELECT 1 AS present FROM allowlist WHERE user_id = ?", user_id
    )
    return row is not None


async def list_all(db: Database) -> list[dict[str, Any]]:
    """All allowlisted users, ordered by user_id asc."""
    return await db.fetch_all(
        "SELECT user_id, added_by, added_at_utc FROM allowlist ORDER BY user_id ASC"
    )
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_allowlist.py -v
```

Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add app/storage/allowlist.py tests/unit/test_allowlist.py
git commit -m "feat(storage): allowlist CRUD"
```

---

## Task 7: Quota storage

**Files:**
- Create: `app/storage/quota.py`
- Create: `tests/unit/test_quota.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_quota.py`:

```python
from pathlib import Path

import pytest

from app.storage import quota
from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "q.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


async def test_get_usage_returns_zero_when_no_row(db: Database) -> None:
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 0


async def test_increment_creates_row_with_count_one(db: Database) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 1


async def test_increment_bumps_existing_count(db: Database) -> None:
    for _ in range(3):
        await quota.increment(db, user_id=1, day_utc="2026-04-23")
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 3


async def test_per_day_isolation(db: Database) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-22")
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-22") == 1
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 1


async def test_per_user_isolation(db: Database) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    await quota.increment(db, user_id=2, day_utc="2026-04-23")
    await quota.increment(db, user_id=2, day_utc="2026-04-23")
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 1
    assert await quota.get_usage(db, user_id=2, day_utc="2026-04-23") == 2


async def test_prune_deletes_old_rows(db: Database) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-10")  # old
    await quota.increment(db, user_id=1, day_utc="2026-04-23")  # fresh
    deleted = await quota.prune_old(db, cutoff_day_utc="2026-04-16")
    assert deleted == 1
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-10") == 0
    assert await quota.get_usage(db, user_id=1, day_utc="2026-04-23") == 1
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_quota.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/storage/quota.py`**

```python
from app.storage.db import Database


async def get_usage(db: Database, *, user_id: int, day_utc: str) -> int:
    row = await db.fetch_one(
        "SELECT count FROM quota_usage WHERE user_id = ? AND day_utc = ?",
        user_id, day_utc,
    )
    return int(row["count"]) if row is not None else 0


async def increment(db: Database, *, user_id: int, day_utc: str) -> None:
    """Atomically bump the counter for (user_id, day_utc) by 1."""
    await db.execute(
        """
        INSERT INTO quota_usage (user_id, day_utc, count)
        VALUES (?, ?, 1)
        ON CONFLICT(user_id, day_utc) DO UPDATE SET count = count + 1
        """,
        user_id, day_utc,
    )


async def prune_old(db: Database, *, cutoff_day_utc: str) -> int:
    """Delete rows strictly older than cutoff_day_utc. Returns deleted row count."""
    before = await db.fetch_one("SELECT COUNT(*) AS n FROM quota_usage WHERE day_utc < ?", cutoff_day_utc)
    await db.execute("DELETE FROM quota_usage WHERE day_utc < ?", cutoff_day_utc)
    return int(before["n"]) if before else 0
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_quota.py -v
```

Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
git add app/storage/quota.py tests/unit/test_quota.py
git commit -m "feat(storage): per-user daily quota counter"
```

---

## Task 8: Converter ABC + registry + input-kind detection

**Files:**
- Create: `app/converters/base.py`
- Create: `app/converters/registry.py`
- Create: `tests/unit/test_registry.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_registry.py`:

```python
from pathlib import Path

import pytest

from app.converters.base import Converter, ConversionResult, Source
from app.converters.registry import (
    FILE_EXT_TO_KIND,
    detect_input_kind_from_document,
    detect_input_kind_from_text,
    get,
    outputs_for,
    register,
    reset_for_tests,
)
from app.util.errors import UnsupportedConversion


class _StubConverter(Converter):
    def __init__(self, input_kind: str, output_format: str, display: str = "Stub") -> None:
        self.input_kind = input_kind
        self.output_format = output_format
        self.display_name = display

    async def convert(self, source: Source) -> ConversionResult:
        return ConversionResult(
            artifact_path=Path("/tmp/x"), suggested_name="x", mime_type="text/plain"
        )


@pytest.fixture(autouse=True)
def _clean_registry():
    """Save-and-restore the registry around each test so tests that register
    stubs don't pollute the real UrlToMdConverter registration used elsewhere."""
    from app.converters.registry import FILE_EXT_TO_KIND as F
    from app.converters.registry import _CONVERTERS as C
    saved_c, saved_f = dict(C), dict(F)
    C.clear(); F.clear()
    yield
    C.clear(); F.clear()
    C.update(saved_c); F.update(saved_f)


def test_register_and_get() -> None:
    c = _StubConverter("url", "md")
    register(c)
    assert get("url", "md") is c


def test_get_raises_for_missing_pair() -> None:
    with pytest.raises(UnsupportedConversion):
        get("url", "pdf")


def test_duplicate_registration_raises() -> None:
    register(_StubConverter("url", "md"))
    with pytest.raises(ValueError):
        register(_StubConverter("url", "md"))


def test_outputs_for_returns_all_converters_matching_input_kind() -> None:
    a = _StubConverter("url", "md", "MD")
    b = _StubConverter("url", "txt", "TXT")
    c = _StubConverter("pdf_file", "md", "PDF-MD")
    register(a); register(b); register(c)
    result = outputs_for("url")
    assert set(result) == {a, b}


def test_outputs_for_returns_empty_list_when_no_match() -> None:
    assert outputs_for("docx_file") == []


def test_detect_url_from_text() -> None:
    assert detect_input_kind_from_text("https://example.com/x") == "url"
    assert detect_input_kind_from_text("  http://a.b/c  ") == "url"
    assert detect_input_kind_from_text("not a url") is None
    assert detect_input_kind_from_text("see https://a.b — it's cool") is None  # must be whole message


def test_detect_document_kind() -> None:
    FILE_EXT_TO_KIND["pdf"] = "pdf_file"
    try:
        assert detect_input_kind_from_document("paper.pdf") == "pdf_file"
        assert detect_input_kind_from_document("paper.PDF") == "pdf_file"
        assert detect_input_kind_from_document("unknown.xyz") is None
        assert detect_input_kind_from_document("") is None
    finally:
        FILE_EXT_TO_KIND.pop("pdf", None)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_registry.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/converters/base.py`**

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Source:
    """Input to a converter. Exactly one of `url` or `file_path` is populated."""
    url: str | None = None
    file_path: Path | None = None
    tg_file_id: str | None = None


@dataclass(frozen=True)
class ConversionResult:
    """Output of a converter — a single artifact ready for Telegram upload."""
    artifact_path: Path
    suggested_name: str
    mime_type: str


class Converter(ABC):
    input_kind: str
    output_format: str
    display_name: str

    @abstractmethod
    async def convert(self, source: Source) -> ConversionResult: ...
```

- [ ] **Step 4: Implement `app/converters/registry.py`**

```python
import re
from pathlib import Path

from app.converters.base import Converter
from app.util.errors import UnsupportedConversion

_CONVERTERS: dict[tuple[str, str], Converter] = {}

# Populated as file-based converters are added. v1 ships empty (URL only).
FILE_EXT_TO_KIND: dict[str, str] = {}

_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)


def register(converter: Converter) -> None:
    key = (converter.input_kind, converter.output_format)
    if key in _CONVERTERS:
        raise ValueError(f"Duplicate converter registration: {key}")
    _CONVERTERS[key] = converter


def outputs_for(input_kind: str) -> list[Converter]:
    return [c for (k, _), c in _CONVERTERS.items() if k == input_kind]


def get(input_kind: str, output_format: str) -> Converter:
    try:
        return _CONVERTERS[(input_kind, output_format)]
    except KeyError:
        raise UnsupportedConversion(input_kind, output_format) from None


def detect_input_kind_from_text(text: str) -> str | None:
    """Return 'url' if the whole message is a single http(s) URL; else None."""
    if not text:
        return None
    if _URL_RE.match(text.strip()):
        return "url"
    return None


def detect_input_kind_from_document(file_name: str) -> str | None:
    """Return the registered input_kind for the file's extension, if any."""
    if not file_name:
        return None
    ext = Path(file_name).suffix.lower().lstrip(".")
    return FILE_EXT_TO_KIND.get(ext)


def reset_for_tests() -> None:
    """Clear the registry. Test-only helper; do not call at runtime."""
    _CONVERTERS.clear()
    FILE_EXT_TO_KIND.clear()
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/unit/test_registry.py -v
```

Expected: 7 passed.

- [ ] **Step 6: Commit**

```bash
git add app/converters/base.py app/converters/registry.py tests/unit/test_registry.py
git commit -m "feat(converters): plug-in registry and input-kind detection"
```

---

## Task 9: URL→MD writer (front-matter + slug + zip packaging)

**Files:**
- Create: `app/converters/url_to_md/writer.py`
- Create: `tests/unit/test_writer.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_writer.py`:

```python
import zipfile
from pathlib import Path

import pytest

from app.converters.url_to_md.writer import (
    ExtractedPage,
    build_markdown,
    make_slug,
    package_zip,
)


def test_make_slug_converts_title_to_filename_friendly() -> None:
    assert make_slug("Hello, World!") == "hello-world"
    assert make_slug("  Spaces   everywhere  ") == "spaces-everywhere"
    assert make_slug("Привет мир") != ""  # transliterates or returns a sensible slug


def test_make_slug_truncates_long_titles() -> None:
    slug = make_slug("a" * 200, max_len=40)
    assert len(slug) <= 40


def test_make_slug_falls_back_when_empty() -> None:
    assert make_slug("") == "page"
    assert make_slug("!!!") == "page"


def test_build_markdown_emits_all_front_matter_fields() -> None:
    page = ExtractedPage(
        title="Example Title",
        author="Jane Doe",
        published="2025-11-14",
        site_name="Example Blog",
        source_url="https://example.com/a",
        html_body="<p>Hello</p>",
        images=[],
        truncated_images=0,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    assert md.startswith("---\n")
    assert 'title: "Example Title"' in md
    assert 'source: "https://example.com/a"' in md
    assert 'author: "Jane Doe"' in md
    assert 'published: "2025-11-14"' in md
    assert 'saved: "2026-04-23"' in md
    assert 'site_name: "Example Blog"' in md
    assert "\n---\n" in md
    # Body is below the front-matter and H1 title.
    assert "# Example Title" in md
    assert "Hello" in md  # markdownify converts <p>Hello</p> to 'Hello'


def test_build_markdown_omits_missing_optional_fields() -> None:
    page = ExtractedPage(
        title="T",
        author=None,
        published=None,
        site_name=None,
        source_url="https://x/y",
        html_body="<p>body</p>",
        images=[],
        truncated_images=0,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    assert "author:" not in md
    assert "published:" not in md
    assert "site_name:" not in md


def test_build_markdown_notes_truncated_images() -> None:
    page = ExtractedPage(
        title="T", author=None, published=None, site_name=None,
        source_url="https://x", html_body="<p>body</p>",
        images=[], truncated_images=5,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    assert "<!-- 5 additional images skipped" in md


def test_build_markdown_escapes_double_quotes_in_front_matter() -> None:
    page = ExtractedPage(
        title='She said "hi"',
        author=None, published=None, site_name=None,
        source_url="https://x", html_body="<p>b</p>",
        images=[], truncated_images=0,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    assert r'title: "She said \"hi\""' in md


def test_package_zip_contains_md_and_images(tmp_path: Path) -> None:
    page = ExtractedPage(
        title="My Article", author=None, published=None, site_name=None,
        source_url="https://x", html_body="<p>b</p>",
        images=[("images/abc1234.png", b"\x89PNG\r\n\x1a\n")],
        truncated_images=0,
    )
    md = build_markdown(page, saved_date="2026-04-23")
    zip_path = package_zip(page, md_content=md, out_dir=tmp_path)

    assert zip_path.exists()
    assert zip_path.suffix == ".zip"
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        assert "my-article.md" in names
        assert "images/abc1234.png" in names
        assert zf.read("my-article.md").decode() == md
        assert zf.read("images/abc1234.png") == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("title,expected_prefix", [
    ("Title / with slashes", "title-with-slashes"),
    ("dots.in.title", "dots-in-title"),
])
def test_slug_handles_special_chars(title: str, expected_prefix: str) -> None:
    assert make_slug(title).startswith(expected_prefix)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_writer.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/converters/url_to_md/writer.py`**

```python
import zipfile
from dataclasses import dataclass
from pathlib import Path

from markdownify import markdownify
from slugify import slugify


@dataclass(frozen=True)
class ExtractedPage:
    """Intermediate representation between the extractor and writer.

    `html_body` must already have image srcs rewritten to zip-local paths
    (e.g., 'images/abc1234.png'); the writer does not rewrite URLs.
    """
    title: str
    author: str | None
    published: str | None
    site_name: str | None
    source_url: str
    html_body: str
    images: list[tuple[str, bytes]]   # [(zip_local_path, content_bytes), ...]
    truncated_images: int


def make_slug(title: str, max_len: int = 80) -> str:
    """Produce a filename-safe slug. Falls back to 'page' when title is empty
    or becomes empty after slugification."""
    slug = slugify(title or "", max_length=max_len, word_boundary=True)
    return slug or "page"


def build_markdown(page: ExtractedPage, *, saved_date: str) -> str:
    """Assemble YAML front-matter + H1 title + body."""
    fm_lines: list[str] = ["---"]
    fm_lines.append(f'title: {_yaml_str(page.title)}')
    fm_lines.append(f'source: {_yaml_str(page.source_url)}')
    if page.author:
        fm_lines.append(f'author: {_yaml_str(page.author)}')
    if page.published:
        fm_lines.append(f'published: {_yaml_str(page.published)}')
    if page.site_name:
        fm_lines.append(f'site_name: {_yaml_str(page.site_name)}')
    fm_lines.append(f'saved: {_yaml_str(saved_date)}')
    fm_lines.append("---")

    body_md = markdownify(page.html_body, heading_style="ATX").strip()

    sections: list[str] = ["\n".join(fm_lines), "", f"# {page.title}", "", body_md]
    if page.truncated_images > 0:
        sections.extend(["", f"<!-- {page.truncated_images} additional images skipped (size limit) -->"])
    return "\n".join(sections) + "\n"


def package_zip(page: ExtractedPage, *, md_content: str, out_dir: Path) -> Path:
    """Write a zip file containing the .md at root + images/ folder. Returns its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = make_slug(page.title)
    zip_path = out_dir / f"{slug}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{slug}.md", md_content)
        for local_path, content in page.images:
            zf.writestr(local_path, content)
    return zip_path


def _yaml_str(value: str) -> str:
    """Quote a string for a single-line YAML scalar, escaping embedded quotes."""
    escaped = value.replace("\\", "\\\\").replace('"', r'\"')
    return f'"{escaped}"'
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_writer.py -v
```

Expected: all passed.

- [ ] **Step 5: Commit**

```bash
git add app/converters/url_to_md/writer.py tests/unit/test_writer.py
git commit -m "feat(url_to_md): markdown writer with front-matter and zip packaging"
```

---

## Task 10: URL→MD extractor (fetch + trafilatura + image pipeline)

**Files:**
- Create: `app/converters/url_to_md/extractor.py`
- Create: `tests/integration/fixtures/simple-article.html`
- Create: `tests/integration/fixtures/article-with-images.html`
- Create: `tests/integration/fixtures/empty-body.html`
- Create: `tests/integration/test_extractor.py`

- [ ] **Step 1: Create fixture HTML files**

Create `tests/integration/fixtures/simple-article.html`:

```html
<!DOCTYPE html>
<html><head>
<title>Simple Article</title>
<meta name="author" content="Alice Example">
<meta property="article:published_time" content="2025-11-14">
<meta property="og:site_name" content="Example Blog">
</head><body>
<article>
<h1>Simple Article</h1>
<p>This is the body of a simple article. It has enough text that trafilatura will consider it the main content block of the page and extract it cleanly without pulling in navigation or footer content.</p>
<p>Here is a second paragraph so there is plainly enough substance for the extractor to latch onto when deciding what the main content of this article actually is.</p>
</article>
<nav>SHOULD NOT APPEAR</nav>
<footer>SHOULD NOT APPEAR</footer>
</body></html>
```

Create `tests/integration/fixtures/article-with-images.html`:

```html
<!DOCTYPE html>
<html><head><title>Has Images</title></head><body>
<article>
<h1>Has Images</h1>
<p>An article paragraph that has enough length for trafilatura to treat it as real content, not noise — we need a sentence or two at least.</p>
<p>Image one below, followed by a second paragraph so the extractor keeps the img tag in the main body:</p>
<img src="https://img.example.test/a.png" alt="A">
<p>Another substantial paragraph here so the main-content heuristic stays confident about what constitutes the article body of this page we are testing.</p>
<img src="https://img.example.test/b.jpg" alt="B">
<p>And a final paragraph keeps the content heavy enough that extraction does not drop the images when pruning lightweight sections of the page.</p>
</article>
</body></html>
```

Create `tests/integration/fixtures/empty-body.html`:

```html
<!DOCTYPE html>
<html><head><title>Empty</title></head><body>
<div id="app"></div>
<script>/* SPA would render here */</script>
</body></html>
```

- [ ] **Step 2: Write the failing test**

Create `tests/integration/test_extractor.py`:

```python
from pathlib import Path

import httpx
import pytest
import respx

from app.converters.url_to_md.extractor import fetch_and_extract
from app.util.errors import (
    FetchFailed,
    NoContentExtracted,
    ResponseTooLarge,
)

FIXTURES = Path(__file__).parent / "fixtures"


async def _noop_ssrf(url: str) -> None:
    return None


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@respx.mock
async def test_fetch_and_extract_simple_article() -> None:
    respx.get("https://example.test/a").mock(
        return_value=httpx.Response(200, text=_read("simple-article.html"),
                                    headers={"content-type": "text/html"})
    )
    page = await fetch_and_extract(
        "https://example.test/a",
        max_html_bytes=1_000_000, max_image_bytes=1_000_000,
        max_images=10, max_zip_bytes=10_000_000,
        fetch_timeout=15, ssrf_validator=_noop_ssrf,
    )
    assert page.title == "Simple Article"
    assert page.author == "Alice Example"
    assert page.published == "2025-11-14"
    assert page.site_name == "Example Blog"
    assert page.source_url == "https://example.test/a"
    assert "SHOULD NOT APPEAR" not in page.html_body
    assert "simple article" in page.html_body.lower()
    assert page.images == []


@respx.mock
async def test_fetch_and_extract_downloads_and_rewrites_images() -> None:
    respx.get("https://example.test/x").mock(
        return_value=httpx.Response(200, text=_read("article-with-images.html"),
                                    headers={"content-type": "text/html"})
    )
    respx.get("https://img.example.test/a.png").mock(
        return_value=httpx.Response(200, content=b"\x89PNG-A-DATA",
                                    headers={"content-type": "image/png"})
    )
    respx.get("https://img.example.test/b.jpg").mock(
        return_value=httpx.Response(200, content=b"JPEG-B-DATA",
                                    headers={"content-type": "image/jpeg"})
    )
    page = await fetch_and_extract(
        "https://example.test/x",
        max_html_bytes=1_000_000, max_image_bytes=1_000_000,
        max_images=10, max_zip_bytes=10_000_000,
        fetch_timeout=15, ssrf_validator=_noop_ssrf,
    )
    # Both images downloaded and referenced from the rewritten body.
    assert len(page.images) == 2
    local_paths = {p for p, _ in page.images}
    for path in local_paths:
        assert path.startswith("images/")
        assert path.endswith(".png") or path.endswith(".jpg")
        assert path in page.html_body  # src rewritten to local
    assert page.truncated_images == 0


@respx.mock
async def test_image_cap_triggers_truncated_images() -> None:
    respx.get("https://example.test/x").mock(
        return_value=httpx.Response(200, text=_read("article-with-images.html"),
                                    headers={"content-type": "text/html"})
    )
    respx.get("https://img.example.test/a.png").mock(
        return_value=httpx.Response(200, content=b"\x89PNG", headers={"content-type": "image/png"})
    )
    respx.get("https://img.example.test/b.jpg").mock(
        return_value=httpx.Response(200, content=b"JPEG", headers={"content-type": "image/jpeg"})
    )
    page = await fetch_and_extract(
        "https://example.test/x",
        max_html_bytes=1_000_000, max_image_bytes=1_000_000,
        max_images=1, max_zip_bytes=10_000_000,
        fetch_timeout=15, ssrf_validator=_noop_ssrf,
    )
    assert len(page.images) == 1
    assert page.truncated_images == 1


@respx.mock
async def test_404_raises_fetch_failed_http() -> None:
    respx.get("https://example.test/404").mock(return_value=httpx.Response(404))
    with pytest.raises(FetchFailed) as exc:
        await fetch_and_extract(
            "https://example.test/404",
            max_html_bytes=1_000_000, max_image_bytes=1_000_000,
            max_images=10, max_zip_bytes=10_000_000,
            fetch_timeout=15, ssrf_validator=_noop_ssrf,
        )
    assert exc.value.kind == "http"
    assert exc.value.status == 404


@respx.mock
async def test_timeout_raises_fetch_failed_timeout() -> None:
    respx.get("https://example.test/slow").mock(side_effect=httpx.ReadTimeout("too slow"))
    with pytest.raises(FetchFailed) as exc:
        await fetch_and_extract(
            "https://example.test/slow",
            max_html_bytes=1_000_000, max_image_bytes=1_000_000,
            max_images=10, max_zip_bytes=10_000_000,
            fetch_timeout=15, ssrf_validator=_noop_ssrf,
        )
    assert exc.value.kind == "timeout"


@respx.mock
async def test_response_too_large_raises() -> None:
    oversized = "<html><body>" + "x" * 2_000 + "</body></html>"
    respx.get("https://example.test/big").mock(
        return_value=httpx.Response(200, text=oversized, headers={"content-type": "text/html"})
    )
    with pytest.raises(ResponseTooLarge):
        await fetch_and_extract(
            "https://example.test/big",
            max_html_bytes=1_000, max_image_bytes=1_000_000,
            max_images=10, max_zip_bytes=10_000_000,
            fetch_timeout=15, ssrf_validator=_noop_ssrf,
        )


@respx.mock
async def test_empty_body_raises_no_content_extracted() -> None:
    respx.get("https://example.test/spa").mock(
        return_value=httpx.Response(200, text=_read("empty-body.html"),
                                    headers={"content-type": "text/html"})
    )
    with pytest.raises(NoContentExtracted):
        await fetch_and_extract(
            "https://example.test/spa",
            max_html_bytes=1_000_000, max_image_bytes=1_000_000,
            max_images=10, max_zip_bytes=10_000_000,
            fetch_timeout=15, ssrf_validator=_noop_ssrf,
        )
```

- [ ] **Step 3: Run test to verify it fails**

```bash
uv run pytest tests/integration/test_extractor.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 4: Implement `app/converters/url_to_md/extractor.py`**

```python
import hashlib
from collections.abc import Awaitable, Callable
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura
from bs4 import BeautifulSoup

from app.converters.url_to_md.writer import ExtractedPage
from app.util.errors import FetchFailed, NoContentExtracted, ResponseTooLarge

SsrfValidator = Callable[[str], Awaitable[None]]

_IMAGE_EXT_BY_CT = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/svg+xml": "svg",
}


async def fetch_and_extract(
    url: str,
    *,
    max_html_bytes: int,
    max_image_bytes: int,
    max_images: int,
    max_zip_bytes: int,
    fetch_timeout: int,
    ssrf_validator: SsrfValidator,
) -> ExtractedPage:
    """Fetch URL, extract main content, download images, rewrite srcs. Returns ExtractedPage.

    Raises one of: FetchFailed, ResponseTooLarge, NoContentExtracted.
    The caller is responsible for wrapping this in SSRF validation (passed as `ssrf_validator`)
    which is also re-invoked on every redirect hop below.
    """
    html = await _fetch_html(url, max_html_bytes, fetch_timeout, ssrf_validator)

    extracted = trafilatura.extract(
        html, output_format="html", with_metadata=True,
        include_images=True, include_links=True,
    )
    if not extracted:
        raise NoContentExtracted(f"trafilatura returned empty for {url!r}")

    metadata = trafilatura.extract_metadata(html)
    title = (metadata.title if metadata else None) or _fallback_title(html) or "Untitled"
    author = metadata.author if metadata else None
    published = metadata.date if metadata else None
    site_name = metadata.sitename if metadata else None

    rewritten_body, images, truncated = await _process_images(
        extracted_html=extracted,
        page_url=url,
        max_image_bytes=max_image_bytes,
        max_images=max_images,
        max_zip_bytes=max_zip_bytes,
        fetch_timeout=fetch_timeout,
        ssrf_validator=ssrf_validator,
    )

    return ExtractedPage(
        title=title, author=author, published=published, site_name=site_name,
        source_url=url, html_body=rewritten_body,
        images=images, truncated_images=truncated,
    )


async def _fetch_html(
    url: str, max_bytes: int, timeout: int, ssrf_validator: SsrfValidator
) -> str:
    """Fetch HTML with size cap, manual redirect loop (re-validating SSRF each hop)."""
    current_url = url
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        for _ in range(5):  # max 5 redirects
            await ssrf_validator(current_url)
            try:
                async with client.stream("GET", current_url) as resp:
                    if 300 <= resp.status_code < 400 and "location" in resp.headers:
                        current_url = urljoin(current_url, resp.headers["location"])
                        continue
                    if resp.status_code >= 400:
                        raise FetchFailed(kind="http", status=resp.status_code)
                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in resp.aiter_bytes(chunk_size=16 * 1024):
                        total += len(chunk)
                        if total > max_bytes:
                            raise ResponseTooLarge(
                                f"response exceeded {max_bytes} bytes"
                            )
                        chunks.append(chunk)
                    return b"".join(chunks).decode(
                        resp.encoding or "utf-8", errors="replace"
                    )
            except httpx.TimeoutException as e:
                raise FetchFailed(kind="timeout") from e
            except httpx.TransportError as e:
                raise FetchFailed(kind="network") from e
        raise FetchFailed(kind="http", status=None)  # too many redirects


async def _process_images(
    *,
    extracted_html: str,
    page_url: str,
    max_image_bytes: int,
    max_images: int,
    max_zip_bytes: int,
    fetch_timeout: int,
    ssrf_validator: SsrfValidator,
) -> tuple[str, list[tuple[str, bytes]], int]:
    soup = BeautifulSoup(extracted_html, "html.parser")
    img_tags = soup.find_all("img")
    images: list[tuple[str, bytes]] = []
    total_bytes = 0
    truncated = 0

    async with httpx.AsyncClient(timeout=fetch_timeout, follow_redirects=True) as client:
        for tag in img_tags:
            src = tag.get("src", "")
            if not src:
                continue
            absolute = urljoin(page_url, src)
            if len(images) >= max_images:
                truncated += 1
                tag.decompose()
                continue
            try:
                await ssrf_validator(absolute)
            except Exception:
                truncated += 1
                tag.decompose()
                continue
            try:
                resp = await client.get(absolute)
                resp.raise_for_status()
            except (httpx.HTTPError, httpx.TransportError):
                truncated += 1
                tag.decompose()
                continue
            if len(resp.content) > max_image_bytes:
                truncated += 1
                tag.decompose()
                continue
            if total_bytes + len(resp.content) > max_zip_bytes:
                truncated += 1
                tag.decompose()
                continue

            ext = _ext_for(resp.headers.get("content-type", ""), absolute)
            name_hash = hashlib.sha1(absolute.encode()).hexdigest()[:8]
            local_path = f"images/{name_hash}.{ext}"
            images.append((local_path, resp.content))
            total_bytes += len(resp.content)
            tag["src"] = local_path

    return str(soup), images, truncated


def _ext_for(content_type: str, url: str) -> str:
    ct = content_type.split(";")[0].strip().lower()
    if ct in _IMAGE_EXT_BY_CT:
        return _IMAGE_EXT_BY_CT[ct]
    path = urlparse(url).path
    if "." in path:
        return path.rsplit(".", 1)[-1].lower()[:5] or "bin"
    return "bin"


def _fallback_title(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    return None
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/integration/test_extractor.py -v
```

Expected: all passed. If trafilatura's extraction of a fixture differs, the HTML fixtures may need a longer `<p>` to clear trafilatura's content-length heuristics — adjust fixtures, not the production code.

- [ ] **Step 6: Commit**

```bash
git add app/converters/url_to_md/extractor.py tests/integration/fixtures/ tests/integration/test_extractor.py
git commit -m "feat(url_to_md): fetch + trafilatura extract + image download pipeline"
```

---

## Task 11: URL→MD converter class + registration

**Files:**
- Modify: `app/converters/url_to_md/__init__.py`
- Modify: `app/converters/__init__.py`
- Create: `tests/integration/test_url_to_md_converter.py`

- [ ] **Step 1: Write the failing test**

Create `tests/integration/test_url_to_md_converter.py`:

```python
import zipfile
from pathlib import Path
from unittest.mock import patch

import httpx
import respx

from app.converters.base import Source
from app.converters.url_to_md import UrlToMdConverter


async def _noop_ssrf(url: str) -> None:
    return None


@respx.mock
async def test_converter_happy_path_produces_zip(tmp_path: Path) -> None:
    respx.get("https://example.test/a").mock(
        return_value=httpx.Response(200, text="""
<html><head><title>Test Post</title></head><body>
<article>
<h1>Test Post</h1>
<p>Paragraph with enough content so trafilatura treats this as the main content of the article we are testing today and keeps it.</p>
<p>Second paragraph for good measure to keep the extractor happy and confident this page has real article content to extract.</p>
</article>
</body></html>
""", headers={"content-type": "text/html"})
    )
    converter = UrlToMdConverter()
    with patch("app.converters.url_to_md.validate_url", _noop_ssrf), \
         patch("app.converters.url_to_md._temp_root", return_value=tmp_path):
        result = await converter.convert(Source(url="https://example.test/a"))

    assert result.mime_type == "application/zip"
    assert result.artifact_path.exists()
    assert result.suggested_name.endswith(".zip")

    with zipfile.ZipFile(result.artifact_path) as zf:
        md_name = next(n for n in zf.namelist() if n.endswith(".md"))
        md = zf.read(md_name).decode()
        assert "title: \"Test Post\"" in md
        assert "source: \"https://example.test/a\"" in md
        assert "# Test Post" in md


def test_converter_is_registered() -> None:
    # Importing the package triggered registration via side effect.
    from app.converters.registry import get
    c = get("url", "md")
    assert c.input_kind == "url"
    assert c.output_format == "md"
    assert c.display_name == "Markdown (.md)"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/integration/test_url_to_md_converter.py -v
```

Expected: FAIL (both tests — no `UrlToMdConverter`, no registration).

- [ ] **Step 3: Implement `app/converters/url_to_md/__init__.py`**

Replace `app/converters/url_to_md/__init__.py`:

```python
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.converters.base import Converter, ConversionResult, Source
from app.converters.registry import register
from app.converters.url_to_md.extractor import fetch_and_extract
from app.converters.url_to_md.writer import build_markdown, make_slug, package_zip
from app.util.errors import ConversionError
from app.util.ssrf import validate_url


def _temp_root() -> Path:
    """Where conversion artefacts land. Patched in tests to redirect to tmp_path."""
    return Path(Settings().temp_dir)


class UrlToMdConverter(Converter):
    input_kind = "url"
    output_format = "md"
    display_name = "Markdown (.md)"

    async def convert(self, source: Source) -> ConversionResult:
        if source.url is None:
            raise ConversionError("UrlToMdConverter requires source.url")

        settings = Settings()
        page = await fetch_and_extract(
            source.url,
            max_html_bytes=settings.max_html_bytes,
            max_image_bytes=settings.max_image_bytes,
            max_images=settings.max_images_per_page,
            max_zip_bytes=settings.max_zip_bytes,
            fetch_timeout=settings.fetch_timeout_seconds,
            ssrf_validator=validate_url,
        )

        saved_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        md = build_markdown(page, saved_date=saved_date)

        out_dir = _temp_root() / f"conv-{saved_date}"
        zip_path = package_zip(page, md_content=md, out_dir=out_dir)

        slug = make_slug(page.title)
        return ConversionResult(
            artifact_path=zip_path,
            suggested_name=f"{slug}.zip",
            mime_type="application/zip",
        )


register(UrlToMdConverter())
```

- [ ] **Step 4: Update `app/converters/__init__.py` to trigger registration**

Replace `app/converters/__init__.py`:

```python
"""Converter packages. Each sub-package self-registers on import."""
from . import url_to_md  # noqa: F401  — side-effect import
# future: from . import pdf_to_md, docx_to_md, ...
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/integration/test_url_to_md_converter.py -v
```

Expected: 2 passed. If the happy-path test fails because `Settings()` raises (missing env), the `_should_use_settings` guard handles it — but the test also sets env via `patch`. If needed, add a `conftest.py` env-loading fixture (see Task 16 where we finalize main.py).

- [ ] **Step 6: Commit**

```bash
git add app/converters/url_to_md/__init__.py app/converters/__init__.py tests/integration/test_url_to_md_converter.py
git commit -m "feat(url_to_md): converter class wiring extractor + writer, self-registers"
```

---

## Task 12: Concurrency tracker

**Files:**
- Create: `app/bot/concurrency.py`
- Create: `tests/unit/test_concurrency.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_concurrency.py`:

```python
import asyncio

import pytest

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
    # Still not idle (user 2 active)
    assert await t.wait_idle(timeout=0.1) is False
    t.end(2)
    assert await t.wait_idle(timeout=0.1) is True


async def test_end_is_safe_when_user_not_active() -> None:
    t = ConcurrencyTracker()
    t.end(99)  # no raise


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

    asyncio.create_task(_release_soon())
    assert await t.wait_idle(timeout=1.0) is True
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_concurrency.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/bot/concurrency.py`**

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_concurrency.py -v
```

Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add app/bot/concurrency.py tests/unit/test_concurrency.py
git commit -m "feat(bot): ConcurrencyTracker for per-user serialization and shutdown gate"
```

---

## Task 13: Access middleware

**Files:**
- Create: `app/bot/middleware/access.py`
- Create: `tests/bot/test_access_middleware.py`

- [ ] **Step 1: Write the failing test**

Create `tests/bot/test_access_middleware.py`:

```python
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.bot.middleware.access import AccessMiddleware
from app.bot.concurrency import ConcurrencyTracker
from app.storage import allowlist
from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "m.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


def _event(user_id: int, *, text: str | None = "hi") -> SimpleNamespace:
    msg = SimpleNamespace(
        from_user=SimpleNamespace(id=user_id),
        text=text,
        answer=AsyncMock(),
    )
    return msg


@pytest.fixture
def concurrency() -> ConcurrencyTracker:
    return ConcurrencyTracker()


async def test_admin_passes_without_quota_check(db, concurrency) -> None:
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock(return_value="ok")
    event = _event(100)
    result = await mw(handler, event, {})
    assert result == "ok"
    handler.assert_awaited_once()
    event.answer.assert_not_awaited()


async def test_allowlisted_passes(db, concurrency) -> None:
    await allowlist.add(db, user_id=50, added_by=100, now_iso="x")
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock(return_value="ok")
    result = await mw(handler, _event(50), {})
    assert result == "ok"


async def test_public_user_under_quota_passes_and_increments(db, concurrency) -> None:
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock(return_value="ok")
    await mw(handler, _event(50), {})
    await mw(handler, _event(50), {})
    from app.storage import quota
    assert await quota.get_usage(db, user_id=50, day_utc="2026-04-23") == 2


async def test_public_user_at_quota_is_rejected(db, concurrency) -> None:
    from app.storage import quota
    for _ in range(5):
        await quota.increment(db, user_id=50, day_utc="2026-04-23")
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock()
    event = _event(50)
    result = await mw(handler, event, {})
    assert result is None
    handler.assert_not_awaited()
    event.answer.assert_awaited_once()
    assert "daily limit" in event.answer.await_args.args[0].lower()


async def test_help_and_start_bypass_middleware(db, concurrency) -> None:
    from app.storage import quota
    for _ in range(5):
        await quota.increment(db, user_id=50, day_utc="2026-04-23")
    mw = AccessMiddleware(db=db, admin_user_id=100, quota_per_day=5, concurrency=concurrency,
                          now=lambda: datetime(2026, 4, 23, tzinfo=timezone.utc))
    handler = AsyncMock(return_value="ok")
    for cmd in ("/start", "/help"):
        event = _event(50, text=cmd)
        result = await mw(handler, event, {})
        assert result == "ok"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/bot/test_access_middleware.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/bot/middleware/access.py`**

```python
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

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

        # Bypass for start/help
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
            if isinstance(event, Message):
                await event.answer(
                    f"Daily limit reached ({self._quota_per_day}/day). "
                    f"Resets at 00:00 UTC in ~{hours_to_reset}h. "
                    "Ask the admin for unlimited access."
                )
            return None

        await quota.increment(self._db, user_id=user_id, day_utc=day)
        return await handler(event, data)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/bot/test_access_middleware.py -v
```

Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add app/bot/middleware/access.py tests/bot/test_access_middleware.py
git commit -m "feat(bot): access middleware enforcing allowlist and daily quota"
```

---

## Task 14: UI keyboard builders + start/help handlers

**Files:**
- Create: `app/bot/ui.py`
- Create: `app/bot/handlers/start.py`
- Create: `tests/bot/test_start_handler.py`
- Create: `tests/unit/test_ui.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/test_ui.py`:

```python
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
```

Create `tests/bot/test_start_handler.py`:

```python
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.bot.handlers.start import handle_help, handle_start


async def test_start_greets_and_shows_user_id() -> None:
    msg = SimpleNamespace(
        from_user=SimpleNamespace(id=42, first_name="Alice"),
        answer=AsyncMock(),
    )
    await handle_start(msg)
    msg.answer.assert_awaited_once()
    reply = msg.answer.await_args.args[0]
    assert "42" in reply
    assert "Alice" in reply or "hi" in reply.lower() or "welcome" in reply.lower()


async def test_help_lists_usage() -> None:
    msg = SimpleNamespace(answer=AsyncMock())
    await handle_help(msg)
    msg.answer.assert_awaited_once()
    reply = msg.answer.await_args.args[0]
    assert "url" in reply.lower()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/test_ui.py tests/bot/test_start_handler.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/bot/ui.py`**

```python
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
```

- [ ] **Step 4: Implement `app/bot/handlers/start.py`**

```python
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
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/unit/test_ui.py tests/bot/test_start_handler.py -v
```

Expected: 4 passed.

- [ ] **Step 6: Commit**

```bash
git add app/bot/ui.py app/bot/handlers/start.py tests/unit/test_ui.py tests/bot/test_start_handler.py
git commit -m "feat(bot): UI keyboard builder and start/help handlers"
```

---

## Task 15: Convert handler (message → keyboard; callback → convert + upload)

**Files:**
- Create: `app/bot/handlers/convert.py`
- Create: `tests/bot/test_convert_handler.py`

- [ ] **Step 1: Write the failing test**

Create `tests/bot/test_convert_handler.py`:

```python
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.bot.concurrency import ConcurrencyTracker
from app.bot.handlers.convert import handle_callback, handle_message
from app.converters.base import ConversionResult, Source
from app.converters.registry import register, reset_for_tests
from app.util.errors import (
    BlockedUrl,
    FetchFailed,
    InvalidUrl,
    NoContentExtracted,
    ResponseTooLarge,
)


@pytest.fixture(autouse=True)
def _clean():
    """Save-and-restore the registry and pending-URL state around each test."""
    from app.bot.handlers.convert import _pending_urls
    from app.converters.registry import FILE_EXT_TO_KIND as F
    from app.converters.registry import _CONVERTERS as C
    saved_c, saved_f, saved_p = dict(C), dict(F), dict(_pending_urls)
    C.clear(); F.clear(); _pending_urls.clear()
    yield
    C.clear(); F.clear(); _pending_urls.clear()
    C.update(saved_c); F.update(saved_f); _pending_urls.update(saved_p)


class _FakeConverter:
    input_kind = "url"
    output_format = "md"
    display_name = "Markdown (.md)"

    def __init__(self, result: ConversionResult | Exception) -> None:
        self._result = result

    async def convert(self, source: Source) -> ConversionResult:
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _msg(text: str = "https://example.com/x") -> MagicMock:
    m = MagicMock()
    m.text = text
    m.from_user = SimpleNamespace(id=1)
    m.answer = AsyncMock()
    m.answer_document = AsyncMock()
    m.chat = SimpleNamespace(id=99)
    return m


async def test_non_url_message_is_ignored() -> None:
    msg = _msg(text="hello world")
    concurrency = ConcurrencyTracker()
    await handle_message(msg, concurrency=concurrency)
    msg.answer.assert_not_awaited()


async def test_url_message_replies_with_output_format_keyboard() -> None:
    register(_FakeConverter(ConversionResult(Path("/tmp/x"), "x.zip", "application/zip")))
    msg = _msg(text="https://example.com/x")
    concurrency = ConcurrencyTracker()
    await handle_message(msg, concurrency=concurrency)
    msg.answer.assert_awaited_once()
    kwargs = msg.answer.await_args.kwargs
    assert "reply_markup" in kwargs
    kb = kwargs["reply_markup"]
    labels = [b.text for r in kb.inline_keyboard for b in r]
    assert "Markdown (.md)" in labels


async def test_concurrent_message_from_same_user_is_rejected() -> None:
    register(_FakeConverter(ConversionResult(Path("/tmp/x"), "x.zip", "application/zip")))
    msg = _msg()
    concurrency = ConcurrencyTracker()
    concurrency.begin(1)
    await handle_message(msg, concurrency=concurrency)
    reply = msg.answer.await_args.args[0]
    assert "already converting" in reply.lower()


async def test_callback_runs_converter_and_uploads(tmp_path: Path) -> None:
    zip_path = tmp_path / "result.zip"
    zip_path.write_bytes(b"PK\x03\x04")  # minimal zip-ish bytes
    register(_FakeConverter(ConversionResult(zip_path, "result.zip", "application/zip")))

    cb = MagicMock()
    cb.data = "conv:url:md"
    cb.from_user = SimpleNamespace(id=1)
    cb.message = MagicMock()
    cb.message.answer_document = AsyncMock()
    cb.message.edit_text = AsyncMock()
    cb.answer = AsyncMock()
    cb.bot = MagicMock()

    # Stash the URL keyed by (chat_id, user_id) via the helper
    from app.bot.handlers.convert import _pending_urls
    _pending_urls[(cb.from_user.id,)] = "https://example.com/x"

    with patch("app.bot.handlers.convert.FSInputFile", return_value="FSFILE"):
        await handle_callback(cb, concurrency=ConcurrencyTracker())

    cb.message.edit_text.assert_awaited()
    cb.message.answer_document.assert_awaited_once()


@pytest.mark.parametrize("exc,phrase", [
    (InvalidUrl("bad"), "valid http"),
    (BlockedUrl("blocked"), "non-public"),
    (FetchFailed(kind="dns"), "resolve"),
    (FetchFailed(kind="timeout"), "too long"),
    (FetchFailed(kind="http", status=404), "404"),
    (FetchFailed(kind="http", status=502), "502"),
    (ResponseTooLarge("too big"), "too large"),
    (NoContentExtracted("empty"), "extract"),
])
async def test_callback_maps_errors_to_user_messages(exc: Exception, phrase: str) -> None:
    register(_FakeConverter(exc))

    cb = MagicMock()
    cb.data = "conv:url:md"
    cb.from_user = SimpleNamespace(id=1)
    cb.message = MagicMock()
    cb.message.answer_document = AsyncMock()
    cb.message.edit_text = AsyncMock()
    cb.answer = AsyncMock()

    from app.bot.handlers.convert import _pending_urls
    _pending_urls[(cb.from_user.id,)] = "https://example.com/x"

    await handle_callback(cb, concurrency=ConcurrencyTracker())

    calls = [c.args[0].lower() for c in cb.message.edit_text.await_args_list]
    assert any(phrase.lower() in txt for txt in calls), f"Expected {phrase!r} in messages, got {calls}"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/bot/test_convert_handler.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/bot/handlers/convert.py`**

```python
import logging
from typing import Any

from aiogram.types import CallbackQuery, FSInputFile, Message

from app.bot.concurrency import ConcurrencyTracker
from app.bot.ui import build_output_format_keyboard, parse_callback_data
from app.converters import registry
from app.converters.base import Source
from app.util.errors import (
    BlockedUrl,
    ConversionError,
    FetchFailed,
    InvalidUrl,
    NoContentExtracted,
    ResponseTooLarge,
    UnsupportedConversion,
    UploadFailed,
)

logger = logging.getLogger(__name__)

# user_id -> pending URL awaiting output-format selection.
# A single-process, single-entry mapping: if the user sends a new URL before
# tapping a button, the new URL overwrites the pending one (acceptable UX).
_pending_urls: dict[tuple[int], str] = {}  # keyed as (user_id,) for test-friendly patching


async def handle_message(message: Message, *, concurrency: ConcurrencyTracker) -> None:
    """Entry point for all non-command text messages."""
    if message.from_user is None or not message.text:
        return

    user_id = message.from_user.id
    text = message.text.strip()

    # Input-kind detection — in v1 only URL is recognised.
    kind = registry.detect_input_kind_from_text(text)
    if kind is None:
        # Not an obvious input; silently ignore (keeps noise down for chatter).
        return

    if concurrency.is_active(user_id):
        await message.answer("Already converting — please wait until the current job finishes.")
        return

    options = registry.outputs_for(kind)
    if not options:
        await message.answer("No converters are available for this input type right now.")
        return

    _pending_urls[(user_id,)] = text
    kb = build_output_format_keyboard(
        input_kind=kind,
        options=[(c.output_format, c.display_name) for c in options],
    )
    await message.answer("Choose output format:", reply_markup=kb)


async def handle_callback(callback: CallbackQuery, *, concurrency: ConcurrencyTracker) -> None:
    """Output-format button tap — runs the converter and uploads the artifact."""
    if callback.from_user is None or callback.data is None or callback.message is None:
        await callback.answer()
        return

    user_id = callback.from_user.id
    parsed = parse_callback_data(callback.data)
    if parsed is None:
        await callback.answer()
        return
    input_kind, output_format = parsed

    url = _pending_urls.pop((user_id,), None)
    if url is None:
        await callback.answer("This request expired — please send the URL again.", show_alert=True)
        return

    if not concurrency.begin(user_id):
        await callback.answer("Already converting — please wait.", show_alert=True)
        return

    try:
        await callback.answer()  # acknowledge the button tap
        progress = callback.message
        await progress.edit_text("Converting…")

        try:
            converter = registry.get(input_kind, output_format)
        except UnsupportedConversion:
            await progress.edit_text("That conversion isn't supported.")
            return

        try:
            result = await converter.convert(Source(url=url))
        except ConversionError as e:
            await progress.edit_text(_user_message_for(e))
            return
        except Exception:
            logger.exception("Unexpected error converting user_id=%s url=%s", user_id, url)
            await progress.edit_text("Something went wrong. The error has been logged.")
            return

        try:
            await progress.edit_text("Done. Uploading…")
            await progress.answer_document(
                document=FSInputFile(str(result.artifact_path), filename=result.suggested_name),
            )
        except Exception as e:
            logger.exception("Upload failed for user_id=%s", user_id)
            await progress.edit_text(_user_message_for(UploadFailed(str(e))))
    finally:
        concurrency.end(user_id)


def _user_message_for(exc: Exception) -> str:
    if isinstance(exc, InvalidUrl):
        return "That doesn't look like a valid http(s) URL."
    if isinstance(exc, BlockedUrl):
        return "That URL resolves to a non-public address and was blocked."
    if isinstance(exc, FetchFailed):
        if exc.kind == "dns":
            return "Couldn't resolve the domain. Is the URL correct?"
        if exc.kind == "timeout":
            return "The page took too long to respond (>15s). Try a different URL."
        if exc.kind == "network":
            return "Network error while fetching the page. Try again."
        if exc.kind == "http":
            if exc.status == 404:
                return "The page returned 404 — check the URL."
            if exc.status and exc.status >= 500:
                return f"The server returned {exc.status}. Try again later."
            return f"Couldn't fetch the page (HTTP {exc.status})."
        return "Couldn't fetch the page."
    if isinstance(exc, ResponseTooLarge):
        return "Page is too large (>10MB). Can't process."
    if isinstance(exc, NoContentExtracted):
        return ("Couldn't extract main content from this page. It might be JS-heavy "
                "or a non-article URL. (Rendered-page support is planned.)")
    if isinstance(exc, UploadFailed):
        return "Couldn't deliver the file to Telegram. Please try again."
    return "Something went wrong. The error has been logged."
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/bot/test_convert_handler.py -v
```

Expected: all parametrized and regular tests pass.

- [ ] **Step 5: Commit**

```bash
git add app/bot/handlers/convert.py tests/bot/test_convert_handler.py
git commit -m "feat(bot): convert handler — URL detection, format selection, error mapping"
```

---

## Task 16: Admin handlers (`/allow`, `/revoke`, `/allowed`, `/stats`)

**Files:**
- Create: `app/bot/handlers/admin.py`
- Create: `tests/bot/test_admin_handlers.py`

- [ ] **Step 1: Write the failing test**

Create `tests/bot/test_admin_handlers.py`:

```python
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.bot.handlers.admin import handle_allow, handle_allowed, handle_revoke, handle_stats
from app.storage import allowlist, quota
from app.storage.db import Database


@pytest.fixture
async def db(tmp_path: Path):
    db = Database(str(tmp_path / "adm.db"))
    await db.connect()
    await db.migrate()
    try:
        yield db
    finally:
        await db.close()


def _msg(user_id: int, text: str) -> SimpleNamespace:
    return SimpleNamespace(
        from_user=SimpleNamespace(id=user_id),
        text=text,
        answer=AsyncMock(),
    )


async def test_non_admin_allow_is_silent(db) -> None:
    msg = _msg(user_id=50, text="/allow 42")
    await handle_allow(msg, db=db, admin_user_id=100)
    msg.answer.assert_not_awaited()
    assert await allowlist.contains(db, 42) is False


async def test_admin_allow_adds_user(db) -> None:
    now = lambda: datetime(2026, 4, 23, 12, 0, tzinfo=timezone.utc)
    msg = _msg(user_id=100, text="/allow 42")
    await handle_allow(msg, db=db, admin_user_id=100, now=now)
    assert await allowlist.contains(db, 42) is True
    msg.answer.assert_awaited_once()
    assert "42" in msg.answer.await_args.args[0]


async def test_admin_allow_rejects_bad_syntax(db) -> None:
    msg = _msg(user_id=100, text="/allow not-a-number")
    await handle_allow(msg, db=db, admin_user_id=100)
    msg.answer.assert_awaited_once()
    assert "usage" in msg.answer.await_args.args[0].lower()


async def test_admin_revoke_removes_user(db) -> None:
    await allowlist.add(db, user_id=42, added_by=100, now_iso="x")
    msg = _msg(user_id=100, text="/revoke 42")
    await handle_revoke(msg, db=db, admin_user_id=100)
    assert await allowlist.contains(db, 42) is False
    reply = msg.answer.await_args.args[0]
    assert "42" in reply or "removed" in reply.lower()


async def test_admin_revoke_not_on_list(db) -> None:
    msg = _msg(user_id=100, text="/revoke 99")
    await handle_revoke(msg, db=db, admin_user_id=100)
    assert "not" in msg.answer.await_args.args[0].lower()


async def test_admin_allowed_lists_users(db) -> None:
    await allowlist.add(db, user_id=10, added_by=100, now_iso="2026-04-23T10:00:00Z")
    await allowlist.add(db, user_id=20, added_by=100, now_iso="2026-04-23T11:00:00Z")
    msg = _msg(user_id=100, text="/allowed")
    await handle_allowed(msg, db=db, admin_user_id=100)
    reply = msg.answer.await_args.args[0]
    assert "10" in reply and "20" in reply


async def test_admin_allowed_empty_list(db) -> None:
    msg = _msg(user_id=100, text="/allowed")
    await handle_allowed(msg, db=db, admin_user_id=100)
    assert "no" in msg.answer.await_args.args[0].lower() or "empty" in msg.answer.await_args.args[0].lower()


async def test_admin_stats_shows_today(db) -> None:
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    await quota.increment(db, user_id=1, day_utc="2026-04-23")
    await quota.increment(db, user_id=2, day_utc="2026-04-23")
    await allowlist.add(db, user_id=99, added_by=100, now_iso="x")
    now = lambda: datetime(2026, 4, 23, 12, 0, tzinfo=timezone.utc)
    msg = _msg(user_id=100, text="/stats")
    await handle_stats(msg, db=db, admin_user_id=100, now=now)
    reply = msg.answer.await_args.args[0]
    assert "3" in reply                # total conversions today
    assert "2" in reply                # unique users
    assert "1" in reply                # allowlist size
    assert "2026-04-23" in reply
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/bot/test_admin_handlers.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/bot/handlers/admin.py`**

```python
from collections.abc import Callable
from datetime import datetime, timezone

from aiogram.types import Message

from app.storage import allowlist
from app.storage.db import Database


def _is_admin(msg: Message, admin_user_id: int) -> bool:
    return msg.from_user is not None and msg.from_user.id == admin_user_id


async def handle_allow(
    message: Message,
    *,
    db: Database,
    admin_user_id: int,
    now: Callable[[], datetime] | None = None,
) -> None:
    if not _is_admin(message, admin_user_id):
        return
    now = now or (lambda: datetime.now(timezone.utc))
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        await message.answer("Usage: /allow <user_id>")
        return
    target = int(parts[1])
    await allowlist.add(
        db, user_id=target, added_by=admin_user_id,
        now_iso=now().strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    await message.answer(f"Added {target} to allowlist.")


async def handle_revoke(
    message: Message, *, db: Database, admin_user_id: int,
) -> None:
    if not _is_admin(message, admin_user_id):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        await message.answer("Usage: /revoke <user_id>")
        return
    target = int(parts[1])
    removed = await allowlist.remove(db, target)
    if removed:
        await message.answer(f"Removed {target} from allowlist.")
    else:
        await message.answer(f"{target} is not on the allowlist.")


async def handle_allowed(
    message: Message, *, db: Database, admin_user_id: int,
) -> None:
    if not _is_admin(message, admin_user_id):
        return
    entries = await allowlist.list_all(db)
    if not entries:
        await message.answer("Allowlist is empty.")
        return
    lines = [f"{e['user_id']}  (added {e['added_at_utc']})" for e in entries]
    await message.answer("Allowlisted users:\n" + "\n".join(lines))


async def handle_stats(
    message: Message,
    *,
    db: Database,
    admin_user_id: int,
    now: Callable[[], datetime] | None = None,
) -> None:
    if not _is_admin(message, admin_user_id):
        return
    now = now or (lambda: datetime.now(timezone.utc))
    today = now().strftime("%Y-%m-%d")

    total_row = await db.fetch_one(
        "SELECT COALESCE(SUM(count), 0) AS total FROM quota_usage WHERE day_utc = ?", today
    )
    total = int(total_row["total"]) if total_row else 0

    unique_row = await db.fetch_one(
        "SELECT COUNT(DISTINCT user_id) AS n FROM quota_usage WHERE day_utc = ?", today
    )
    unique = int(unique_row["n"]) if unique_row else 0

    allow_row = await db.fetch_one("SELECT COUNT(*) AS n FROM allowlist")
    allow_count = int(allow_row["n"]) if allow_row else 0

    top_rows = await db.fetch_all(
        "SELECT user_id, count FROM quota_usage WHERE day_utc = ? "
        "ORDER BY count DESC LIMIT 3",
        today,
    )
    top_lines = [f"  {r['user_id']} ({r['count']})" for r in top_rows] or ["  (none)"]

    await message.answer(
        f"Today (UTC {today}):\n"
        f"  total conversions: {total}\n"
        f"  unique users: {unique}\n"
        f"  allowlist: {allow_count} users\n"
        f"  top users:\n" + "\n".join(top_lines)
    )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/bot/test_admin_handlers.py -v
```

Expected: all passed.

- [ ] **Step 5: Commit**

```bash
git add app/bot/handlers/admin.py tests/bot/test_admin_handlers.py
git commit -m "feat(bot): admin commands /allow /revoke /allowed /stats"
```

---

## Task 17: Dispatcher wiring + main entrypoint + graceful shutdown

**Files:**
- Create: `app/bot/dispatcher.py`
- Create: `app/main.py`
- Create: `tests/unit/test_dispatcher.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_dispatcher.py`:

```python
from pathlib import Path

import pytest

from app.bot.concurrency import ConcurrencyTracker
from app.bot.dispatcher import build_dispatcher
from app.config import Settings
from app.storage.db import Database


@pytest.fixture
async def wired(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "fake:token")
    monkeypatch.setenv("ADMIN_USER_ID", "100")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "b.db"))
    db = Database(str(tmp_path / "b.db"))
    await db.connect()
    await db.migrate()
    settings = Settings()
    tracker = ConcurrencyTracker()
    dp = build_dispatcher(db=db, settings=settings, concurrency=tracker)
    try:
        yield dp
    finally:
        await db.close()


def test_dispatcher_has_message_and_callback_handlers(wired) -> None:
    """Smoke test — build_dispatcher wires at least one of each."""
    assert wired.message.handlers, "expected at least one message handler"
    assert wired.callback_query.handlers, "expected at least one callback handler"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_dispatcher.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/bot/dispatcher.py`**

```python
from aiogram import Dispatcher, F
from aiogram.filters import Command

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

    # /start and /help — bypass middleware's quota check (middleware lets them
    # through); admin commands — middleware still runs for the admin user but
    # lets them through because user_id == admin_user_id.
    dp.message.register(start_h.handle_start, Command("start"))
    dp.message.register(start_h.handle_help, Command("help"))

    async def _allow(m):
        await admin_h.handle_allow(m, db=db, admin_user_id=settings.admin_user_id)
    async def _revoke(m):
        await admin_h.handle_revoke(m, db=db, admin_user_id=settings.admin_user_id)
    async def _allowed(m):
        await admin_h.handle_allowed(m, db=db, admin_user_id=settings.admin_user_id)
    async def _stats(m):
        await admin_h.handle_stats(m, db=db, admin_user_id=settings.admin_user_id)
    dp.message.register(_allow, Command("allow"))
    dp.message.register(_revoke, Command("revoke"))
    dp.message.register(_allowed, Command("allowed"))
    dp.message.register(_stats, Command("stats"))

    async def _msg(m):
        await convert_h.handle_message(m, concurrency=concurrency)
    dp.message.register(_msg, F.text & ~F.text.startswith("/"))

    async def _cb(cb):
        await convert_h.handle_callback(cb, concurrency=concurrency)
    dp.callback_query.register(_cb, F.data.startswith("conv:"))

    return dp
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_dispatcher.py -v
```

Expected: 1 passed.

- [ ] **Step 5: Implement `app/main.py`**

Create `app/main.py`:

```python
import asyncio
import logging
import signal
from datetime import datetime, timedelta, timezone

from aiogram import Bot

from app.bot.concurrency import ConcurrencyTracker
from app.bot.dispatcher import build_dispatcher
from app.config import Settings
from app.converters import url_to_md  # noqa: F401 — trigger registration
from app.storage import quota
from app.storage.db import Database

logger = logging.getLogger(__name__)


async def _prune_old_quota(db: Database) -> None:
    cutoff = (datetime.now(timezone.utc).date() - timedelta(days=7)).isoformat()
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
        try:
            loop.add_signal_handler(sig, _request_stop)
        except NotImplementedError:
            # Windows doesn't support add_signal_handler for SIGTERM; skip.
            pass

    polling_task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))

    try:
        await stop_event.wait()
    finally:
        logger.info("Stopping polling…")
        await dp.stop_polling()
        try:
            await asyncio.wait_for(polling_task, timeout=5)
        except asyncio.TimeoutError:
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
```

- [ ] **Step 6: Verify the module is at least importable**

```bash
uv run python -c "import app.main"
```

Expected: no output (success).

- [ ] **Step 7: Commit**

```bash
git add app/bot/dispatcher.py app/main.py tests/unit/test_dispatcher.py
git commit -m "feat(app): dispatcher wiring, main entrypoint, graceful shutdown"
```

---

## Task 18: Docker image + compose

**Files:**
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `uv.lock` (via `uv lock`)

- [ ] **Step 1: Generate the lockfile**

```bash
uv lock
```

Expected: creates `uv.lock` in the repo root.

- [ ] **Step 2: Write `Dockerfile`**

Create `Dockerfile`:

```dockerfile
FROM python:3.12-slim AS builder
WORKDIR /build
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv export --no-dev --format requirements-txt > requirements.txt

FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data /tmp/any-to-any \
    && chown app:app /data /tmp/any-to-any
COPY --from=builder /build/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app:app app/ ./app/
USER app
CMD ["python", "-m", "app.main"]
```

- [ ] **Step 3: Write `docker-compose.yml`**

Create `docker-compose.yml`:

```yaml
services:
  bot:
    build: .
    restart: unless-stopped
    env_file: .env
    volumes:
      - bot-data:/data
      - bot-tmp:/tmp/any-to-any
    mem_limit: 512m
    cpus: 1.0

volumes:
  bot-data:
  bot-tmp:
```

- [ ] **Step 4: Verify the image builds**

```bash
docker build -t tatg-bot:dev .
```

Expected: build succeeds. Image size should be <300MB.

- [ ] **Step 5: Commit**

```bash
git add Dockerfile docker-compose.yml uv.lock
git commit -m "build: Docker image and compose configuration"
```

---

## Task 19: README + CI workflow

**Files:**
- Create: `README.md`
- Create: `.github/workflows/ci.yml`

- [ ] **Step 1: Write `README.md`**

Create `README.md`:

````markdown
# Telegram Any-to-Any Bot

A Telegram bot that converts URLs to Markdown (as a zip with locally-saved images). Built to be extended with additional converters via a small plug-in system.

## v1 scope

- One converter: **URL → Markdown (.md + images/, zipped)**
- Public bot with 5 conversions/day quota; admin can grant unlimited access via allowlist
- Static HTML extraction (no headless browser — JS-heavy SPAs may not render)

## Quick start

```bash
cp .env.example .env
# Fill in TELEGRAM_BOT_TOKEN (from @BotFather) and ADMIN_USER_ID (your Telegram id)
docker compose up --build -d
docker compose logs -f bot
```

## Local development

```bash
cp .env.example .env
uv sync
uv run pytest
uv run python -m app.main
```

## Admin commands (admin only, silent for non-admins)

| Command | Purpose |
|---|---|
| `/allow <user_id>` | Grant unlimited access to a user. |
| `/revoke <user_id>` | Remove from allowlist. |
| `/allowed` | List allowlisted users. |
| `/stats` | Today's conversion volume. |

Users get their own Telegram user ID by running `/start` — they can share it to request allowlist access.

## Configuration

See `.env.example`. Relevant knobs:

- `QUOTA_PER_DAY` (default 5): per-user daily conversion limit.
- `MAX_HTML_BYTES`, `MAX_IMAGE_BYTES`, `MAX_ZIP_BYTES`: size caps.
- `FETCH_TIMEOUT_SECONDS` (default 15): HTTP fetch timeout.

## Architecture

See `docs/superpowers/specs/2026-04-23-url-to-md-bot-design.md` for the full design.

Adding a new converter requires creating one package under `app/converters/`, subclassing `Converter`, and calling `register(...)`.

## Tests

```bash
uv run pytest
```

Unit, integration (respx-mocked HTTP), and bot handler tests. No end-to-end tests against real Telegram; manual smoke test on deploy.
````

- [ ] **Step 2: Write the CI workflow**

Create `.github/workflows/ci.yml`:

```yaml
name: CI
on:
  push:
    branches: ["**"]
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install uv
        run: pip install uv
      - name: Install deps
        run: uv sync
      - name: Lint
        run: uv run ruff check .
      - name: Typecheck
        run: uv run mypy app
      - name: Test
        run: uv run pytest -q
```

- [ ] **Step 3: Run the full test suite + lint + typecheck locally**

```bash
uv run ruff check .
uv run mypy app
uv run pytest -q
```

Expected: all green. Fix any lint/mypy issues inline — common fixes: missing type annotations on test helpers, unused imports.

- [ ] **Step 4: Commit**

```bash
git add README.md .github/workflows/ci.yml
git commit -m "docs: README and CI workflow"
```

---

## Task 20: End-to-end manual smoke test

**Files:** none (manual verification)

- [ ] **Step 1: Create a bot and grab credentials**

Open Telegram, message `@BotFather`, send `/newbot`, pick a display name and username, copy the token.

Find your own Telegram user ID: message `@userinfobot`, copy the numeric ID.

- [ ] **Step 2: Configure `.env`**

```bash
cp .env.example .env
# Edit .env: paste token and admin user id.
```

- [ ] **Step 3: Bring up the bot**

```bash
docker compose up --build -d
docker compose logs -f bot
```

Expected log line: `Start polling` or similar aiogram startup message within a few seconds.

- [ ] **Step 4: Verify `/start` reply**

In Telegram, open a chat with your bot and send `/start`. Expect: greeting message including your user ID.

- [ ] **Step 5: Verify URL → zip conversion**

Send `https://en.wikipedia.org/wiki/Markdown` to the bot.

Expected: bot replies with an inline button `Markdown (.md)`. Tap it. Bot replies "Converting…", then uploads a zip file.

Download the zip and inspect: it should contain a `.md` file with YAML front-matter and an `images/` folder with at least one image.

- [ ] **Step 6: Verify SSRF block**

Send `http://127.0.0.1:8080/` to the bot. Tap the button. Expect: error message "That URL resolves to a non-public address and was blocked."

- [ ] **Step 7: Verify quota**

From a non-admin Telegram account (ask a friend, or use a second account), hit the bot 6 times with valid URLs in one UTC day. Expect: the 6th attempt replies with "Daily limit reached (5/day)…"

- [ ] **Step 8: Verify admin commands**

From the admin account:
- `/allow <friend-id>` → "Added … to allowlist"
- `/allowed` → lists the friend
- `/stats` → reasonable numbers
- `/revoke <friend-id>` → "Removed … from allowlist"

- [ ] **Step 9: Verify graceful restart**

Tap the button on a slow page (e.g., a large article), then while "Converting…" is shown, run `docker compose restart bot`. Expect: the in-flight conversion completes (or you see a brief "Upload failed" message if shutdown interrupts — both are acceptable for manual smoke, but logs should show the shutdown waited for the concurrency event).

- [ ] **Step 10: Commit a brief smoke-test note (optional)**

If anything unexpected happened, open a GitHub issue with reproduction steps. Otherwise, no artefact to commit.

---

## Done

At this point the bot is functional end-to-end. Future plans (each its own design → plan cycle): PDF→MD converter, DOCX→MD, headless-browser fallback for JS-rendered pages, web admin UI, structured logging.
