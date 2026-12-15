"""External watchdog: alerts Telegram when the CampusFind backend is down.

A crashed backend cannot report its own death, so this small script runs as a
separate process (or container). It calls /api/v1/health every minute and:
  - after 3 failed checks in a row sends  "[ALERT] CampusFind backend is down since 14:42"
  - when the backend answers again sends   "[RESOLVED] CampusFind backend is back up (down for 4 min)"

Run:  python monitoring/watchdog.py
Env:  HEALTH_URL (default http://localhost:8000/api/v1/health), TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
      WATCHDOG_INTERVAL_SECONDS (default 60), WATCHDOG_FAILURES (default 3)
Only the Python standard library is used, so it runs anywhere.
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path


def load_env_file():
    env = Path(__file__).resolve().parent.parent / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file()
HEALTH_URL = os.getenv("HEALTH_URL", "http://localhost:8000/api/v1/health")
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
INTERVAL = int(os.getenv("WATCHDOG_INTERVAL_SECONDS", "60"))
FAILURES = int(os.getenv("WATCHDOG_FAILURES", "3"))


def log(msg):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def send(text):
    if not (TOKEN and CHAT_ID):
        log(f"(Telegram not configured) {text}")
        return False
    data = json.dumps({"chat_id": CHAT_ID, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            accepted = json.loads(resp.read()).get("ok") is True
        if accepted:
            log(f"Sent: {text}")
        return accepted
    except Exception as exc:
        log(f"Could not send Telegram alert: {type(exc).__name__}")
        return False


def healthy():
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=10) as resp:
            return resp.status == 200
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        return False


def main():
    log(f"Watching {HEALTH_URL} every {INTERVAL}s (alert after {FAILURES} failures)")
    failures, first_failure, alerted = 0, None, False
    while True:
        if healthy():
            if alerted:
                minutes = max(1, round((time.time() - first_failure) / 60))
                send(f"[RESOLVED] Metric: Consecutive failed health checks | Value: 0 | Threshold: >= {FAILURES} | Backend recovered after about {minutes} min")
            failures, first_failure, alerted = 0, None, False
        else:
            failures += 1
            first_failure = first_failure or time.time()
            log(f"Health check failed ({failures}/{FAILURES})")
            if failures >= FAILURES and not alerted:
                since = datetime.fromtimestamp(first_failure).strftime("%H:%M")
                alerted = send(f"[ALERT] Metric: Consecutive failed health checks | Value: {failures} | Threshold: >= {FAILURES} | Down since: {since} | Action: Check backend and database")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
