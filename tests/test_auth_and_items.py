"""Accounts (FR-01), posting (FR-02), browsing (FR-03), resolving (FR-08), photos (FR-10)."""
from datetime import date, timedelta

from tests.conftest import assert_error, client, find_item, location_id


def new_item(**overrides):
    body = {"type": "lost", "title": "Red wool scarf", "description": "Long red scarf with tassels.",
            "category": "clothing", "locationId": location_id("Library"), "date": date.today().isoformat()}
    body.update(overrides)
    return body


# ---------- greeting, health, meta ----------
def test_greeting_is_html():
    r = client.get("/api/v1/greeting")
    assert r.status_code == 200 and r.headers["content-type"] == "text/html; charset=utf-8"
    assert "CampusFind" in r.text and "/api/v1/auth/login" in r.text


def test_health_reports_database():
    body = client.get("/api/v1/health").json()
    assert body["data"]["database"] == "up" and body["data"]["ai"] == "fallback"


def test_meta_lists_locations_and_categories():
    data = client.get("/api/v1/meta").json()["data"]
    assert "electronics" in data["categories"] and any(l["name"] == "Library" for l in data["locations"])


# ---------- auth ----------
def test_register_then_login_then_me():
    r = client.post("/api/v1/auth/register", json={"email": "New.Student@uni.edu", "password": "secret123", "name": "New Student"})
    assert r.status_code == 201
    assert r.json()["data"]["user"]["email"] == "new.student@uni.edu"
    r = client.post("/api/v1/auth/login", json={"email": "new.student@uni.edu", "password": "secret123"})
    token = r.json()["data"]["token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["data"]
    assert me["name"] == "New Student" and me["role"] == "user"


def test_register_duplicate_email_409():
    assert_error(client.post("/api/v1/auth/register", json={"email": "LEYLA@campusfind.test", "password": "secret123", "name": "X Y"}),
                 409, "CONFLICT")


def test_register_validation():
    err = assert_error(client.post("/api/v1/auth/register", json={"email": "nope", "password": "short", "name": ""}),
                       400, "VALIDATION_ERROR")
    assert {d["field"] for d in err["details"]} == {"email", "password", "name"}


def test_wrong_password_401():
    assert_error(client.post("/api/v1/auth/login", json={"email": "leyla@campusfind.test", "password": "wrong999"}),
                 401, "INVALID_CREDENTIALS")


def test_missing_and_bad_tokens_401():
    assert_error(client.get("/api/v1/items"), 401, "UNAUTHORIZED")
    assert_error(client.get("/api/v1/items", headers={"Authorization": "Bearer abc.def.ghi"}), 401, "UNAUTHORIZED")


def test_passwords_are_hashed():
    from app.db import SessionLocal
    from app.models import User
    with SessionLocal() as db:
        user = db.query(User).filter_by(email="leyla@campusfind.test").one()
        assert "Password123" not in user.password_hash and user.password_hash.startswith("pbkdf2_sha256$")


# ---------- browse ----------
def test_browse_shows_only_active_items_from_everyone(leyla):
    body = client.get("/api/v1/items", headers=leyla, params={"perPage": 100}).json()
    assert body["success"] and body["meta"]["total"] == 11
    assert {i["status"] for i in body["data"]} == {"active"}
    assert len({i["owner"]["id"] for i in body["data"]}) == 3


def test_filters(leyla):
    r = client.get("/api/v1/items", headers=leyla, params={"type": "found", "category": "electronics"}).json()
    assert {(i["type"], i["category"]) for i in r["data"]} == {("found", "electronics")}
    r = client.get("/api/v1/items", headers=leyla, params={"locationId": location_id("Cafeteria")}).json()
    assert r["data"] and {i["location"]["name"] for i in r["data"]} == {"Cafeteria"}
    r = client.get("/api/v1/items", headers=leyla, params={"search": "headphones"}).json()
    assert {i["title"] for i in r["data"]} == {"Black Sony headphones", "Black over-ear headphones"}
    today = date.today().isoformat()
    r = client.get("/api/v1/items", headers=leyla, params={"dateFrom": today, "dateTo": today}).json()
    assert {i["date"] for i in r["data"]} == {today}


def test_filter_validation(leyla):
    err = assert_error(client.get("/api/v1/items", headers=leyla, params={"type": "x", "page": "0", "dateFrom": "2026-13-01"}),
                       400, "VALIDATION_ERROR")
    assert {d["field"] for d in err["details"]} == {"type", "page", "dateFrom"}


def test_pagination(leyla):
    body = client.get("/api/v1/items", headers=leyla, params={"perPage": 5, "page": 3}).json()
    assert len(body["data"]) == 1 and body["meta"] == {"total": 11, "page": 3, "perPage": 5}


def test_secret_detail_hidden_from_others(leyla, murad):
    item = find_item(leyla, "Black over-ear headphones")
    assert item["hasSecret"] and "secretDetail" not in item
    assert item["verificationPrompt"] == "What damage or marks are on the headphones?"
    own = client.get(f"/api/v1/items/{item['id']}", headers=murad).json()["data"]
    assert own["secretDetail"] == "Small scratch on the left ear cup"


def test_mine_includes_resolved_and_counts(murad):
    body = client.get("/api/v1/items", headers=murad, params={"mine": "true"}).json()
    assert {i["status"] for i in body["data"]} == {"active", "resolved"}
    assert all("pendingClaims" in i and "matchCount" in i for i in body["data"])


def test_others_resolved_item_is_hidden(leyla, murad):
    keys = find_item(murad, "Set of keys on a red ring", mine="true")
    assert_error(client.get(f"/api/v1/items/{keys['id']}", headers=leyla), 404, "NOT_FOUND")
    assert_error(client.get("/api/v1/items", headers=leyla, params={"status": "resolved"}), 403, "FORBIDDEN")


def test_admin_sees_resolved(admin):
    body = client.get("/api/v1/items", headers=admin, params={"status": "resolved"}).json()
    assert body["meta"]["total"] == 1


# ---------- create / update / delete ----------
def test_create_item(leyla):
    r = client.post("/api/v1/items", headers=leyla, json=new_item(locationDetail="Reading room"))
    assert r.status_code == 201
    data = r.json()["data"]
    assert data["status"] == "active" and data["location"]["name"] == "Library" and data["isMine"]


def test_create_validation(leyla):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    err = assert_error(client.post("/api/v1/items", headers=leyla,
                                   json={"type": "lost", "title": "x", "category": "food", "date": tomorrow,
                                         "secretDetail": "nope", "id": 5}), 400, "VALIDATION_ERROR")
    fields = {d["field"] for d in err["details"]}
    assert {"title", "category", "locationId", "date", "secretDetail", "id"} <= fields


def test_unknown_location_rejected(leyla):
    err = assert_error(client.post("/api/v1/items", headers=leyla, json=new_item(locationId=9999)), 400, "VALIDATION_ERROR")
    assert err["details"][0]["field"] == "locationId"


def test_invalid_json_and_empty_body(leyla):
    assert_error(client.post("/api/v1/items", headers={**leyla, "content-type": "application/json"}, content="{bad"),
                 400, "INVALID_JSON")
    assert_error(client.post("/api/v1/items", headers=leyla), 400, "VALIDATION_ERROR")


def test_duplicate_active_title_409(leyla):
    assert_error(client.post("/api/v1/items", headers=leyla, json=new_item(title="black sony HEADPHONES", category="electronics")),
                 409, "CONFLICT")


def test_update_own_item(leyla):
    item = find_item(leyla, "Blue metal water bottle")
    body = new_item(title="Blue metal bottle", category="accessories", locationId=item["location"]["id"])
    r = client.put(f"/api/v1/items/{item['id']}", headers=leyla, json=body)
    assert r.status_code == 200 and r.json()["data"]["title"] == "Blue metal bottle"


def test_cannot_edit_or_delete_others_item(leyla):
    item = find_item(leyla, "Gray compact umbrella")
    assert_error(client.put(f"/api/v1/items/{item['id']}", headers=leyla, json=new_item(type="found")), 403, "FORBIDDEN")
    assert_error(client.delete(f"/api/v1/items/{item['id']}", headers=leyla), 403, "FORBIDDEN")


def test_admin_can_delete_any_item(admin, leyla):
    item = find_item(leyla, "Gray compact umbrella")
    assert client.delete(f"/api/v1/items/{item['id']}", headers=admin).status_code == 200
    assert_error(client.get(f"/api/v1/items/{item['id']}", headers=leyla), 404, "NOT_FOUND")


def test_resolve_removes_from_listings(leyla, murad):
    item = find_item(leyla, "Blue metal water bottle")
    r = client.post(f"/api/v1/items/{item['id']}/resolve", headers=leyla)
    assert r.status_code == 200 and r.json()["data"]["status"] == "resolved" and r.json()["data"]["resolvedAt"]
    titles = [i["title"] for i in client.get("/api/v1/items", headers=murad, params={"perPage": 100}).json()["data"]]
    assert "Blue metal water bottle" not in titles
    assert_error(client.post(f"/api/v1/items/{item['id']}/resolve", headers=leyla), 409, "CONFLICT")


def test_edit_resolved_item_needs_reopen(murad):
    keys = find_item(murad, "Set of keys on a red ring", mine="true")
    body = new_item(type="found", title="Set of keys on a red ring", category="keys", locationId=keys["location"]["id"])
    assert_error(client.put(f"/api/v1/items/{keys['id']}", headers=murad, json={**body, "status": "resolved"}), 409, "CONFLICT")
    r = client.put(f"/api/v1/items/{keys['id']}", headers=murad, json={**body, "status": "active"})
    assert r.status_code == 200 and r.json()["data"]["status"] == "active" and r.json()["data"]["resolvedAt"] is None


def test_unknown_route_and_method():
    assert_error(client.get("/api/v1/nope"), 404, "NOT_FOUND")
    assert_error(client.patch("/api/v1/items"), 405, "METHOD_NOT_ALLOWED")


def test_bad_id_type(leyla):
    assert_error(client.get("/api/v1/items/abc", headers=leyla), 400, "VALIDATION_ERROR")


# ---------- photos ----------
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_photo_upload_and_serve(leyla):
    item = find_item(leyla, "Blue metal water bottle")
    r = client.post(f"/api/v1/items/{item['id']}/photo", headers=leyla, files={"file": ("b.png", PNG, "image/png")})
    assert r.status_code == 200
    url = r.json()["data"]["photoUrl"]
    assert url.endswith(".png") and client.get(url).content == PNG


def test_photo_rejects_non_images(leyla):
    item = find_item(leyla, "Blue metal water bottle")
    assert_error(client.post(f"/api/v1/items/{item['id']}/photo", headers=leyla,
                             files={"file": ("x.png", b"<script>alert(1)</script>", "image/png")}),
                 415, "UNSUPPORTED_MEDIA_TYPE")
