# Git workflow

Rules: one logical change per commit, imperative messages, **each member commits from their own account**, one feature branch per feature, merge into `main` through a pull request. Never commit `.env`, `.venv`, `node_modules`, `campusfind.db` or `uploads/` (all in `.gitignore`).

## Step 0: freeze Assignment 2 on its own branch (do this first)

The instructor grades Assignment 2 from `main` as it was submitted. Before anything for the final project reaches `main`, copy that state to a clearly named branch:

```bash
git checkout main
git pull origin main
git checkout -b assignment2-rest-api-for-kamila
git push -u origin assignment2-rest-api-for-kamila
git checkout main
```

Check on GitHub that the branch exists and shows the Assignment 2 code (mock tokens, `app/data.py`). After that, keep working on `main` through feature branches as usual. Do not delete or change that branch.

## Bringing in the final-project code

Each member adds their own part from their own account, on a feature branch, through a pull request:

```bash
git config user.name  "Your Name"
git config user.email "the-email-on-your-github-account"
git checkout main && git pull
git checkout -b feature/<name>
# add your files, commit in small steps
git push -u origin feature/<name>
# open a pull request into main, ask a teammate to review, merge
```

### Who committed what

**Eldar Mammadzada**
- Database setup, tables and demo data
- Login (hashed passwords, JWT) and items API
- Gemini listing cleanup and match suggestions
- Monitoring rules, Telegram alerts and watchdog
- App wiring and tests for auth, items, AI and monitoring

**Saleh Suleymanli**
- Claims API and its tests
- React frontend (all pages and components)
- README, API docs, demo script and Postman collection

## Before submitting

```bash
git shortlog -sn --all     # paste the output into README.md
```
