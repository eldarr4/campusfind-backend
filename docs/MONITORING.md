# Monitoring and alerting

CampusFind watches itself and posts alerts to the team's Telegram channel. It uses only free tools: Python logging, in-memory counters, the Telegram Bot API and a small watchdog script.

## How it works

1. **Something happens.** A request finishes, an AI call fails, or the database stops answering.
2. **It is captured.** `app/main.py` times every request and records its status code. `app/ai.py` records every Gemini call as a success or failure. `/api/v1/health` pings the database. Everything is also written to the log.
3. **A rule detects it.** `Monitor.check()` in `app/monitoring.py` runs every `MONITOR_INTERVAL_SECONDS` (60 by default) and evaluates the rules below.
4. **The bot sends an alert.** The alert is saved in the `alerts` table and sent to Telegram. The same rule stays quiet for `ALERT_COOLDOWN_MINUTES` (15) so the channel isn't spammed.

## Metrics, thresholds and reasons

| Category | Metric | Threshold | Reason | Detector |
|---|---|---|---|---|
| System | Consecutive failed health checks | >= 3 (default, every 60 s) | Avoid alerting on a single temporary network failure. | External watchdog |
| System | Database connectivity | 0 successful connections in a check | Stored items and claims depend on database access. | Monitor |
| System | HTTP 5xx errors | >= 5 in 5 minutes | Repeated server errors suggest a persistent fault. | Monitor |
| System | Mean response time | > 5 s in 5 minutes, at least 5 requests | Long waits disrupt item search and posting. | Monitor |
| AI | Gemini failure rate | > 20% in 10 minutes, at least 5 calls | Frequent failures mean students increasingly rely on fallback; minimum sample reduces noise. | Monitor |
| AI | Gemini rate limit | Any HTTP 429 | Quota exhaustion requires immediate investigation. | Monitor |
| Business | Pending claims | >= 10 currently pending | A backlog can delay returning lost property; ten is an initial review threshold for a small campus prototype. | Database count in Monitor.check() |

Thresholds are initial operational choices, not production-validated limits. Review them after collecting normal usage data. The pending-claims count is taken from actual stored Claim rows with status `pending`; approved, rejected and withdrawn claims are excluded. The admin metrics response includes `business.pendingClaims` (null before a successful check or when unavailable) and `business.pendingClaimsThreshold`. No personal claim details are sent to Telegram.

Every automatic firing alert includes its metric, observed value, threshold and a suggested action (the watchdog also reports outage time). Example (illustrative, not actual evidence):

```
[WARNING] Metric: Pending claims | Value: 12 | Threshold: >= 10 | Action: Review unresolved claims
```

## Incident response steps

1. The team member receiving the alert acknowledges it in the team channel and records the time, metric, value and threshold.
2. Follow the relevant response below; avoid changing real claims or disabling security controls simply to clear an alert.
3. Run checks again and verify that the metric is healthy. Record the cause, action and recovery time. The watchdog sends recovery messages; other rules stop firing once healthy.

| Alert | Response steps |
|---|---|
| Backend unavailable | Check watchdog connectivity, backend process and logs; restart only after identifying the issue; verify `/api/v1/health` returns 200. |
| Database | Check database service, network and connection configuration without exposing secrets; restore connectivity and check health. |
| Server errors | Inspect recent 5xx logs, reproduce the affected request safely, fix and run tests; confirm errors stop. |
| Slow requests | Identify slow routes in logs or timings, inspect database queries or external API delays, then remeasure latency. |
| AI failures | Check Gemini availability, configuration and error codes; confirm fallback works and retest successful calls. |
| AI rate limit | Check quota, reduce request frequency and respect rate limits; confirm subsequent successful calls. |
| Pending claims | Review backlog with item finders, prioritize old claims, verify ownership before approval or rejection, and recheck the count. |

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

## Verify the business alert and record evidence

Use a disposable local database, not production. Create at least ten pending claims through normal application workflows (use distinct eligible items/accounts as required by validation). Run checks from the existing admin Monitoring page. Inspect the admin metrics JSON for `business.pendingClaims` and confirm a matching `pending_claims` alert appears and Telegram receives its metric, value and threshold. Resolve enough test claims to drop below ten, rerun checks and confirm the count falls. A recently fired rule may be suppressed by the configured cooldown.

For a simpler live rubric demonstration, use the existing Simulate error control five times and Run checks now, then confirm the actual Telegram message. A test message alone does not prove a threshold rule fired. Keep the timestamp, alert text, admin metrics and actual delivery evidence. Do not claim successful live delivery until observed. The existing frontend may not display the new business field as its own card; use the admin metrics JSON for verification.

Run the added automated checks from the repository root: `python -m pytest tests/test_monitoring_upgrade.py -q`. These check rule boundaries and database counting with an isolated database, not live Telegram.
