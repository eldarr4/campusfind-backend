"""Self-monitoring: request and AI counters, alert rules and alert delivery.

How it works (matches the proposal):
1. Something happens (a request finishes, an AI call fails, the DB stops answering).
2. It is captured here in counters (in memory) and in the logs.
3. check() runs every MONITOR_INTERVAL_SECONDS and applies the rules below.
4. A firing rule is saved to the `alerts` table and sent to Telegram.

Rules
- pending_claims: 10 or more pending claims in the database             -> [WARNING]
- database      : /health cannot reach the database                      -> [ALERT]
- server_errors : 5+ HTTP 5xx responses within 5 minutes                 -> [ALERT]
- ai_failures   : more than 20% of AI calls fail within 10 minutes       -> [WARNING]
- ai_rate_limit : the AI service answers HTTP 429 (sent immediately)     -> [WARNING]
- slow          : average response time above 5 s over 5 minutes         -> [WARNING]
"Backend down" (3 failed /health checks in a row) is detected from outside the
backend by monitoring/watchdog.py, because a dead process cannot alert itself.
"""
import logging
import math
import threading
import time
from collections import deque
from datetime import datetime, timezone

from . import config, db, telegram

logger = logging.getLogger("campusfind.monitoring")

ERROR_WINDOW = 5 * 60
ERROR_THRESHOLD = 5
AI_WINDOW = 10 * 60
AI_FAILURE_RATIO = 0.20
AI_MIN_CALLS = 5
SLOW_WINDOW = 5 * 60
SLOW_AVG_SECONDS = 5.0
SLOW_MIN_REQUESTS = 5
PENDING_CLAIMS_THRESHOLD = 10


class Monitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.started = time.time()
            self.requests = deque(maxlen=20000)   # (ts, method, path, status, seconds)
            self.ai_calls = deque(maxlen=5000)    # (ts, ok, http_status, kind)
            self.last_fired = {}                  # rule -> ts
            self.total_requests = 0
            self.total_errors = 0
            self.last_check = None
            self.last_db_ok = None
            self.pending_claims = None

    # ---------- capture ----------
    def record_request(self, method, path, status, seconds):
        with self.lock:
            self.requests.append((time.time(), method, path, status, seconds))
            self.total_requests += 1
            if status >= 500:
                self.total_errors += 1
        if status >= 500:
            logger.error("HTTP %s on %s %s", status, method, path)

    def record_ai_call(self, ok, http_status=None, kind="ai"):
        with self.lock:
            self.ai_calls.append((time.time(), ok, http_status, kind))
        if not ok:
            logger.warning("AI call failed (%s, HTTP %s)", kind, http_status)
        if http_status == 429:
            self.fire("ai_rate_limit", "WARNING", "Metric: Gemini HTTP 429 responses | Value: 1 | Threshold: >= 1 per response | Action: Check quota; fallback remains available")

    # ---------- rules ----------
    def evaluate(self, now=None, db_ok=True, pending_claims=None):
        """Return the list of (rule, level, message) that are firing right now."""
        now = now or time.time()
        with self.lock:
            reqs = list(self.requests)
            calls = list(self.ai_calls)
        firing = []

        if not db_ok:
            firing.append(("database", "ALERT", "Metric: Database connectivity | Value: 0 (unreachable) | Threshold: < 1 successful connection | Action: Check database service"))

        errors = [r for r in reqs if r[3] >= 500 and now - r[0] <= ERROR_WINDOW]
        if len(errors) >= ERROR_THRESHOLD:
            latest = errors[-1]
            firing.append(("server_errors", "ALERT",
                           f"Metric: Server errors (5xx/5 min) | Value: {len(errors)} | Threshold: >= {ERROR_THRESHOLD} | Action: Inspect backend logs"))

        recent_ai = [c for c in calls if now - c[0] <= AI_WINDOW]
        if len(recent_ai) >= AI_MIN_CALLS:
            failed = sum(1 for c in recent_ai if not c[1])
            ratio = failed / len(recent_ai)
            if ratio > AI_FAILURE_RATIO:
                firing.append(("ai_failures", "WARNING", f"Metric: AI failure rate (10 min) | Value: {ratio:.1%} ({failed}/{len(recent_ai)}) | Threshold: > {AI_FAILURE_RATIO:.0%} (min {AI_MIN_CALLS} calls) | Action: Check Gemini and fallback"))

        recent = [r for r in reqs if now - r[0] <= SLOW_WINDOW]
        if len(recent) >= SLOW_MIN_REQUESTS:
            avg = sum(r[4] for r in recent) / len(recent)
            if avg > SLOW_AVG_SECONDS:
                firing.append(("slow", "WARNING", f"Metric: Average response time (5 min) | Value: {avg:.2f} s | Threshold: > {SLOW_AVG_SECONDS:g} s (min {SLOW_MIN_REQUESTS} requests) | Action: Investigate slow endpoints"))
        if db_ok and pending_claims is not None and pending_claims >= PENDING_CLAIMS_THRESHOLD:
            firing.append(("pending_claims", "WARNING",
                           f"Metric: Pending claims | Value: {pending_claims} | Threshold: >= {PENDING_CLAIMS_THRESHOLD} | Action: Review unresolved claims"))
        return firing

    def check(self):
        """Run every rule once and send alerts for the ones that fire."""
        db_ok = db.ping()
        pending_claims = _count_pending_claims() if db_ok else None
        with self.lock:
            self.last_check = time.time()
            self.last_db_ok = db_ok
            self.pending_claims = pending_claims
        fired = []
        for rule, level, message in self.evaluate(db_ok=db_ok, pending_claims=pending_claims):
            if self.fire(rule, level, message):
                fired.append(rule)
        return fired

    # ---------- delivery ----------
    def fire(self, rule, level, message, force=False):
        """Save and send an alert unless the same rule fired within the cooldown."""
        now = time.time()
        with self.lock:
            last = self.last_fired.get(rule)
            if not force and last is not None and now - last < config.ALERT_COOLDOWN_MINUTES * 60:
                return False
            self.last_fired[rule] = now
        text = f"[{level}] {message}"
        logger.warning("Alert raised: %s", text)
        alert_id = _save_alert(rule, level, message)
        threading.Thread(target=_deliver, args=(alert_id, text), daemon=True).start()
        return True

    # ---------- reporting ----------
    def snapshot(self):
        now = time.time()
        with self.lock:
            reqs = list(self.requests)
            calls = list(self.ai_calls)
            data = {"uptimeSeconds": int(now - self.started), "totalRequests": self.total_requests,
                    "totalServerErrors": self.total_errors,
                    "lastCheck": _iso(self.last_check), "lastDatabaseOk": self.last_db_ok,
                    "business": {"pendingClaims": self.pending_claims,
                                 "pendingClaimsThreshold": PENDING_CLAIMS_THRESHOLD}}
        last5 = [r for r in reqs if now - r[0] <= 300]
        ai10 = [c for c in calls if now - c[0] <= AI_WINDOW]
        durations = sorted(r[4] for r in last5)
        data.update({
            "last5Minutes": {
                "requests": len(last5),
                "serverErrors": sum(1 for r in last5 if r[3] >= 500),
                "clientErrors": sum(1 for r in last5 if 400 <= r[3] < 500),
                "avgResponseMs": round(sum(durations) / len(durations) * 1000, 1) if durations else 0,
                "p95ResponseMs": round(durations[max(0, math.ceil(len(durations) * 0.95) - 1)] * 1000, 1) if durations else 0,
            },
            "ai10Minutes": {"calls": len(ai10), "failures": sum(1 for c in ai10 if not c[1]),
                            "rateLimited": sum(1 for c in ai10 if c[2] == 429)},
            "timeline": _timeline(reqs, now),
            "rules": {"serverErrors": f"{ERROR_THRESHOLD}+ HTTP 5xx in 5 min",
                      "aiFailures": f">{AI_FAILURE_RATIO:.0%} AI failures in 10 min",
                      "slow": f"avg > {SLOW_AVG_SECONDS:.0f} s over 5 min",
                      "aiRateLimit": "any HTTP 429 from the AI service",
                      "database": "health check cannot reach the database",
                      "pendingClaims": f">= {PENDING_CLAIMS_THRESHOLD} pending claims"},
        })
        return data


def _count_pending_claims():
    """Read actual pending claims; None means unavailable, not zero."""
    from sqlalchemy import func, select
    from .models import Claim
    try:
        with db.SessionLocal() as session:
            return session.scalar(select(func.count(Claim.id)).where(Claim.status == "pending"))
    except Exception:
        logger.exception("Could not read pending claims metric")
        return None


def _timeline(reqs, now, buckets=15, width=60):
    """Requests and errors per minute for the last 15 minutes (oldest first)."""
    out = []
    for i in range(buckets - 1, -1, -1):
        start, end = now - (i + 1) * width, now - i * width
        in_b = [r for r in reqs if start < r[0] <= end]
        avg = sum(r[4] for r in in_b) / len(in_b) * 1000 if in_b else 0
        out.append({"minutesAgo": i, "requests": len(in_b), "errors": sum(1 for r in in_b if r[3] >= 500),
                    "avgMs": round(avg, 1)})
    return out


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None


def _save_alert(rule, level, message):
    from .models import Alert
    try:
        with db.SessionLocal() as session:
            alert = Alert(rule=rule, level=level, message=message)
            session.add(alert)
            session.commit()
            return alert.id
    except Exception as exc:  # the database itself may be the problem
        logger.error("Could not store alert in the database: %s", exc)
        return None


def _deliver(alert_id, text):
    delivered = telegram.send(f"{text}\nCampusFind · {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    if delivered and alert_id is not None:
        from .models import Alert
        try:
            with db.SessionLocal() as session:
                alert = session.get(Alert, alert_id)
                if alert:
                    alert.delivered = True
                    session.commit()
        except Exception:
            pass


monitor = Monitor()
