import os
import json
import logging
from datetime import datetime, timedelta, timezone

import requests
import anthropic

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

NEWSAPI_HEADLINES_URL = "https://newsapi.org/v2/top-headlines"
NEWSAPI_EVERYTHING_URL = "https://newsapi.org/v2/everything"
CLAUDE_MODEL = "claude-sonnet-4-20250514"
MAX_ARTICLES = 30
MAX_ARTICLE_CHARS = 1500


def fetch_trump_news() -> list[dict]:
    """Fetch Trump-related articles from the last 24 hours via NewsAPI."""
    api_key = os.environ["NEWS_API_KEY"]

    query = (
        '"Trump said" OR "Trump announced" OR "Trump threatened" '
        'OR "Trump calls" OR "Trump targets" OR "Trump signed" '
        'OR "Trump executive order" OR "Truth Social"'
    )

    # Fetch top headlines first (most relevant, curated)
    headlines_resp = requests.get(
        NEWSAPI_HEADLINES_URL,
        params={"q": "Trump", "language": "en", "pageSize": MAX_ARTICLES, "apiKey": api_key},
        timeout=30,
    )
    headlines_resp.raise_for_status()
    headlines = headlines_resp.json().get("articles", [])
    log.info("Fetched %d top headlines", len(headlines))

    # Supplement with everything endpoint filtered for Trump's own statements
    everything_resp = requests.get(
        NEWSAPI_EVERYTHING_URL,
        params={
            "q": query,
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": MAX_ARTICLES,
            "apiKey": api_key,
        },
        timeout=30,
    )
    everything_resp.raise_for_status()
    everything = everything_resp.json().get("articles", [])
    log.info("Fetched %d articles from everything endpoint", len(everything))

    # Merge and deduplicate by title, headlines first
    seen_titles = set()
    articles = []
    for art in headlines + everything:
        title = art.get("title", "")
        if title and title not in seen_titles:
            seen_titles.add(title)
            articles.append(art)
        if len(articles) >= MAX_ARTICLES:
            break

    log.info("Total unique articles: %d", len(articles))
    return articles


def build_articles_text(articles: list[dict]) -> str:
    """Concatenate articles into a single text block for Claude."""
    parts = []
    for i, art in enumerate(articles, 1):
        title = art.get("title") or ""
        desc = art.get("description") or ""
        content = (art.get("content") or "")[:MAX_ARTICLE_CHARS]
        source = art.get("source", {}).get("name", "Unknown")
        published = art.get("publishedAt", "")

        parts.append(
            f"[Article {i}]\n"
            f"Source: {source}\n"
            f"Published: {published}\n"
            f"Title: {title}\n"
            f"Description: {desc}\n"
            f"Content: {content}\n"
        )
    return "\n---\n".join(parts)


SYSTEM_PROMPT = """\
You are a financial newsletter editor focused on TRUMP'S OWN WORDS and their market impact.

Your job: Extract what Trump HIMSELF said, posted, signed, or announced — direct quotes, \
Truth Social posts, press statements, rally remarks, executive orders. Then identify which \
specific companies, tickers, sectors, or policies he named or targeted.

CRITICAL FILTERING RULES:
- ONLY include items where Trump personally said, posted, or signed something
- The "catalyst" field MUST quote or closely paraphrase Trump's own words (e.g. "Trump said...", "Trump posted on Truth Social...", "Trump signed executive order...")
- EXCLUDE: third-party commentary about Trump, analyst opinions, general news that merely mentions Trump, other people's reactions to Trump
- If an article is just news happening during Trump's presidency but he didn't directly say or do anything, it goes in irrelevant_noise

Categorize each Trump statement into one of four buckets:
1. "market_movers" — Trump directly named a company, threatened a sector, or announced tariffs. HIGH immediate impact.
2. "executive_orders" — Trump signed, issued, or announced an executive order or presidential memorandum. Direct policy action with regulatory/legal force.
3. "contextual_macro" — Trump commented on broad economic policy, trade relations, or industry trends without naming specific companies. MEDIUM impact.
4. "irrelevant_noise" — General news mentioning Trump where he didn't personally make a market-relevant statement.

For items in market_movers, executive_orders, and contextual_macro, provide ALL fields:
- "tickers": relevant stock ticker symbols (e.g. ["$AAPL", "$DELL", "$DJT"])
- "headline": clear, concise headline
- "catalyst": 1 sentence quoting/paraphrasing what Trump said or did
- "direction": "Bullish", "Bearish", or "Neutral"
- "direction_reason": brief explanation of expected market reaction
- "horizon": "Short Term", "Mid Term", or "Long Term"
- "risk_level": "Low", "Medium", or "High"
- "risk_reason": 1-4 word reason

For irrelevant_noise, only provide "headline" and "summary".

Return ONLY valid JSON (no markdown, no code fences):
{
  "market_movers": [
    {"tickers": ["$XXX"], "headline": "...", "catalyst": "Trump said...", "direction": "Bearish", "direction_reason": "...", "horizon": "Short Term", "risk_level": "High", "risk_reason": "..."}
  ],
  "executive_orders": [
    {"tickers": ["$XXX"], "headline": "...", "catalyst": "Trump signed executive order...", "direction": "Bearish", "direction_reason": "...", "horizon": "Mid Term", "risk_level": "High", "risk_reason": "..."}
  ],
  "contextual_macro": [
    {"tickers": ["$XXX"], "headline": "...", "catalyst": "Trump stated...", "direction": "Neutral", "direction_reason": "...", "horizon": "Long Term", "risk_level": "Medium", "risk_reason": "..."}
  ],
  "irrelevant_noise": [
    {"headline": "...", "summary": "..."}
  ]
}

Consolidate related statements. If no articles contain Trump's direct statements, return empty arrays for market_movers, executive_orders, and contextual_macro.\
"""


def analyze_with_claude(articles_text: str) -> dict:
    """Send articles to Claude for market-impact analysis."""
    client = anthropic.Anthropic()

    message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Analyze these articles from the last 24 hours:\n\n{articles_text}",
            }
        ],
    )

    raw = message.content[0].text
    log.info("Claude analysis received (%d chars)", len(raw))

    # Strip markdown fences if Claude includes them despite instructions
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

    return json.loads(cleaned)


RISK_EMOJI = {"Low": "\U0001f7e2", "Medium": "\U0001f7e1", "High": "\U0001f525"}


def format_item(item: dict) -> str:
    """Format a single news item using the newsletter template."""
    tickers = " ".join(item.get("tickers", []))
    risk = item.get("risk_level", "Medium")
    emoji = RISK_EMOJI.get(risk, "\U0001f7e1")

    return (
        f"[{tickers}] {item['headline']}\n"
        f"  Catalyst: {item['catalyst']}\n"
        f"  Impact: {item['direction']} - {item['direction_reason']}\n"
        f"  Horizon: {item['horizon']} | Risk: {emoji} {risk} ({item['risk_reason']})"
    )


def format_sms(analysis: dict) -> str:
    """Format analysis into a scannable newsletter-style message."""
    lines = []
    today = datetime.now().strftime("%m/%d/%Y")
    lines.append(f"TRUMP MARKET BRIEF {today}")
    lines.append("=" * 28)

    movers = analysis.get("market_movers", [])
    exec_orders = analysis.get("executive_orders", [])
    context = analysis.get("contextual_macro", [])

    if movers:
        lines.append("")
        lines.append(">> MARKET MOVERS")
        for item in movers:
            lines.append("")
            lines.append(format_item(item))

    if exec_orders:
        lines.append("")
        lines.append(">> EXECUTIVE ORDERS")
        for item in exec_orders:
            lines.append("")
            lines.append(format_item(item))

    if context:
        lines.append("")
        lines.append(">> CONTEXTUAL / MACRO")
        for item in context:
            lines.append("")
            lines.append(format_item(item))

    if not movers and not exec_orders and not context:
        lines.append("")
        lines.append("No market-moving Trump news in the last 24h.")

    return "\n".join(lines)


def send_telegram(message_text: str) -> None:
    """Send formatted text to Telegram chat(s) via Bot API."""
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_ids = [cid.strip() for cid in os.environ["TELEGRAM_CHAT_IDS"].split(",") if cid.strip()]

    for chat_id in chat_ids:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message_text},
            timeout=30,
        )
        resp.raise_for_status()
        log.info("Telegram message sent to chat %s", chat_id)


def run_pipeline() -> None:
    """Execute the full pipeline: fetch → analyze → format → send."""
    log.info("Starting TrumpCall pipeline")

    # 1. Fetch
    articles = fetch_trump_news()
    if not articles:
        log.info("No articles found. Skipping.")
        return

    # 2. Analyze
    articles_text = build_articles_text(articles)
    analysis = analyze_with_claude(articles_text)
    log.info(
        "Analysis: %d movers, %d exec orders, %d contextual, %d noise",
        len(analysis.get("market_movers", [])),
        len(analysis.get("executive_orders", [])),
        len(analysis.get("contextual_macro", [])),
        len(analysis.get("irrelevant_noise", [])),
    )

    # 3. Format
    message = format_sms(analysis)
    print("\n" + message + "\n")

    # 4. Send
    send_telegram(message)
    log.info("Pipeline complete")


if __name__ == "__main__":
    run_pipeline()
