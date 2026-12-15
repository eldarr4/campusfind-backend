# Monitoring and alerting

CampusFind watches itself and posts alerts to the team's Telegram channel. It uses only free tools: Python logging, in-memory counters, the Telegram Bot API and a small watchdog script.

## How it works

1. **Something happens.** A request finishes, an AI call fails, or the database stops answering.
2. **It is captured.** `app/main.py` times every request and records its status code. `app/ai.py` records every Gemini call as a success or failure. `/api/v1/health` pings the database. Everything is also written to the log.
3. **A rule detects it.** `Monitor.check()` in `app/monitoring.py` runs every `MONITOR_INTERVAL_SECONDS` (60 by default) and evaluates the rules below.
4. **The bot sends an alert.** The alert is saved in the `alerts` table and sent to Telegram. The same rule stays quiet for `ALERT_COOLDOWN_MINUTES` (15) so the channel isn't spammed.

| What we monitor | Triggers when | Message | Detected by |
|---|---|---|---|
| Backend health | `/health` fails 3 times in a row (checked every minute) | `[ALERT] CampusFind backend is down since 14:42` | `monitoring/watchdog.py` (separate process) |
| Database | The health check cannot connect | `[ALERT] Database is unreachable` | monitor + `/health` |
| Server errors | 5 HTTP 500 responses within 5 minutes | `[ALERT] 5 server errors in the last 5 minutes (latest: POST /api/v1/items)` | monitor |
| AI failures | More than 20% of AI calls fail within 10 minutes (at least 5 calls) | `[WARNING] AI service is failing (30% errors)` | monitor |
| AI rate limit | Gemini answers HTTP 429 | `[WARNING] AI rate limit reached; match suggestions may be delayed` | sent immediately from `app/ai.py` |
| Response time | Average above 5 s over 5 minutes (at least 5 requests) | `[WARNING] CampusFind is slow (avg 6.2 s)` | monitor |

The "backend is down" rule lives outside the backend because a crashed process cannot send its own alert. The watchdog also sends a `[RESOLVED]` message when the backend comes back.

## Set up the Telegram bot (5 minutes)

1. In Telegram, open **@BotFather**, send `/newbot` and follow the prompts. Copy the token it gives you (`123456789:AA...`).
2. Create a channel or group for the team (for example "CampusFind alerts") and add the bot. In a channel, make it an administrator with permission to post.
3. Send any message in the channel, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser. Find `"chat":{"id": ...}`. Channel and group IDs start with `-100`.
4. Put both values in `.env`:
   ```
   TELEGRAM_BOT_TOKEN=123456789:AA...
   TELEGRAM_CHAT_ID=-1001234567890
   ```
5. Restart the backend, log in as the admin, open **Monitoring** and click **Send test alert**. The message should appear in the channel within a second or two.

Without these variables, alerts are still stored and shown on the Monitoring page, but they are only logged and not sent.

## Run the watchdog

```bash
python monitoring/watchdog.py                       # reads TELEGRAM_* from .env
# or, with Docker:
docker compose --profile monitoring up -d watchdog
```

Set `HEALTH_URL` if the backend is not on `http://localhost:8000`.

## Demo the alerts live

Log in as `admin@campusfind.test`, open **Monitoring** and:

- **Server errors:** click **Simulate error** five times, then **Run checks now**.
- **Test message:** click **Send test alert**.
- **Backend down:** with the watchdog running, stop uvicorn (Ctrl+C) and wait about 3 minutes. Restart it to get the `[RESOLVED]` message. For a faster demo use `WATCHDOG_INTERVAL_SECONDS=10`.
- **Database unreachable:** stop PostgreSQL (`docker compose stop db`), then open `/api/v1/health` (returns 503 and raises the alert).
- **AI failures:** set `GEMINI_API_KEY` to an invalid key, then use "Turn into a post" five times. The fallback keeps the app working while the warning fires.

`GET /api/v1/admin/metrics` returns the same numbers as JSON: request counts, errors, average and p95 response time, AI calls and failures, a 15-minute timeline, and the last 20 alerts.
