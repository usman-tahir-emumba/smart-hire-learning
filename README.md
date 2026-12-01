# SmartHire

Core recruitment platform: recruiter, job and candidate management with JWT authentication, a job
posting lifecycle and per-job hiring stages. Built as a layered **Python + FastAPI** service backed by
PostgreSQL.

## Project overview

SmartHire is the backend for a workforce orchestration and recruitment product. 
Current features:

- **Accounts and sign-in**: recruiters and candidates register with email and password, then exchange
  them for a bearer access token (JWT).
- **Recruiters**: manage their own profile and own the jobs they post.
- **Jobs**: create, update, browse/search, and move through a posting lifecycle
  (`draft → published → closed`, with `reopen`). Each job has an ordered list of **hiring stages**
  (defaults: Applied → Screening → Interview → Offer), configurable while the job is a draft.
  Everyone sees published jobs; recruiters additionally see their own drafts and closed jobs.
- **Candidates**: register and manage their own profile; recruiters search candidates by skill, name
  and experience.

HTTP, business logic and persistence are kept in separate layers so the domain services can later be
reused by orchestration workflows and background workers without change.

## Architecture

```
                       ┌──────────────────────────────────────────────────┐
   HTTP request  ─────▶│  Middleware  request id + JSON logging,          │
                       │     │        body size limit                     │
                       │     ▼                                            │
                       │  Router      FastAPI routes; auth dependencies   │
                       │     │        (anonymous / account / recruiter)   │
                       │     ▼                                            │
                       │  Schemas     Pydantic validation and             │
                       │     │        normalization                       │
                       │     ▼                                            │
                       │  Service     business rules, ownership checks,   │
                       │     │        atomic state transitions            │
                       │     ▼                                            │
                       │  Models      SQLAlchemy 2 (async, asyncpg)       │
                       └─────┼────────────────────────────────────────────┘
                             ▼
                         PostgreSQL   constraints + foreign keys enforce invariants

   user_accounts 1─1 recruiters 1─* jobs 1─* job_hiring_stages
   user_accounts 1─1 candidates
```

Exception handlers map domain, validation, routing and database errors to a single response envelope.

### Container topology

```
┌──────┐ healthy  ┌──────────────────┐ completed  ┌─────────────────┐
│  db  │─────────▶│     migrate      │───────────▶│       api       │
└──────┘          └──────────────────┘            └─────────────────┘
 postgres:17       alembic upgrade head            uvicorn + FastAPI
                   then exits                      on python:3.12-slim
```

## Setup instructions

Prerequisites: Docker + Docker Compose. For running tests or developing outside Docker: Python 3.12.

```bash
docker compose up --build
```

- API: http://localhost:8000
- Interactive API docs: http://localhost:8000/docs (use **Authorize** to sign in)
- OpenAPI JSON: http://localhost:8000/openapi.json
- Database: localhost:5432

Compose supplies a development-only `JWT_SECRET_KEY`. Set your own in the shell or a root `.env` file
before running anywhere else.

> **Upgrading from the Node.js version:** the Python service starts from a fresh schema and uses a new
> Docker volume, `smarthire_postgres_data`. The old volume (`upskilling-emumba_db_data`) is no longer
> used and can be removed with `docker volume rm upskilling-emumba_db_data` once you no longer need its
> data.

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `JWT_SECRET_KEY` | **required** (compose: development value) | Signs access tokens; at least 32 characters |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Access token lifetime |
| `APP_ENV` | `development` | `development`, `test` or `production` |
| `LOG_LEVEL` | `INFO` | Log level for JSON logs |
| `MAX_PAGE_SIZE` | `100` | Upper bound for `limit` on list endpoints |
| `MAX_REQUEST_BODY_BYTES` | `1048576` | Larger bodies get `413` |
| `DB_HOST` / `DB_PORT` | `localhost` / `5432` (compose: `db`) | PostgreSQL location |
| `DB_USER` / `DB_PASSWORD` / `DB_NAME` | `smarthire` | PostgreSQL credentials and database used by the API |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `smarthire` | Used by the `db` container on first start |

### Local development (API on the host)

```bash
docker compose up -d db
cd backend
python -m venv .venv
.venv/Scripts/activate            # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # then set JWT_SECRET_KEY
alembic upgrade head
uvicorn smarthire.main:create_app --factory --reload
```

`alembic downgrade -1` undoes the most recent migration. `alembic check` confirms the models and the
migrations agree.

### Seed demo data

With the API running, create demo recruiters, jobs (one with a custom hiring pipeline) and candidates:

```bash
cd backend
python scripts/seed.py            # SEED_BASE_URL defaults to http://localhost:8000
```

Every demo account uses the password `SmartHire-demo-2026` (override with `SEED_PASSWORD`). Re-running
is safe for accounts (reported as already present); jobs are created again because they have no natural
unique key.

## API overview

Base URL: `http://localhost:8000`. Full schemas are at `/docs`. Every `{id}` must be a UUID, otherwise
the API answers `422` before touching the database. JSON fields are camelCase.

### Authentication

```bash
curl -X POST http://localhost:8000/auth/token \
  -d "username=rita.recruiter@talentsphere.example&password=SmartHire-demo-2026"
# {"access_token":"eyJ…","token_type":"bearer","expires_in":3600}

curl http://localhost:8000/auth/me -H "Authorization: Bearer eyJ…"
```

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/auth/token` | public | OAuth2 password form (`username` = email); returns a bearer token |
| GET | `/auth/me` | signed in | The account behind the token (`id`, `email`, `role`) |

### Recruiters

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/recruiters` | public | Register (`email`, `password` ≥ 8 chars, `fullName`, `companyName`) |
| GET | `/recruiters` | signed in | List/search: `name`, `companyName`; pagination `limit`, `offset` |
| GET | `/recruiters/{id}` | signed in | Get a recruiter |
| PATCH | `/recruiters/{id}` | self | Update profile (email is immutable) |
| DELETE | `/recruiters/{id}` | self | Delete account (`409` while you still own jobs) |

### Jobs

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/jobs` | recruiter | Create a draft owned by the caller (optional `hiringStages`, otherwise defaults) |
| GET | `/jobs` | public | Browse: published jobs, plus the caller's own jobs if a recruiter. Filters `status`, `skill`, `title`, `recruiterId`; pagination |
| GET | `/jobs/{id}` | public | Get a visible job, including its hiring stages |
| PATCH | `/jobs/{id}` | owner | Update (rejected when `closed`) |
| PUT | `/jobs/{id}/hiring-stages` | owner | Replace the ordered hiring stages (only while `draft`) |
| POST | `/jobs/{id}/publish` | owner | `draft → published` |
| POST | `/jobs/{id}/close` | owner | `draft/published → closed` |
| POST | `/jobs/{id}/reopen` | owner | `closed → draft` |
| DELETE | `/jobs/{id}` | owner | Delete a job and its hiring stages |

Example job creation (with `Authorization: Bearer …` of a recruiter):

```json
POST /jobs
{
  "title": "Senior Backend Engineer",
  "description": "Design and build scalable services and APIs.",
  "employmentType": "full_time",
  "requiredSkills": ["Python", "PostgreSQL"],
  "minExperience": 5,
  "hiringStages": [
    { "name": "Applied" },
    { "name": "Technical Interview", "isInterviewStage": true },
    { "name": "Offer" }
  ]
}
```

### Candidates

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/candidates` | public | Register (`email`, `password`, `fullName`, optional `phone`, `headline`, `experienceYears`, `skills`, `resumeUrl`) |
| GET | `/candidates` | recruiter | Search: `skill`, `name`, `minExperience`; pagination |
| GET | `/candidates/{id}` | recruiter or self | Get a candidate |
| PATCH | `/candidates/{id}` | self | Update profile (email is immutable) |
| DELETE | `/candidates/{id}` | self | Delete account |

### Platform

| Method | Path | Description |
|---|---|---|
| GET | `/health/live` | Liveness probe |
| GET | `/health/ready` | Readiness probe (checks the database; `503` when unreachable) |
| GET | `/docs` | Swagger UI |

### Error envelope

Every failure returns the same shape, carrying the request id for tracing:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "requestId": "0f8c…",
    "details": { "hiringStages": ["Hiring stage names must be unique within a job; 'offer' appears more than once"] }
  }
}
```

| HTTP | `code` | When |
|---|---|---|
| 400 | `MALFORMED_JSON` | Request body is not valid JSON |
| 401 | `UNAUTHORIZED` | Missing, invalid or expired token; wrong email or password |
| 403 | `FORBIDDEN` | Signed in, but the role or ownership does not allow the action |
| 404 | `NOT_FOUND` | Resource does not exist or is not visible to you; unknown route |
| 405 | `METHOD_NOT_ALLOWED` | Route exists, method does not |
| 409 | `CONFLICT` | Email already registered, or a related resource blocks the operation |
| 409 | `CONFLICT_STATE` | Illegal state transition (e.g. publishing a closed job) |
| 413 | `PAYLOAD_TOO_LARGE` | Body exceeds 1 MB |
| 422 | `VALIDATION_ERROR` | Invalid body, query parameter or path id; `details` maps field → messages |
| 500 | `INTERNAL_ERROR` | Unexpected failure (details are logged, never returned) |

## Tech stack explanation

| Technology | Role |
|---|---|
| **Python 3.12 + FastAPI** | HTTP API, dependency injection for auth and database sessions, OpenAPI generated from the code |
| **Pydantic v2 / pydantic-settings** | Request/response validation and normalization; typed configuration from environment variables |
| **SQLAlchemy 2 (async) + asyncpg** | Typed ORM models and non-blocking database access |
| **Alembic** | Versioned, reversible migrations, run by the `migrate` container before the API starts |
| **PostgreSQL 17** | Source of truth. Unique, check, foreign-key and enum constraints enforce invariants at the data layer |
| **PyJWT + pwdlib (Argon2)** | Signed bearer access tokens and memory-hard password hashing |
| **Uvicorn** | ASGI server |
| **Docker + Docker Compose** | Reproducible one-command environment with ordered start-up |
| **pytest + httpx** | Full-stack tests against a real PostgreSQL database |
| **Ruff + mypy (strict)** | Lint, formatting and static types |

## Testing

Tests delete every row between cases, so they run against a separate database whose name must end with
`_test` (the suite refuses to start otherwise). `DB_NAME` defaults to `smarthire_test` for tests.

```bash
docker compose up -d db
docker compose exec db psql -U smarthire -d postgres -c "CREATE DATABASE smarthire_test"

cd backend
pytest                    # applies migrations to smarthire_test, then runs the suite
ruff check . && ruff format --check .
mypy
```

The suite exercises the full stack (HTTP → service → real Postgres): authentication and token
rejection, role and ownership rules, constraint-backed behaviour (unique emails, foreign keys, enums,
GIN skill filters), a concurrent-publish race, and the codebase conventions.
