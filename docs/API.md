# CampusFind API reference

Base URL: `http://localhost:8000/api/v1`. Interactive docs: `http://localhost:8000/docs`.

## Conventions

**Authentication.** Log in, then send `Authorization: Bearer <token>` on every request except `/greeting`, `/health`, `/meta`, `/auth/register` and `/auth/login`. Tokens are JWTs valid for 24 hours.

**Envelope.** Every JSON response uses one of two shapes:

```json
{ "success": true, "message": "Items retrieved successfully.", "data": [ ... ], "meta": { "total": 11, "page": 1, "perPage": 12 } }
```
```json
{ "success": false, "error": { "code": "VALIDATION_ERROR", "message": "The request contains invalid or missing fields.",
  "details": [ { "field": "title", "message": "Title is required and must be a string of 3 to 100 characters." } ] } }
```

**Error codes**

| Code | HTTP | When |
|---|---|---|
| `VALIDATION_ERROR` | 400 | Missing or invalid fields, query parameters or path IDs |
| `INVALID_JSON` | 400 | Body is not valid JSON |
| `UNAUTHORIZED` | 401 | Token missing, invalid or expired |
| `INVALID_CREDENTIALS` | 401 | Wrong email or password |
| `FORBIDDEN` | 403 | Logged in but not allowed (e.g. editing someone else's post) |
| `NOT_FOUND` | 404 | Resource doesn't exist or isn't visible to you |
| `METHOD_NOT_ALLOWED` | 405 | Wrong HTTP method |
| `CONFLICT` | 409 | Duplicate post, claim already decided, item already returned, ... |
| `PAYLOAD_TOO_LARGE` | 413 | JSON body over 10 KB or photo over 5 MB |
| `UNSUPPORTED_MEDIA_TYPE` | 415 | Uploaded file isn't a JPEG, PNG, WebP or GIF |
| `INTERNAL_ERROR` | 500 | Unexpected error (details only in the server log) |

**Visibility rules**
- Active posts are visible to every logged-in student. Resolved posts are visible only to the poster, admins and students who claimed them. Anything else returns 404.
- `secretDetail` is returned only to the poster and admins.
- Only the poster (or an admin) can edit, delete, resolve, upload photos, see matches and approve or reject claims.
- Contact emails appear on a claim only after it is approved.

## Public

| Method | Path | Description |
|---|---|---|
| GET | `/greeting` | HTML page with team and endpoints |
| GET | `/health` | `{"status","database","databaseEngine","ai","telegram"}`. Returns 503 if the DB is down. |
| GET | `/meta` | `{"types","categories","locations":[{id,name}],"aiEnabled"}` |

## Auth

| Method | Path | Body | Result |
|---|---|---|---|
| POST | `/auth/register` | `{"name","email","password"}` (password 8+ chars with a letter and a digit) | 201 `{token, user}`. 409 if the email exists. |
| POST | `/auth/login` | `{"email","password"}` | 200 `{token, user}` or 401 `INVALID_CREDENTIALS` |
| GET | `/auth/me` | | the current user |

```bash
curl -X POST localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"leyla@campusfind.test","password":"Password123"}'
```

## Items

| Method | Path | Description |
|---|---|---|
| GET | `/items` | Browse. Query: `type`, `category`, `locationId`, `dateFrom`, `dateTo`, `search`, `page`, `perPage` (≤100), `mine=true` (your posts, any status, plus `pendingClaims` and `matchCount`), `status` (with `mine=true` or admin), `ownerId` (admin) |
| GET | `/items/{id}` | One item. The poster also gets `pendingClaims` and `matchCount`; others get `myClaim`. |
| POST | `/items` | Create (201). Matching starts in the background. |
| PUT | `/items/{id}` | Replace the editable fields. A resolved item must be reopened (`"status":"active"`) to edit. |
| DELETE | `/items/{id}` | Delete with its claims, matches and photo |
| POST | `/items/{id}/resolve` | Mark as returned. Pending claims are rejected in the same transaction. |
| POST | `/items/{id}/photo` | `multipart/form-data` with `file` (JPEG/PNG/WebP/GIF, ≤5 MB). Served from `photoUrl`. |
| DELETE | `/items/{id}/photo` | Remove the photo |
| GET | `/items/{id}/matches` | AI match suggestions, best first (poster only) |
| POST | `/items/{id}/matches/refresh` | Recompute matches now |

Item body:

```json
{
  "type": "found",
  "title": "Black over-ear headphones",
  "description": "Found black Sony headphones left on a desk.",
  "category": "electronics",
  "locationId": 1,
  "locationDetail": "2nd floor",
  "date": "2026-12-12",
  "secretDetail": "Small scratch on the left ear cup",
  "verificationPrompt": "What damage or marks are on the headphones?"
}
```

`type`, `title` (3–100), `category` (`electronics, documents, keys, bags, clothing, accessories, books, other`), `locationId` and `date` (YYYY-MM-DD, not in the future) are required. `secretDetail` and `verificationPrompt` are only allowed on found items. A 409 is returned if you already have an active post of the same type with the same title.

Item response (as the poster):

```json
{
  "id": 3, "type": "found", "title": "Black over-ear headphones", "description": "...", "category": "electronics",
  "location": {"id": 1, "name": "Library"}, "locationDetail": "2nd floor", "date": "2026-12-12", "status": "active",
  "hasSecret": true, "verificationPrompt": "What damage or marks are on the headphones?",
  "secretDetail": "Small scratch on the left ear cup",
  "photoUrl": "/uploads/3f1c....jpg", "owner": {"id": 2, "name": "Murad Karimov"}, "isMine": true,
  "createdAt": "2026-12-12T09:15:00Z", "updatedAt": "2026-12-12T09:15:00Z", "resolvedAt": null,
  "pendingClaims": 1, "matchCount": 1
}
```

Match:

```json
{ "id": 7, "score": 92, "reason": "Same black Sony over-ear headphones, same library floor, found a day later",
  "source": "gemini", "item": { "...the other item..." } }
```

## Claims

| Method | Path | Description |
|---|---|---|
| POST | `/items/{id}/claims` | `{"message", "verificationAnswer"}`. The answer is required when the item has a private detail. Only active found items, never your own, one pending claim at a time, 3 claims per item at most. |
| GET | `/items/{id}/claims` | The poster sees all claims, with `secretDetail` next to each answer. Others see only their own. |
| GET | `/claims?role=sent` | Claims you made (default) |
| GET | `/claims?role=received` | Claims on your items |
| PATCH | `/claims/{id}` | `{"status":"approved"}` or `"rejected"` (finder), `"withdrawn"` (claimant). Approving resolves the item and rejects the other pending claims in one transaction, then shares contact emails. |

## AI

| Method | Path | Description |
|---|---|---|
| POST | `/ai/cleanup` | `{"text": "lost my black jbl earbuds at the cafeteria yesterday", "type": "lost"}` → `{title, description, category, type, location, date, source}`. `source` is `gemini` or `fallback`. Nothing is saved. |

## Admin (role `admin`)

| Method | Path | Description |
|---|---|---|
| GET | `/admin/metrics` | Request/error/latency counters, AI stats, 15-minute timeline, table counts, last 20 alerts |
| POST | `/admin/monitor/run` | Run the alert rules now |
| POST | `/admin/alerts/test` | Send a test message to Telegram |
| POST | `/admin/simulate-error` | Returns a 500 on purpose (for demoing the server-error alert) |
