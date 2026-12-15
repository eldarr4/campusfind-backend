# CampusFind

CampusFind helps students recover lost belongings on campus. Students post what they lost or found, browse and filter active posts, get AI match suggestions, and return items through a claim-and-approve flow that checks a private detail only the real owner knows.

**Group 11 · CSCI 3509 Intro to Software Engineering · Instructor: Kamila Ismayilova**

| Layer | Technology |
|---|---|
| Frontend | React 19 + Vite + Tailwind CSS 4 (`frontend/`) |
| Backend | Python 3.10+, FastAPI REST API (`app/`) |
| Database | PostgreSQL 16 via SQLAlchemy 2 (SQLite also works with zero setup) |
| AI | Google Gemini API (`gemini-3.5-flash` by default), with an offline fallback |
| Monitoring | Python logging, in-app counters and alert rules, Telegram Bot API, external watchdog |

| Browse | Review a claim |
|---|---|
| ![Browse](docs/screenshots/browse.png) | ![Claim review](docs/screenshots/claim-review.png) |
| **Post with AI** | **Monitoring** |
| ![Post with AI](docs/screenshots/post-with-ai.png) | ![Monitoring](docs/screenshots/monitoring.png) |

## Features

| ID | Requirement | Where |
|---|---|---|
| FR-01 | Register and log in with email and password (hashed with PBKDF2, JWT tokens) | `app/routers/auth.py`, login page |
| FR-02 | Post a lost or found item with description, category, location and date | `POST /items`, Post an item page |
| FR-03 | Browse active items and filter by type, category, location, date range and text | `GET /items`, Browse page |
| FR-04 (AI) | Turn a rough note into a clean title, description, category, location and date to review | `POST /ai/cleanup`, `app/ai.py` |
| FR-05 (AI) | Suggest matches against items of the opposite type, with a score and a reason | `app/ai.py`, Possible matches panel |
| FR-06 | Claim a found item with a message | `POST /items/{id}/claims` |
| FR-07 | The finder approves or rejects each claim (approval is one DB transaction) | `PATCH /claims/{id}` |
| FR-08 | Mark an item as returned so it leaves the listings | `POST /items/{id}/resolve` |
| FR-09 | The finder keeps one detail private and the claimant must describe it | `secretDetail`, `verificationPrompt` |
| FR-10 | Attach a photo to a post | `POST /items/{id}/photo` |

FR-11 (pgvector similarity) is not implemented. Matching uses a keyword/category/location/date pre-filter, and Gemini scores the shortlist.

## Run it locally

You need **Python 3.10+**, **Node.js 20+**, and either **Docker** (for PostgreSQL) or a local PostgreSQL install.

### 1. Database

```bash
docker compose up -d db          # PostgreSQL 16 on localhost:5432, user/password/db = campusfind
```

No Docker? Install PostgreSQL and create a `campusfind` database, or skip this step and leave `DATABASE_URL` empty to use SQLite.

### 2. Backend

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then edit .env (see below)
uvicorn app.main:app --reload --port 8000
```

On first start the backend creates the tables and loads demo data. Check <http://localhost:8000/api/v1/health>, the greeting page at <http://localhost:8000/api/v1/greeting> and Swagger at <http://localhost:8000/docs>.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev                        # http://localhost:5173
```

Vite forwards `/api` and `/uploads` to the backend on port 8000, so there is nothing else to configure.

### Demo accounts

| Who | Email | Password |
|---|---|---|
| Leyla (lost headphones, found a wallet) | `leyla@campusfind.test` | `Password123` |
| Murad (found headphones, has a pending claim) | `murad@campusfind.test` | `Password123` |
| Nigar (found an ID card with a claim to review) | `nigar@campusfind.test` | `Password123` |
| Administrator (Monitoring page) | `admin@campusfind.test` | `Admin12345` |

Reset everything to the demo data with `python -m app.seed --reset`.

## Configuration (`.env`)

| Variable | What it does |
|---|---|
| `DATABASE_URL` | `postgresql://user:pass@host:5432/db`. Empty means SQLite (`campusfind.db`). |
| `JWT_SECRET` | Secret for signing login tokens. Use a long random string. |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Free key from Google AI Studio. Without a key the app uses the offline helper. |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Where alerts go. See [`docs/MONITORING.md`](docs/MONITORING.md). |
| `MONITOR_INTERVAL_SECONDS`, `ALERT_COOLDOWN_MINUTES` | How often rules run, and how long before the same alert can repeat. |
| `CORS_ORIGINS` | Frontend URLs allowed to call the API. |

`.env` is git-ignored. Only `.env.example` with fake values is committed.

## Why PostgreSQL

Users, locations, items, claims and matches are structured data with clear relationships (foreign keys). Approving a claim must update the claim, close the other claims and resolve the item together, and a transaction guarantees that. PostgreSQL is free, and the indexes on status, type, category and date keep filtering fast. Every table can be queried directly:

```sql
-- Which lost items have a strong match?
SELECT li.title AS lost, fi.title AS found, m.score, m.reason
FROM matches m JOIN items li ON li.id = m.lost_item_id JOIN items fi ON fi.id = m.found_item_id
WHERE m.score >= 70 ORDER BY m.score DESC;
```

Schema: [`docs/schema.sql`](docs/schema.sql) (generated from the models) and [`docs/schema.dbml`](docs/schema.dbml) (paste into dbdiagram.io).

## Tests

```bash
pytest -q                                                                   # SQLite, no setup
TEST_DATABASE_URL=postgresql://campusfind:campusfind@localhost:5432/campusfind_test pytest -q   # PostgreSQL
```

The 60 tests cover auth, items, filters, ownership rules, claims and verification, photos, AI cleanup and matching (Gemini faked), every monitoring rule and Telegram delivery. Gemini and Telegram are never called for real.

## Project structure

```
app/
  main.py            App setup, request timing middleware, error handlers, monitor loop
  config.py          Settings from .env
  db.py, models.py   SQLAlchemy engine and the six tables
  security.py        Password hashing and JWT
  auth.py            current_user / admin_user dependencies
  validation.py      Request validation (structured 400 errors)
  serializers.py     Rows -> JSON (hides the private detail from non-owners)
  ai.py              Gemini calls: cleanup and match scoring
  heuristics.py      Offline fallback and candidate pre-filter
  monitoring.py      Counters, alert rules, alert storage and delivery
  telegram.py        Telegram Bot API client
  seed.py            Demo data
  routers/           auth, items, claims, ai, meta (health), admin, greeting
frontend/src/
  pages/             Browse, ItemPage, PostItem, MyPosts, Claims, Monitoring, AuthPage
  components/        ItemTag (the luggage-tag card), MatchList, ClaimsPanel, UI kit
  lib/               API client, auth/meta/toast contexts
monitoring/watchdog.py   External health checker ("backend is down" alerts)
tests/                   pytest suite
docs/                    API reference, monitoring, demo script, git workflow, schema
```

## Documentation

- API reference: [`docs/API.md`](docs/API.md), plus Swagger at `/docs`
- Monitoring and Telegram setup: [`docs/MONITORING.md`](docs/MONITORING.md)
- Demo script: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)
- Git workflow (including the Assignment 2 branch): [`docs/GIT_WORKFLOW.md`](docs/GIT_WORKFLOW.md)
- Postman collection: [`postman/CampusFind.postman_collection.json`](postman/CampusFind.postman_collection.json)

## Team

See [`CONTRIBUTORS.md`](CONTRIBUTORS.md).

| Member | Area |
|---|---|
| Saleh Suleymanli | Claims API (claim, approve, reject), The whole React frontend, Docs (README, API docs, demo script) and Postman, Claims tests |
| Eldar Mammadzada | Database, models, demo data , Login (passwords, JWT) and the items API, Gemini AI, monitoring, Telegram, watchdog |
