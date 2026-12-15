"""AI cleanup (FR-04), matches (FR-05) and monitoring/alerting. Gemini and Telegram are faked."""
import json
from datetime import date

import httpx

from app import ai, config, telegram
from app.monitoring import monitor
from tests.conftest import assert_error, client, find_item, location_id


class FakeResponse:
    def __init__(self, status, payload=None):
        self.status_code = status
        self._payload = payload or {}
        self.text = json.dumps(self._payload)

    def json(self):
        return self._payload


def gemini_reply(obj):
    return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": json.dumps(obj)}]}}]})


def use_gemini(monkeypatch, handler):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "fake-key")
    calls = []

    def fake_post(url, json=None, headers=None, timeout=None):
        calls.append({"url": url, "json": json, "headers": headers})
        return handler(url, json)
    monkeypatch.setattr(ai.httpx, "post", fake_post)
    return calls


# ---------- cleanup ----------
def test_cleanup_fallback(leyla):
    r = client.post("/api/v1/ai/cleanup", headers=leyla,
                    json={"text": "hi guys i lost my black jbl earbuds in the cafeteria, small crack on the case"})
    data = r.json()["data"]
    assert r.status_code == 200 and data["source"] == "fallback"
    assert data["category"] == "electronics" and data["type"] == "lost" and data["location"]["name"] == "Cafeteria"
    assert data["title"].lower().startswith("black jbl earbuds")


def test_cleanup_reads_relative_dates():
    from datetime import date as d
    from app.heuristics import guess_date
    today = d(2026, 12, 14)  # a Monday
    assert guess_date("lost it yesterday", today) == "2026-12-13"
    assert guess_date("left it there 3 days ago", today) == "2026-12-11"
    assert guess_date("on friday in the library", today) == "2026-12-11"
    assert guess_date("last monday", today) == "2026-12-07"
    assert guess_date("this morning", today) == "2026-12-14"
    assert guess_date("near the gym", today) is None


def test_cleanup_with_gemini(monkeypatch, leyla):
    calls = use_gemini(monkeypatch, lambda u, b: gemini_reply(
        {"title": "Black JBL earbuds", "description": "Black JBL earbuds in a case with a small crack.",
         "category": "electronics", "type": "lost", "locationName": "Cafeteria", "date": "2999-01-01"}))
    data = client.post("/api/v1/ai/cleanup", headers=leyla, json={"text": "lost my jbl earbuds at cafeteria"}).json()["data"]
    assert data["source"] == "gemini" and data["title"] == "Black JBL earbuds" and data["location"]["name"] == "Cafeteria"
    assert data["date"] is None  # a future date from the AI is ignored
    assert calls[0]["headers"]["x-goog-api-key"] == "fake-key" and config.GEMINI_MODEL in calls[0]["url"]


def test_cleanup_ignores_invalid_ai_category(monkeypatch, leyla):
    use_gemini(monkeypatch, lambda u, b: gemini_reply(
        {"title": "Keys", "description": "Keys.", "category": "weapons", "type": "found", "locationName": "Mars"}))
    data = client.post("/api/v1/ai/cleanup", headers=leyla, json={"text": "found some keys on a ring"}).json()["data"]
    assert data["category"] == "keys" and data["location"] is None


def test_cleanup_falls_back_when_gemini_fails(monkeypatch, leyla):
    use_gemini(monkeypatch, lambda u, b: FakeResponse(500, {"error": "boom"}))
    data = client.post("/api/v1/ai/cleanup", headers=leyla, json={"text": "found an umbrella in the garden"}).json()["data"]
    assert data["source"] == "fallback"
    assert monitor.snapshot()["ai10Minutes"]["failures"] == 1


def test_cleanup_validation(leyla):
    assert_error(client.post("/api/v1/ai/cleanup", headers=leyla, json={"text": "hi"}), 400, "VALIDATION_ERROR")


# ---------- matches ----------
def test_seeded_match_found(leyla):
    lost = find_item(leyla, "Black Sony headphones")
    body = client.get(f"/api/v1/items/{lost['id']}/matches", headers=leyla).json()
    top = body["data"][0]
    assert top["item"]["title"] == "Black over-ear headphones" and top["score"] >= 60 and top["reason"]
    assert "secretDetail" not in top["item"]


def test_new_post_gets_matches_automatically(nigar, murad):
    r = client.post("/api/v1/items", headers=murad, json={
        "type": "found", "title": "Silver laptop charger", "description": "USB-C charger with white cable, 65W.",
        "category": "electronics", "locationId": location_id("Building B"), "date": date.today().isoformat()})
    found_id = r.json()["data"]["id"]
    matches = client.get(f"/api/v1/items/{found_id}/matches", headers=murad).json()["data"]
    assert matches[0]["item"]["title"] == "Silver USB-C laptop charger"
    lost = find_item(nigar, "Silver USB-C laptop charger")
    assert any(m["item"]["id"] == found_id for m in client.get(f"/api/v1/items/{lost['id']}/matches", headers=nigar).json()["data"])


def test_matches_only_for_owner(murad):
    lost = find_item(murad, "Black Sony headphones")
    assert_error(client.get(f"/api/v1/items/{lost['id']}/matches", headers=murad), 403, "FORBIDDEN")


def test_matches_with_gemini_never_send_secret(monkeypatch, leyla):
    def handler(url, body):
        prompt = body["contents"][0]["parts"][0]["text"]
        assert "Small scratch on the left ear cup" not in prompt
        ids = [c["id"] for c in json.loads(prompt.split("Here are posts of found items:\n")[1].split("\n\n")[0])]
        return gemini_reply([{"id": i, "score": 88, "reason": "Same black Sony headphones in the library"} for i in ids])
    use_gemini(monkeypatch, handler)
    lost = find_item(leyla, "Black Sony headphones")
    data = client.post(f"/api/v1/items/{lost['id']}/matches/refresh", headers=leyla).json()["data"]
    assert data and data[0]["source"] == "gemini" and data[0]["score"] == 88


# ---------- monitoring ----------
def test_rate_limit_fires_warning_immediately(monkeypatch, leyla):
    sent = []
    monkeypatch.setattr(telegram, "send", lambda text: sent.append(text) or True)
    use_gemini(monkeypatch, lambda u, b: FakeResponse(429, {"error": "quota"}))
    client.post("/api/v1/ai/cleanup", headers=leyla, json={"text": "found an umbrella in the garden"})
    import time
    for _ in range(50):
        if sent:
            break
        time.sleep(0.02)
    assert sent and sent[0].startswith("[WARNING] AI rate limit reached")


def test_server_error_rule(admin):
    for _ in range(5):
        assert_error(client.post("/api/v1/admin/simulate-error", headers=admin), 500, "INTERNAL_ERROR")
    rules = {r[0]: r[2] for r in monitor.evaluate()}
    assert rules["server_errors"] == "5 server errors in the last 5 minutes (latest: POST /api/v1/admin/simulate-error)"


def test_ai_failure_ratio_rule():
    for ok in (True, True, True, False, False):
        monitor.record_ai_call(ok, 200 if ok else 500)
    assert ("ai_failures", "WARNING", "AI service is failing (40% errors)") in monitor.evaluate()


def test_slow_rule():
    for _ in range(5):
        monitor.record_request("GET", "/api/v1/items", 200, 6.2)
    assert ("slow", "WARNING", "CampusFind is slow (avg 6.2 s)") in monitor.evaluate()


def test_database_rule():
    assert ("database", "ALERT", "Database is unreachable") in monitor.evaluate(db_ok=False)


def test_cooldown_and_alert_history(admin):
    assert monitor.fire("slow", "WARNING", "CampusFind is slow (avg 6.0 s)") is True
    assert monitor.fire("slow", "WARNING", "CampusFind is slow (avg 6.0 s)") is False
    data = client.get("/api/v1/admin/metrics", headers=admin).json()["data"]
    assert data["alerts"][0]["rule"] == "slow" and data["counts"]["users"] == 4


def test_metrics_admin_only(leyla):
    assert_error(client.get("/api/v1/admin/metrics", headers=leyla), 403, "FORBIDDEN")


def test_telegram_send_uses_bot_api(monkeypatch):
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setattr(config, "TELEGRAM_CHAT_ID", "-10042")
    seen = {}

    def fake_post(url, json=None, timeout=None):
        seen.update(url=url, json=json)
        return FakeResponse(200, {"ok": True})
    monkeypatch.setattr(telegram.httpx, "post", fake_post)
    assert telegram.send("[ALERT] test") is True
    assert seen["url"] == "https://api.telegram.org/bot123:abc/sendMessage" and seen["json"]["chat_id"] == "-10042"


def test_telegram_failure_never_raises(monkeypatch):
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setattr(config, "TELEGRAM_CHAT_ID", "-10042")

    def boom(*a, **k):
        raise httpx.ConnectError("no network")
    monkeypatch.setattr(telegram.httpx, "post", boom)
    assert telegram.send("[ALERT] test") is False
