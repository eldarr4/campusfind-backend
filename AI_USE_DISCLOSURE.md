# CampusFind AI Use Disclosure

**Course:** CSCI 3509 Software Engineering (Group 11, ADA University)  
**Team Members:** Eldar Mammadzada (ID: 27025), Saleh Suleymanli (ID: 27039)  
**Repository:** https://github.com/eldarr4/campusfind-backend  
**Date:** December 15, 2026  

## 1. AI Tools Used

* **Anthropic Claude (Eldar Mammadzada):** Used during the first five commits to scaffold and refine core FastAPI backend modules, PostgreSQL database schemas, authentication, AI matching endpoints, monitoring services, and initial test files.
* **Google Gemini (Saleh Suleymanli):** Used during commits six through ten to draft the claims endpoints and unit tests, build React frontend components and pages, format Markdown documentation, and resolve Git workflow commands.
* **GitHub Copilot in Visual Studio Code (Both Team Members):** Used for inline syntax suggestions and repetitive boilerplate completion across Python and JSX files.

## 2. Where AI Was Used

* **Core Backend, Database, and Monitoring (Commits 1 to 5, Claude):** Assisted with structuring `app/main.py`, PostgreSQL models and schema files (`app/models.py`, `docs/schema.sql`, `docs/schema.dbml`), JWT authentication (`app/auth.py`, `app/routers/auth.py`, `app/security.py`), items and heuristic matching routes (`app/routers/items.py`, `app/heuristics.py`), Gemini AI integration (`app/ai.py`, `app/routers/ai.py`), Telegram watchdog alerts (`app/monitoring.py`, `app/telegram.py`, `monitoring/watchdog.py`), Docker setup (`docker-compose.yml`), and initial `pytest` suites (`tests/test_auth_and_items.py`, `tests/test_ai_and_monitoring.py`).
* **Claims API and Unit Tests (Commit 6, Gemini):** Drafted FastAPI route handlers in `app/routers/claims.py` for claim creation, verification, and approval workflows, along with `pytest` test cases in `tests/test_claims.py`.
* **React Frontend (Commits 7 to 9, Gemini and Copilot):** Generated initial component structure and Tailwind CSS layouts for shared UI components (`ItemTag.jsx`, `ClaimsPanel.jsx`, `MatchList.jsx`) and application pages (`Browse.jsx`, `PostItem.jsx`, `ItemPage.jsx`, `Claims.jsx`, `Monitoring.jsx`).
* **Documentation, Postman Collection, and Git History (Commit 10, Gemini):** Structured setup guides and endpoint tables in `README.md`, `docs/API.md`, `docs/DEMO_SCRIPT.md`, and `docs/GIT_WORKFLOW.md`, formatted sample requests in `postman/CampusFind.postman_collection.json`, and verified sequential Git commits.

## 3. How Output Was Checked

* **Automated Test Suite Execution:** Ran `pytest` across `tests/test_auth_and_items.py`, `tests/test_ai_and_monitoring.py`, and `tests/test_claims.py` to confirm that all endpoint status codes, validation rules, and database operations passed without regressions.
* **API Verification in Postman and Swagger UI:** Imported `CampusFind.postman_collection.json` into Postman and tested every endpoint against the local FastAPI server (`http://localhost:8000`) and Swagger UI (`http://localhost:8000/docs`) to verify bearer token authentication, error handling, and JSON payloads.
* **Full Stack Browser Testing:** Started the PostgreSQL container via `docker-compose.yml` alongside the Vite frontend (`http://localhost:5173`) and manually tested user registration, item posting, AI item description extraction, claim submission, claim approval, and watchdog alerts.
* **Code and Diff Inspection:** Reviewed every file line by line with `git diff` prior to staging commits, restored verified student IDs in `app/team.py` and `CONTRIBUTORS.md`, adjusted frontend styling, and confirmed all relative screenshot paths rendered on GitHub.

All system architecture decisions, business logic requirements, database entity relationships, security rules, and final integration testing were defined and verified directly by the team.