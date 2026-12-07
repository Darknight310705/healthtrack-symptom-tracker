# HealthTrack – Patient Symptom Tracker

HealthTrack is a small web app for a fictional health startup. Patients log
symptoms (a description, a 1–10 severity and when it happened) and see their
history in a table and a severity trend chart. Healthcare providers get a short
summary for each patient: average and peak severity, the most common symptom,
and whether things are improving or getting worse. It is built with **FastAPI +
Pydantic v2 + SQLAlchemy 2.0 + SQLite** and a **plain HTML/CSS/JavaScript**
front end served from the same origin. There is no build step and nothing else
to install.

> 📸 Screenshot: `docs/screenshot.png` – add after running.

---

## Contents

1. [Requirements coverage](#1-requirements-coverage)
2. [Quick start](#2-quick-start)
3. [Tests, coverage and lint](#3-tests-coverage-and-lint)
4. [API reference](#4-api-reference)
5. [Architecture](#5-architecture)
6. [Key decisions and trade-offs](#6-key-decisions-and-trade-offs)
7. [Edge cases handled](#7-edge-cases-handled)
8. [Testing strategy](#8-testing-strategy)
9. [What I'd do with more time](#9-what-id-do-with-more-time)
10. [AI usage](#10-ai-usage)

---

## 1. Requirements coverage

| Requirement | How it is met | Code | Tests |
|---|---|---|---|
| **MUST 1** – Data model: patient ID, description, severity 1–10, timestamp | `SymptomLog` table with `patient_id`, `symptom`, `severity`, `timestamp` (when it happened) and `created_at` (when it was saved). It also has a DB `CHECK (severity BETWEEN 1 AND 10)`, a composite `(patient_id, timestamp)` index and a `UTCDateTime` column type | `app/models.py`, `app/database.py`, `app/constants.py` | `tests/test_models.py`, `tests/test_repository.py`, `tests/test_app_wiring.py` |
| **MUST 2** – Endpoint to submit entries, validating non-empty description and severity 1–10 | `POST /api/symptoms` → `201`. Pydantic rejects blank or whitespace-only descriptions, severities outside 1–10, and non-integers (`5.5`, `"5"`, `true`). Errors come back as `422` with a message for each field | `app/schemas.py`, `app/api/symptoms.py`, `app/errors.py`, `app/services.py` | `tests/test_create_symptom.py`, `tests/test_validation_edge_cases.py` |
| **MUST 3** – Retrieve all logs for a patient sorted by timestamp | `GET /api/patients/{id}/symptoms?order=asc\|desc`. Sorting happens in SQL with `ORDER BY timestamp, id` | `app/repository.py`, `app/api/symptoms.py` | `tests/test_list_symptoms.py`, `tests/test_repository.py` |
| **SHOULD 1** – Front end to enter symptoms and view them in a table | Single page at `/`: patient selector, a form with character counter, severity slider and date-time picker, and a history table with a sort toggle | `static/index.html`, `static/js/main.js`, `static/js/ui.js`, `static/js/validation.js`, `static/styles.css` | `tests/test_frontend_served.py` (serving, MIME types, no inline code, no `innerHTML`) |
| **SHOULD 2** – Front-end error handling for submission failures | `api.js` sorts every failure into one kind: network, timeout (8 s via `AbortController`), 422, 5xx, other 4xx, or a non-JSON response. The UI keeps the user's input, shows a clear message, and offers **Retry**, which sends the *same* payload again. 422 messages appear next to the matching fields | `static/js/api.js`, `static/js/main.js`, `static/js/ui.js` | Checked manually in the browser (see [Demoing the network error](#demoing-the-network-error)) |
| **COULD 1** – Line chart of severity over time | Chart.js line chart with a fixed 0–10 axis, points coloured by severity band and tooltips. If Chart.js can't load, the page shows a "chart unavailable" note and keeps working | `static/js/chart.js` | `tests/test_frontend_served.py` (pinned version, SRI, CSP) |
| Extra – provider insights | `GET /api/patients/{id}/summary` returns count, average, max, latest entry, most common symptom and trend (improving / worsening / stable / insufficient data) | `app/services.py` | `tests/test_summary.py` |

---

## 2. Quick start

Requires **Python 3.11+** (the CI workflow tests 3.11 and 3.13 on Ubuntu and Windows; developed locally on Python 3.14 on Windows).

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

> If PowerShell blocks the activation script, run
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or skip activation
> and call `.\.venv\Scripts\python -m uvicorn app.main:app --reload`.

Then open:

- **App:** <http://127.0.0.1:8000>
- **Interactive API docs (Swagger UI):** <http://127.0.0.1:8000/docs>

The SQLite database (`healthtrack.db`) is created automatically on first start.
It is git-ignored.

**Optional demo data.** This adds about three weeks of entries for
`patient-001` (improving migraines) and `patient-002` (worsening cough):

```bash
python scripts/seed_demo_data.py
```

Running it again replaces only those two patients' entries.

**Configuration.** The only setting is `DATABASE_URL` (default
`sqlite:///./healthtrack.db`); see `.env.example`. You can set it in your shell,
or copy `.env.example` to `.env` and start with
`uvicorn app.main:app --env-file .env`. There are no secrets in this project.

### Demoing the network error

With the page open and a patient selected, either **stop the server (Ctrl+C)**
or open **DevTools → Network → Offline**, then submit a symptom. You'll see
*"Couldn't reach the server. Check your connection and try again."* with a
**Retry** button, and your input stays in the form. Start the server again (or
go back online) and click **Retry**: the same entry is saved and the table,
chart and summary refresh.

---

## 3. Tests, coverage and lint

```bash
pytest --cov=app --cov-report=term-missing   # 148 tests, ~99% coverage of app/ (fails under 90%)
ruff check .                                 # lint (pycodestyle, pyflakes, isort, bugbear, bandit, ...)
ruff format --check .                        # formatting
```

All three run in GitHub Actions on every push and pull request
(`.github/workflows/ci.yml`).

---

## 4. API reference

Base path `/api`. All requests and responses are JSON. Datetimes in responses
are always ISO 8601 **UTC** (ending in `Z`).

| Method & path | Purpose | Success |
|---|---|---|
| `POST /api/symptoms` | Log a symptom | `201` + created record |
| `GET /api/patients/{patient_id}/symptoms?order=asc\|desc` | Patient history, sorted by `timestamp` (default `asc` = oldest first) | `200` |
| `GET /api/patients/{patient_id}/summary` | Provider insights | `200` |
| `GET /api/health` | Liveness check | `200 {"status": "ok"}` |

### Request body for `POST /api/symptoms`

| Field | Rules |
|---|---|
| `patient_id` | required string, trimmed, 1–64 chars, `^[A-Za-z0-9_-]+$` |
| `symptom` | required string, trimmed, 1–500 chars after trimming (blank or whitespace-only is rejected) |
| `severity` | required **strict integer** 1–10 (rejects `0`, `11`, `5.5`, `"5"`, `true`, `null`) |
| `timestamp` | optional ISO 8601 string. If omitted, the server uses the current time. A value **without an offset is treated as UTC**. Times more than 5 minutes in the future, or before 1900-01-01, are rejected |

Unknown fields (including `id` and `created_at`) are rejected.

### Examples

**Create an entry** – bash:

```bash
curl -X POST http://127.0.0.1:8000/api/symptoms \
  -H "Content-Type: application/json" \
  -d '{"patient_id":"patient-007","symptom":"Throbbing headache","severity":6,"timestamp":"2026-12-01T14:30:00+05:30"}'
```

PowerShell:

```powershell
$body = @{ patient_id = "patient-007"; symptom = "Throbbing headache"; severity = 6; timestamp = "2026-12-01T14:30:00+05:30" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/symptoms -ContentType "application/json" -Body $body
```

Response `201` (note the `+05:30` time was normalised to UTC):

```json
{
  "id": 9,
  "patient_id": "patient-007",
  "symptom": "Throbbing headache",
  "severity": 6,
  "timestamp": "2026-12-01T09:00:00Z",
  "created_at": "2026-12-06T20:04:14.729083Z"
}
```

**Validation error** (`"symptom": "   "`, `"severity": 11`) → `422`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request contains invalid data",
    "details": [
      { "field": "symptom", "message": "Symptom description must be text of 1-500 characters and cannot be blank" },
      { "field": "severity", "message": "Severity must be an integer between 1 and 10" }
    ]
  }
}
```

Other examples of `details`: `{"field": "timestamp", "message": "Timestamp cannot be in the future"}`,
`{"field": "body", "message": "Request body is not valid JSON"}`,
`{"field": "order", "message": "Order must be either 'asc' or 'desc'"}`,
`{"field": "is_admin", "message": "Unknown field 'is_admin' is not allowed"}`.

**History** – bash: `curl "http://127.0.0.1:8000/api/patients/patient-007/symptoms?order=desc"`

PowerShell: `Invoke-RestMethod "http://127.0.0.1:8000/api/patients/patient-007/symptoms?order=desc"`

```json
{
  "patient_id": "patient-007",
  "count": 1,
  "items": [
    { "id": 9, "patient_id": "patient-007", "symptom": "Throbbing headache", "severity": 6,
      "timestamp": "2026-12-01T09:00:00Z", "created_at": "2026-12-06T20:04:14.729083Z" }
  ]
}
```

An unknown patient returns `200` with `"count": 0, "items": []`.

**Summary** (example output) – bash: `curl http://127.0.0.1:8000/api/patients/patient-001/summary`

PowerShell: `Invoke-RestMethod http://127.0.0.1:8000/api/patients/patient-001/summary`

```json
{
  "patient_id": "patient-001",
  "count": 6,
  "average_severity": 4.8,
  "max_severity": 8,
  "latest_entry": { "id": 8, "patient_id": "patient-001", "symptom": "Migraine", "severity": 2,
                    "timestamp": "2026-12-04T19:57:24.311000Z", "created_at": "2026-12-06T19:57:24.360198Z" },
  "most_common_symptom": "Migraine",
  "trend": "improving"
}
```

`trend` is the sign of a least-squares slope of severity per day over the
**last 14 days**. It needs at least 3 entries in that window (otherwise
`insufficient_data`). A slope smaller than 0.1 points/day counts as `stable`.

### Error envelope

Every error has the same shape. `code` is one of `validation_error` (422),
`not_found` (404), `http_error` (other 4xx such as 405) or `internal_error`
(500). An unhandled exception is logged server-side with its full traceback,
but the client only ever sees
`{"error": {"code": "internal_error", "message": "Something went wrong on our side. Please try again later.", "details": []}}`.

---

## 5. Architecture

```
 Browser (static/index.html + ES modules)
   │  main.js ─ wires events, state           ui.js ─ DOM rendering (textContent only)
   │  api.js  ─ fetch + timeout + error kinds  validation.js ─ mirrors server rules
   │  chart.js ─ Chart.js (CDN, SRI, graceful fallback)
   │
   │  same-origin JSON over HTTP
   ▼
 FastAPI app (app/main.py: create_app, security-headers middleware, static files)
   │
   ├─ app/api/symptoms.py   thin route handlers (HTTP ⇄ service calls)
   ├─ app/schemas.py        Pydantic request/response models, all input validation
   ├─ app/errors.py         one error envelope + exception handlers
   ▼
 app/services.py           business logic: default timestamp, summary, trend maths
   ▼
 app/repository.py         data access only (parameterised SQLAlchemy queries)
   ▼
 SQLAlchemy 2.0 ORM        app/models.py (SymptomLog), app/database.py (engine, UTCDateTime)
   ▼
 SQLite (healthtrack.db)   CHECK constraint + composite (patient_id, timestamp) index
```

**Where to look**

| Layer | Files | Start with |
|---|---|---|
| Validation rules | `app/schemas.py`, `app/constants.py` | `SymptomLogCreate`, `_timestamp_in_allowed_range` |
| HTTP routes | `app/api/symptoms.py` | `create_symptom`, `list_patient_symptoms` |
| Error handling | `app/errors.py` | `_friendly_message`, `handle_unexpected_error` |
| Business logic | `app/services.py` | `severity_slope_per_day`, `classify_trend` |
| Data access | `app/repository.py` | `list_by_patient` |
| Persistence | `app/models.py`, `app/database.py` | `SymptomLog`, `UTCDateTime` |
| Security headers | `app/security.py` | `CONTENT_SECURITY_POLICY` |
| Front end | `static/js/*.js` | `api.js` (`request`, `ApiError`), `main.js` (`submitPayload`) |

---

## 6. Key decisions and trade-offs

- **FastAPI + Pydantic.** Validation is written as type annotations, so one
  model gives runtime checks, clear 422 errors and free OpenAPI docs at `/docs`.
- **SQLite.** No setup needed and a single file. The trade-off is that only one
  writer can work at a time. To move to PostgreSQL, change `DATABASE_URL` and
  add a driver; no queries are SQLite-specific.
- **Strict integer severity.** `StrictInt` + `Field(ge=1, le=10)`. Without strict
  mode Pydantic would accept `"5"` or `true` (which is `1`) and quietly store
  data the patient never meant to send.
- **Trimming + max lengths.** Text is stripped before the length check, so
  `"   "` is treated as empty. Limits (64 / 500) match the column sizes.
- **UTC everywhere.** SQLite drops timezone information, so a value saved as
  `14:00+05:30` would come back as a naive `14:00`, which is a different
  moment. The `UTCDateTime` type stores naive UTC and returns aware UTC, and a
  round-trip test proves it. Naive input is treated as UTC (documented); the UI
  always sends the user's offset.
- **Sorting in SQL** with `id` as a tie-breaker. The database does the sort, and
  the composite `(patient_id, timestamp)` index serves both the filter and the
  order. Entries with equal timestamps always come back in the same order. The
  index's leading column also covers plain `patient_id` lookups, so a second
  single-column index would be redundant.
- **Empty list, not 404, for unknown patients.** There is no patient registry or
  auth in scope, so "no history yet" is a valid state. A 404 would also make a
  new patient's first visit look like an error.
- **DB `CHECK` constraint as a second safeguard.** The API already validates
  severity; the constraint protects against scripts, future endpoints and bugs.
  A test inserts severity 11 through the repository and expects an
  `IntegrityError`.
- **Vanilla JS, no build step.** Small ES modules are enough for one page, and
  anyone can run the app with only Python installed. The trade-off compared with
  React: more manual DOM code and no component tests. That is acceptable at this
  size and would be revisited as the UI grows.
- **Chart.js from a CDN with a fallback.** The version is pinned (4.6.3) and
  loaded with Subresource Integrity, on demand. If the CDN fails or takes longer
  than 10 s, the form, table and summary keep working and a note explains the
  chart is unavailable.
- **One error envelope** for validation, 404, 405 and 500 errors. The front end
  parses one shape, and per-field messages map straight onto inputs.
- **Future timestamps rejected, with 5 minutes of tolerance** for clock skew
  between the patient's device and the server. Dates before 1900 are rejected
  as almost certainly typos.
- **Security headers.** `nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, a restrictive `Permissions-Policy`, and a
  strict CSP: scripts only from `'self'` and the exact Chart.js path, no inline
  scripts or styles. `/docs` gets its own, slightly looser CSP because Swagger UI
  needs inline bootstrap code; ReDoc is disabled. API responses are
  `Cache-Control: no-store`.
- **No CORS.** The UI is served from the same origin as the API, so no CORS
  middleware is needed and none is enabled.
- **XSS.** The API stores user text exactly as sent; a test checks that
  `<script>alert(1)</script>` is returned unchanged. Escaping is the job of
  whatever renders it, and the UI only uses `textContent`. A test checks that the
  JS never assigns `innerHTML`.
- **No authentication (per the brief).** A real health app would need: user
  authentication (OIDC), per-patient authorization (a patient sees only their own
  data; providers see only their own patients), TLS, encryption at rest, audit
  logs of every read and write, data retention rules, and HIPAA/GDPR-style
  compliance (BAAs, breach procedures). Right now anyone who can reach the server
  can read any patient's data by ID.

---

## 7. Edge cases handled

- Empty, whitespace-only, missing, `null` or non-string symptom; symptom over
  500 characters (exactly 500 is accepted).
- Severity `0`, `11`, negative, `5.5`, `5.0`, `"5"`, `true`/`false`, `null`,
  missing (boundaries `1` and `10` are accepted).
- Patient ID empty, too long, containing spaces, `../`, `<x>`, quotes or SQL-like
  text, both in the body and in the URL path.
- Timestamps that are in the future (beyond the 5-minute tolerance), before
  1900, garbage strings, impossible dates, numbers or booleans; naive values
  treated as UTC; offsets normalised.
- Extra or unknown fields (e.g. `id`, `created_at`, `is_admin`), malformed JSON,
  a missing body, or a JSON array/string instead of an object.
- Invalid `order` value; unknown patient (empty list); equal timestamps
  (deterministic order); timestamps in different offsets sorted by real moment,
  not by clock text.
- Unicode and emoji in symptoms; HTML/script text stored as data and rendered
  safely.
- Unhandled server errors: a generic 500 with no traceback or secrets in the
  response, still sent with security headers.
- UI: double submission blocked; timeouts; server unreachable; 5xx; non-JSON
  responses (e.g. a proxy error page); stale responses ignored when switching
  patient quickly; `localStorage` unavailable (private mode); Chart.js CDN
  blocked.

---

## 8. Testing strategy

- **148 pytest tests, about 99% branch coverage of `app/`.** The run fails if
  coverage drops below 90%.
- **Isolated database per test.** `tests/conftest.py` creates a fresh SQLite file
  under pytest's `tmp_path` for every test, builds the real app with
  `create_app(create_tables=False)`, and overrides the `get_db` dependency to use
  that file. Tests never touch `healthtrack.db` and can run in any order.
- **Layers:**
  - API tests through FastAPI's `TestClient`: happy paths, a large parametrized
    set of validation cases, sorting, isolation between patients, summary, and
    security headers.
  - Repository and model tests: the DB constraint, the UTC round-trip, the index.
  - Pure unit tests of the trend maths.
  - The seed script.
  - Front-end serving tests: MIME types, no inline scripts, no `innerHTML`, a
    pinned Chart.js with SRI that the CSP allows, and UTF-8 files.
- **Not automated:** browser behaviour (that error messages, Retry and the chart
  render correctly). See *What I'd do with more time*.

---

## 9. What I'd do with more time

- **Authentication and per-patient authorization** (OIDC; patients vs.
  providers), plus audit logging.
- **Alembic migrations** instead of `create_all` on startup.
- **PostgreSQL** in production (concurrent writers, `timestamptz`), plus
  connection pooling settings.
- **Pagination** (keyset on `(timestamp, id)`, which the index already supports)
  and date-range filters.
- **Editing and deleting entries** (soft delete for auditability).
- **Provider dashboard** across patients: flags for worsening trends, filtering.
- **Front-end tests** with Playwright: the form, error and Retry flows, the chart
  fallback, and accessibility checks with axe.
- **Docker** image and docker-compose for one-command setup.
- **Rate limiting** and request size limits.
- **i18n** of UI strings and API error messages.

---

## 10. AI usage

- **Tool:** Claude Code (Anthropic). I gave it a detailed written specification
  (requirements, tech stack, project structure, data model, API contract,
  validation rules, test plan and commit plan), and it generated the initial
  implementation, tests, front end and README from that.
- **What it touched:** essentially every file in the repository was drafted by
  it from my spec. That covers the back end (`app/`), the front end
  (`static/`), the tests (`tests/`), the seed script, the CI workflow, the
  configuration files and this README. It also ran the tests, linter and a
  browser smoke test during generation, and made the commits phase by phase.

> ## AI usage

I used Claude Code (Anthropic) to help develop this project. It assisted with the backend, front end, tests, demo data script, CI workflow, configuration, and README. I also used ChatGPT to review the project against the brief and help run it locally; ChatGPT did not edit the source files.

With ChatGPT’s help, I confirmed the app starts, the health endpoint responds, and a demo symptom can be saved and displayed in the history and summary. GitHub Actions showed a successful status check for the latest commit. I did not run pytest or Ruff locally during this review.

I personally reviewed **[name the code or features you reviewed]** and **[describe what you changed, corrected, or chose not to use]**., and what I changed or rejected afterwards.

---

Licensed under the [MIT License](LICENSE).
