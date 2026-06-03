# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

TrumpCall is a Python pipeline that fetches Trump-related news (last 24h) via NewsAPI, uses the Anthropic API (Claude Sonnet) to extract and categorize market-moving data, and sends a formatted summary via Telegram Bot.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run the full pipeline locally (requires .env with real keys)
python test_run.py

# Production deployment (Ubuntu server)
docker compose up -d

# Rebuild after code changes
docker compose up -d --build

# Check production logs
docker compose logs -f
```

## Architecture

**Single-file pipeline (`app.py`)** with five stages:

1. **Fetch** — `fetch_trump_news()` calls NewsAPI `/v2/everything` for Trump articles from the last 24h
2. **Analyze** — `analyze_with_claude()` sends concatenated article text to Claude with a system prompt that returns structured JSON in three buckets: `market_movers`, `contextual_mentions`, `irrelevant_noise`
3. **Format** — `format_sms()` renders movers and contextual items as a concise bulleted message (noise is excluded)
4. **Send** — `send_telegram()` delivers via Telegram Bot API to configured chat IDs
5. **Orchestrate** — `run_pipeline()` chains all stages

**`test_run.py`** loads `.env` via `python-dotenv` then calls `run_pipeline()`.

**Docker stack** uses an in-container cron job (`crontab` file) scheduled for 8:00 AM CST Mon–Fri. The `Dockerfile` CMD writes environment variables to `/app/.env` so cron can access them, then starts `cron` in foreground.

## Environment Variables

All secrets live in `.env` (never committed). See `.env.example` for the template:
- `TELEGRAM_BOT_TOKEN` — Bot token from @BotFather
- `TELEGRAM_CHAT_IDS` — Comma-separated Telegram chat IDs
- `ANTHROPIC_API_KEY` — Anthropic API key
- `NEWS_API_KEY` — NewsAPI.org key

## Key Details

- Claude model is hardcoded as `claude-sonnet-4-20250514` in `app.py`
- NewsAPI free tier limits to 100 requests/day and articles up to 30 days old
- Telegram message limit is 4096 chars; messages are well under that
- Docker container timezone is set to `America/Chicago` (CST)
- Cron schedule `0 13 * * 1-5` = 8:00 AM CST in UTC
