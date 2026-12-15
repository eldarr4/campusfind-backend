"""Test setup: a throwaway database, demo data reloaded before every test.

By default the tests use a temporary SQLite file. To run them against PostgreSQL:
    TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/campusfind_test pytest
"""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="campusfind-test-")
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["MONITOR_ENABLED"] = "false"
os.environ["PASSWORD_HASH_ITERATIONS"] = "1000"
os.environ["GEMINI_API_KEY"] = ""
os.environ["TELEGRAM_BOT_TOKEN"] = ""
os.environ["TELEGRAM_CHAT_ID"] = ""
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.monitoring import monitor  # noqa: E402
from app.seed import seed  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    monitor.reset()
    yield


_tokens = {}


def login(email, password="Password123"):
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['data']['token']}"}


@pytest.fixture
def leyla():
    return login("leyla@campusfind.test")


@pytest.fixture
def murad():
    return login("murad@campusfind.test")


@pytest.fixture
def nigar():
    return login("nigar@campusfind.test")


@pytest.fixture
def admin():
    return login("admin@campusfind.test", "Admin12345")


def assert_error(resp, status, code):
    assert resp.status_code == status, resp.text
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == code
    assert "Traceback" not in resp.text
    return body["error"]


def find_item(headers, title, **params):
    r = client.get("/api/v1/items", headers=headers, params={"search": title, "perPage": 100, **params})
    return next(i for i in r.json()["data"] if i["title"] == title)


def location_id(name):
    locs = client.get("/api/v1/meta").json()["data"]["locations"]
    return next(l["id"] for l in locs if l["name"] == name)
