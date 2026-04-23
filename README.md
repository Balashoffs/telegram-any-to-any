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
