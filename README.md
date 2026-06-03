# TrumpCall

Fetches Trump-related news from the last 24 hours, uses Claude to extract market-moving data, and sends a formatted summary via Telegram.

## Setup

1. **Create a Telegram bot:**
   - Open Telegram, message `@BotFather`
   - Send `/newbot`, follow prompts, copy the bot token

2. **Get your chat ID:**
   - Message your new bot (send anything)
   - Visit `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates`
   - Find `"chat":{"id":123456789}` — that number is your chat ID

3. **Configure environment:**

```bash
cp .env.example .env
```

Fill in `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_IDS` (comma-separated for multiple recipients), `ANTHROPIC_API_KEY`, and `NEWS_API_KEY`.

4. **Install dependencies:**

```bash
pip install -r requirements.txt
```

## Local Test (Mac)

```bash
python test_run.py
```

This runs the full pipeline immediately: fetch → analyze → format → send via Telegram.

## Production (Docker)

On your Ubuntu server:

```bash
docker compose up -d
```

The container runs a cron job at **8:00 AM CST, Monday–Friday**. Check logs with:

```bash
docker compose logs -f
```

To rebuild after changes:

```bash
docker compose up -d --build
```
