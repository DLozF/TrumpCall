FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends cron \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY crontab /etc/cron.d/trumpcall

# Set permissions and register crontab
RUN chmod 0644 /etc/cron.d/trumpcall \
    && crontab /etc/cron.d/trumpcall \
    && touch /var/log/cron.log

ENV TZ=America/Chicago

# Pass environment variables to cron by writing them to a file sourced at runtime
CMD printenv | grep -E '^(TELEGRAM_|ANTHROPIC_|NEWS_)' > /app/.env \
    && cron && tail -f /var/log/cron.log
