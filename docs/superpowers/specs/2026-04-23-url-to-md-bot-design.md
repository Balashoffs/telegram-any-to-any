# Telegram Any-to-Any Bot — Design (v1: URL → Markdown)

**Date:** 2026-04-23
**Scope:** Overall bot shell + first converter (URL page → Markdown with local images). Architecture is explicitly extensible so future converters plug in without restructuring.

## Decisions Summary

| Area | Decision |
|---|---|
| UX entry flow | Auto-detect input type → inline-button prompt for output format |
| Output delivery | Zip archive: `{slug}.md` + `images/` folder, images referenced locally |
| Content extraction | Static fetch (httpx) + trafilatura (main-content) + markdownify. No headless browser in v1. |
| Access control | Public bot with allowlist escalation |
| Quota | 5 conversions / day for non-allowlisted users, resets at 00:00 UTC |
| Allowlist management | Dynamic via admin commands (`/allow`, `/revoke`, `/allowed`) |
| Markdown shape | YAML front-matter (title, source, author?, published?, saved) + body |
| Filename | Slugified page title, timestamp fallback |
| Deployment | Docker + docker-compose |
| Converter plug-in pattern | Registry + abstract `Converter` base class (explicit plug-in system) |

## Stack

- Python 3.12+
- **aiogram 3.x** — async Telegram bot framework
- **httpx** — async HTTP client
- **trafilatura** — main-content extraction
- **markdownify** — HTML → Markdown
- **beautifulsoup4** — `<img>` rewriting in extracted HTML
- **python-slugify** — filename slugification
- **aiosqlite** — async SQLite for quota + allowlist
- **pydantic-settings** — typed env-var config
- **uv** — dependency resolution / lockfile
- Dev: pytest, pytest-asyncio, respx, ruff, mypy

## Module Layout

```
telegram-any-to-any/
├─ app/
│  ├─ __init__.py
│  ├─ main.py                  # composition root: config → storage → bot → run
│  ├─ config.py                # env var loading (pydantic-settings)
│  ├─ bot/
│  │  ├─ dispatcher.py         # aiogram router wiring
│  │  ├─ handlers/
│  │  │  ├─ start.py           # /start, /help
│  │  │  ├─ convert.py         # input detection → output-format buttons → run
│  │  │  └─ admin.py           # /allow, /revoke, /allowed, /stats
│  │  ├─ middleware/
│  │  │  ├─ access.py          # allowlist/quota gate before handlers
│  │  │  └─ logging.py
│  │  └─ ui.py                 # inline-keyboard builders
│  ├─ converters/
│  │  ├─ __init__.py           # side-effect imports of each converter package
│  │  ├─ base.py               # Converter ABC, Source, ConversionResult
│  │  ├─ registry.py           # registry + dispatcher + input-kind detection
│  │  └─ url_to_md/
│  │     ├─ __init__.py        # registers the converter
│  │     ├─ extractor.py       # fetch + trafilatura + image collection
│  │     └─ writer.py          # front-matter + MD assembly + zip packaging
│  ├─ storage/
│  │  ├─ db.py                 # aiosqlite connection, schema migrations
│  │  ├─ quota.py              # per-user daily counter, UTC reset
│  │  └─ allowlist.py          # CRUD for allowed user IDs
│  └─ util/
│     ├─ ssrf.py               # URL validation (block internal IPs, schemes)
│     └─ errors.py             # typed exceptions
├─ tests/
│  ├─ unit/
│  ├─ integration/
│  └─ bot/
├─ Dockerfile
├─ docker-compose.yml
├─ pyproject.toml
├─ .env.example
└─ README.md
```

## Conversion Flow (Happy Path)

1. User sends a message containing a URL.
2. **Access middleware** reads `user_id`:
   - If `user_id == ADMIN_USER_ID` → pass (admin implicitly allowlisted).
   - Else if allowlisted → pass.
   - Else check today's quota; if under limit → increment & pass; if at limit → reply "Daily limit reached, resets at 00:00 UTC in Nh Mm. Ask the admin for unlimited access." and stop.
3. **Convert handler** runs input-kind detection on the message → `input_kind = "url"`.
4. Handler queries the registry for converters accepting `url` → gets the list of `(output_format, Converter)` pairs. Sends an inline keyboard with one button per output format (v1: `[ Markdown (.md) ]`). Even with one option, the button is shown for UX consistency.
5. User taps button. Bot replies with a "Converting…" progress message and adds `user_id` to in-memory concurrency set (rejecting parallel conversions from the same user with "Already converting — please wait.").
6. Dispatcher calls `UrlToMdConverter.convert(Source(url=...))`:
   1. SSRF check on URL (scheme whitelist + IP resolution against blocklist).
   2. Fetch HTML with httpx (timeout 15s, max 10MB; redirects followed manually with SSRF re-check each hop, max 5 hops).
   3. `trafilatura.extract(..., output_format="html", with_metadata=True)` → extracted main content + metadata (title, author, date, site name).
   4. Parse extracted HTML with beautifulsoup4, find `<img>` tags, download each image (timeout 5s, max 5MB each, max 20 images, abort remaining when 40MB aggregate reached).
   5. Rewrite image `src` to `images/<sha1[:8]>.<ext>`.
   6. `markdownify` the rewritten HTML → MD body.
   7. Assemble YAML front-matter (title, source, author?, published?, saved) + body.
   8. Package zip: `{slug}.md` at root + `images/` folder. Return `ConversionResult`.
7. Handler edits progress message to "Done" and uploads zip as a Telegram document.
8. On any failure, handler catches typed exceptions and replies with the corresponding user-facing message (see Error Handling).
9. `finally`: remove `user_id` from concurrency set; delete temp dir.

## Converter Plug-in Contract

### `app/converters/base.py`

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Source:
    """Input to a converter. Only one of `url` or `file_path` is populated."""
    url: str | None = None
    file_path: Path | None = None
    tg_file_id: str | None = None   # opaque passthrough for file-based converters

@dataclass(frozen=True)
class ConversionResult:
    """Output — a single artifact ready for Telegram upload."""
    artifact_path: Path
    suggested_name: str
    mime_type: str

class Converter(ABC):
    input_kind: str                 # "url", "pdf_file", "docx_file", ...
    output_format: str              # "md", "txt", "pdf", ...
    display_name: str               # button label, e.g., "Markdown (.md)"

    @abstractmethod
    async def convert(self, source: Source) -> ConversionResult: ...
```

### `app/converters/registry.py`

```python
_CONVERTERS: dict[tuple[str, str], Converter] = {}

FILE_EXT_TO_KIND: dict[str, str] = {}   # v1: empty (only URL input)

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
        raise UnsupportedConversion(input_kind, output_format)

URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)

def detect_input_kind(message: Message) -> str | None:
    if message.document:
        ext = Path(message.document.file_name or "").suffix.lower().lstrip(".")
        return FILE_EXT_TO_KIND.get(ext)
    if message.text and URL_RE.match(message.text.strip()):
        return "url"
    return None
```

### Registration

Each converter package self-registers at import time. `app/converters/url_to_md/__init__.py` ends with `register(UrlToMdConverter())`. `app/converters/__init__.py` contains side-effect imports of each converter package so registration fires at startup:

```python
from . import url_to_md   # noqa: F401  — side-effect import
# future: from . import pdf_to_md, docx_to_md, ...
```

### Adding a Future Converter

1. Create `app/converters/<name>/__init__.py` implementing `Converter` and calling `register(...)`.
2. Add one line to `app/converters/__init__.py`.
3. Add one entry to `FILE_EXT_TO_KIND` (file-input converters only).

No other file changes.

## Access Control, Quota, Admin

### SQLite schema (auto-created on startup)

```sql
CREATE TABLE IF NOT EXISTS allowlist (
    user_id      INTEGER PRIMARY KEY,
    added_by     INTEGER NOT NULL,
    added_at_utc TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS quota_usage (
    user_id   INTEGER NOT NULL,
    day_utc   TEXT    NOT NULL,    -- 'YYYY-MM-DD'
    count     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day_utc)
);
CREATE INDEX IF NOT EXISTS idx_quota_day ON quota_usage(day_utc);
```

Startup task prunes `quota_usage` rows older than 7 days.

### Access Middleware

Runs before every handler except `/start` and `/help`:

1. `user_id = event.from_user.id`
2. If `user_id == ADMIN_USER_ID` → pass.
3. If `allowlist.contains(user_id)` → pass.
4. `today = utcnow().date().isoformat()`
5. `used = quota.get(user_id, today)` (0 if no row)
6. If `used >= QUOTA_PER_DAY` → reply limit-reached message and stop.
7. `quota.increment(user_id, today)` — atomic `INSERT ... ON CONFLICT DO UPDATE`.
8. Pass to handler.

**Policy:** quota is incremented *before* conversion runs — failed conversions still count. Rationale: prevents free retries of expensive failure modes.

**Per-user concurrency:** in-memory `set[int]` of users currently converting, plus an `asyncio.Event` set whenever the set becomes empty. Second message from the same user during conversion → "Already converting — please wait." Single-process-only tracking is fine for v1 (single container); if we ever run multiple replicas, this moves to SQLite or Redis.

### Admin Commands

Gated on `user_id == ADMIN_USER_ID`. Non-admins invoking these get silent no-op (don't telegraph admin command existence).

| Command | Behavior |
|---|---|
| `/allow <user_id>` | Adds to allowlist. Replies "Added {id}". |
| `/revoke <user_id>` | Removes. Replies "Removed {id}" or "Not on list". |
| `/allowed` | Lists all allowlisted users with `added_at_utc`. |
| `/stats` | Today's total conversions, unique users, allowlist size, top 3 users by volume. |

### SSRF Guard (`app/util/ssrf.py`)

Called inside `UrlToMdConverter.convert` before any fetch, and re-called on each redirect hop:

1. Parse URL. Scheme must be `http` or `https`. Else → `InvalidUrl`.
2. Resolve hostname via `socket.getaddrinfo` (both A and AAAA).
3. For each resolved IP, reject if:
   - IPv4 loopback (127/8), private (10/8, 172.16/12, 192.168/16), link-local (169.254/16, incl. AWS/GCP metadata).
   - IPv6 loopback (::1), link-local (fe80::/10), ULA (fc00::/7).
   - Multicast / reserved.
4. All IPs pass → allow.
5. Redirects: httpx auto-follow disabled; manual loop up to 5 hops, each re-runs steps 1-3.

### Size & Timeout Caps

| Limit | Value |
|---|---|
| HTML fetch timeout | 15s total |
| HTML response size | 10 MB (streaming abort) |
| Per-image timeout | 5s |
| Per-image size | 5 MB |
| Images per page | 20 |
| Zip size | 40 MB |

Over-limit images are skipped; skipped count noted in MD as HTML comment: `<!-- N additional images skipped (size limit) -->`.

## Configuration

### `.env.example`

```
TELEGRAM_BOT_TOKEN=replace-with-bot-token-from-BotFather
ADMIN_USER_ID=replace-with-your-telegram-user-id
QUOTA_PER_DAY=5
LOG_LEVEL=INFO
# All other settings take sensible defaults; override here if needed.
```

### `app/config.py`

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

settings = Settings()
```

Single settings instance. No scattered env-var reads.

## Deployment

### Dockerfile (multi-stage)

```dockerfile
FROM python:3.12-slim AS builder
WORKDIR /build
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv export --no-dev --format requirements-txt > requirements.txt

FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 app
COPY --from=builder /build/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app:app app/ ./app/
USER app
CMD ["python", "-m", "app.main"]
```

### docker-compose.yml

```yaml
services:
  bot:
    build: .
    restart: unless-stopped
    env_file: .env
    volumes:
      - bot-data:/data            # SQLite db (persistent)
      - bot-tmp:/tmp/any-to-any   # conversion scratch (disposable)
    mem_limit: 512m
    cpus: 1.0

volumes:
  bot-data:
  bot-tmp:
```

Two volumes chosen over one-with-subdirs to make lifecycle explicit: `bot-data` is precious, `bot-tmp` can be wiped between runs.

### pyproject.toml

```toml
[project]
name = "telegram-any-to-any"
version = "0.1.0"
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
dev = ["pytest>=8.3", "pytest-asyncio>=0.24", "respx>=0.21", "ruff", "mypy"]
```

### Local dev

```bash
cp .env.example .env          # fill in token + admin id
uv sync
uv run python -m app.main
```

Or `docker compose up --build`.

### Logging

Plain single-line text, stdout only:

```python
logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
```

Docker captures; `docker compose logs -f bot` is the monitoring story for v1. JSON/structured logging deferred until there's a log aggregator.

### Graceful shutdown

On SIGTERM, aiogram stops accepting new updates. Shutdown then waits (up to 30s) for the concurrency set to become empty — awaiting the `asyncio.Event` described in "Per-user concurrency" — before closing the httpx client and SQLite connection. This prevents stranding a user mid-zip when Docker restarts the container.

### No migrations framework

Schema is 2 tables; `CREATE TABLE IF NOT EXISTS` is enough. Alembic deferred until a non-additive change is needed.

## Error Handling

### Typed exceptions (`app/util/errors.py`)

```python
class ConversionError(Exception): ...
class InvalidUrl(ConversionError): ...
class BlockedUrl(ConversionError): ...
class FetchFailed(ConversionError):
    def __init__(self, kind: Literal["dns","http","timeout","network"],
                 status: int | None = None): ...
class ResponseTooLarge(ConversionError): ...
class NoContentExtracted(ConversionError): ...
class UploadFailed(ConversionError): ...
class UnsupportedConversion(ConversionError): ...
```

### User-facing error map (sole place that knows messages: `convert.py`)

| Exception | Telegram reply |
|---|---|
| `InvalidUrl` | "That doesn't look like a valid http(s) URL." |
| `BlockedUrl` | "That URL resolves to a non-public address and was blocked." |
| `FetchFailed(kind="dns")` | "Couldn't resolve the domain. Is the URL correct?" |
| `FetchFailed(kind="http", status=404)` | "The page returned 404 — check the URL." |
| `FetchFailed(kind="http", status=5xx)` | "The server returned {status}. Try again later." |
| `FetchFailed(kind="http", other status)` | "Couldn't fetch the page (HTTP {status})." |
| `FetchFailed(kind="timeout")` | "The page took too long to respond (>15s). Try a different URL." |
| `FetchFailed(kind="network")` | "Network error while fetching the page. Try again." |
| `ResponseTooLarge` | "Page is too large (>10MB). Can't process." |
| `NoContentExtracted` | "Couldn't extract main content from this page. It might be JS-heavy or a non-article URL. (Rendered-page support is planned.)" |
| `UploadFailed` | "Couldn't deliver the file to Telegram. Please try again." |
| Any other `Exception` | "Something went wrong. The error has been logged." — full trace logged with `user_id` and URL. |

### Robustness invariants

- Every I/O has a timeout (HTTP, image fetch, SQLite).
- Temp dirs use `tempfile.TemporaryDirectory` — guaranteed cleanup on exception.
- Zip assembled in temp file; on upload failure, deleted in `finally`.
- SQLite writes atomic (`INSERT ... ON CONFLICT DO UPDATE`).
- Graceful shutdown awaits in-flight conversions before closing resources.

## Testing

### Layout

```
tests/
├─ unit/                    # pure functions, no I/O
│  ├─ test_ssrf.py          # exhaustive IP/scheme matrix, redirect re-check
│  ├─ test_registry.py      # register / lookup / dup detect / detect_input_kind
│  ├─ test_writer.py        # extracted HTML + metadata → correct zip contents
│  ├─ test_quota.py         # increment, day rollover (frozen time), prune
│  └─ test_allowlist.py     # add/remove/list, in-memory SQLite
├─ integration/             # converter + mocked HTTP (respx)
│  ├─ fixtures/
│  │  ├─ simple-article.html
│  │  ├─ article-with-images.html
│  │  └─ empty-body.html
│  └─ test_url_to_md.py     # real trafilatura + markdownify, mocked httpx
└─ bot/                     # aiogram MockedBot
   ├─ test_access_middleware.py
   ├─ test_convert_handler.py
   └─ test_admin_handlers.py
```

### Coverage requirements

- Every typed exception branch has a test that raises it and asserts the user-facing message.
- Every admin command has a success test + a non-admin-silent test.
- Access middleware: allowlisted-pass, quota-pass-and-increment, quota-reject, admin-bypass.

### Not tested in v1

- End-to-end against real Telegram (manual smoke test on deploy).
- Live internet page fetches (respx fixtures cover the same ground).
- Docker-compose bring-up (one manual run after first build).

### CI

Single GitHub Actions workflow on push: `pytest`, `ruff check`, `mypy`.

## Out of Scope (v1 — Future Work)

- Headless-browser fallback for JS-rendered pages (Playwright).
- File-input converters (PDF, DOCX, EPUB, etc.) — the plug-in system supports them; v1 ships only the URL converter.
- Output formats other than Markdown.
- Web admin UI.
- Multi-language UI (v1 English only).
- Log aggregation / structured logging.
- Alembic migrations.
- Rate-limit beyond daily quota (e.g., burst limiting).
