# Demo script (about 8 minutes)

Before you start: PostgreSQL, backend and frontend running, `python -m app.seed --reset` for fresh data, the Telegram channel open on a phone, and the watchdog running with `WATCHDOG_INTERVAL_SECONDS=10`.

1. **Architecture (Eldar, 1 min).** React frontend → REST API (FastAPI) → PostgreSQL. Show `docs/schema.dbml` in dbdiagram.io and run one query in psql, e.g. `SELECT * FROM items WHERE status = 'active';`.
2. **Accounts (Saleh).** Register a new student, log out, log in as `leyla@campusfind.test`.
3. **Browse and filter (Saleh).** Search "headphones", switch to Found, pick Library, set a date range. Point out the yellow and green tags (lost and found).
4. **Post with AI (Eldar).** Post an item → type a messy note ("hi guys lost my black jbl earbuds in the cafeteria yesterday, small crack on the case") → **Turn into a post**. Show the clean title, category, place and date, edit one field, add a photo, post it.
5. **Matches (Eldar).** Open *Black Sony headphones* from My posts. Show the match with its score and reason.
6. **Claim with verification (Eldar).** Open *Black over-ear headphones*, answer the private question, send the claim.
7. **Approve (Eldar).** Log in as `murad@campusfind.test` → Claims → open it. The answer appears next to the private detail. Approve it. The item is marked as returned, contact emails appear, and it disappears from Browse.
8. **Monitoring (Eldar).** Log in as admin → Monitoring. Click **Send test alert** (phone buzzes). Click **Simulate error** 5 times → **Run checks now** → the `[ALERT] 5 server errors...` message arrives. Stop uvicorn and wait for `[ALERT] CampusFind backend is down since ...`, then restart it to get `[RESOLVED]`.
9. **Quality (Eldar).** Run `pytest -q` (60 passing). Show that `.env` is not in Git and `.env.example` holds only fake values.
