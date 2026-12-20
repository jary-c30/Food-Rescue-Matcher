# Project Notes

Working notes so the project can be picked up without the original chat history.

## Goal
Resume project for Summer 2027 internship applications: a FastAPI + PostgreSQL app that matches surplus food from donors (restaurants, grocers) to recipients (shelters, food banks) and groups pickups into routes for volunteer drivers.

## Status (as of 2026-12-19)
See [CHECKLIST.md](CHECKLIST.md) for the detailed, explained checklist.

- [x] Step 1: scaffolding (folders, config, `/health` endpoint + test, README)
- [x] Step 2: GitHub Actions CI (ruff + pytest)
- [x] Step 3: database foundation (SQLAlchemy, Alembic, Postgres via Docker Compose)
- [x] Step 4: models (`Donor`, `Recipient`, `Driver`, `Donation`) + initial migration
- [x] Extras: `scripts/seed.py`, `scripts/queries.sql`
- [x] Step 5: API layer and test database (driver endpoints deferred until routing)
  - [x] Pydantic schemas with validation + tests
  - [x] Test database (`food_rescue_test`), `TEST_DATABASE_URL`, `engine` and `db_session` fixtures with safety guards, isolation test
  - [x] Postgres service in CI
  - [x] Donor, recipient and donation endpoints with API tests (70 tests total)
  - [x] Donation status rules in `app/services/donation_status.py`, enforced by `PATCH /donations/{id}/status`
  - [ ] Driver endpoints (deferred)
- [ ] Recipient accepted food types + donation food category (needed for matching; first new migration)
- [ ] Matching service (with unit tests and a baseline comparison)
- [ ] Match/route tables and route grouping (driver capacity, time windows)
- [ ] Simulation script producing metrics for the README
- [ ] Optional: map frontend (Leaflet), row-locking concurrency test, design doc
- [ ] Polish: pin dependency versions, README details/screenshots

## Architecture: why the folders are separate
- `app/api/`: HTTP layer only (routes, status codes). No business rules.
- `app/services/`: business logic (matching, routing). No HTTP knowledge, so it is unit-testable.
- `app/models/`: SQLAlchemy classes describing database tables.
- `app/schemas/`: Pydantic classes describing what the API accepts/returns (kept separate from models so DB changes don't break the API and fields don't leak).
- `app/core/`: config, database engine/session, shared infrastructure.

Request flow: `api` validates with a schema -> calls a `service` -> reads/writes `models`.

## Design decisions
- **Separate `donors` and `recipients` tables** (not one `organizations` table): each has only the columns it needs; foreign keys stay clear. Shared columns live in `OrganizationMixin`.
- **Plain latitude/longitude floats, not PostGIS**: distance math (haversine) stays in testable Python. PostGIS is a possible later upgrade.
- **`donations.status` as string + CHECK constraint, not a native Postgres enum**: adding a status later is a simple constraint change. Values: available, matched, picked_up, delivered, expired.
- **Database URL uses `postgresql+psycopg2://`**: SQLAlchemy 2.x defaults plain `postgresql://` to psycopg v3, which is not installed.
- **Test DB safety guard**: `tests/conftest.py` refuses to run unless `TEST_DATABASE_URL` is set, differs from `DATABASE_URL`, and the database name ends in `_test`. It creates the test database if missing and builds tables with `create_all` (not Alembic) once per run.
- **`DonationStatus` lives in `app/core/enums.py`** so schemas do not import the database layer.
- **Business rules live in `app/services/`**: the donation status transitions are a plain function plus a lookup table, so they are unit tested without a database or web server. The API only translates a broken rule into HTTP **409 Conflict**.
- **Input rules stay off output schemas**: cross-field rules (pickup window order) are on `DonationCreate` only. `DonationRead` shares just the fields via `DonationBase`, so a stored row can always be returned.
- **Missing parent on create returns 404** (`POST /donations` with an unknown donor): checked in code so the client gets a clear message instead of a raw foreign-key error.
- **Paging**: `limit` (1-100, default 50) and `offset` (>= 0), always ordered by id so pages are stable.
- **Alembic reads `DATABASE_URL` from app settings** (`migrations/env.py`), so the app and migrations always agree.

## Running locally
```bash
source venv/bin/activate
cp .env.example .env            # values already match docker-compose.yml
docker compose up -d            # Postgres 17
alembic upgrade head            # create tables
python -m scripts.seed          # optional sample data
uvicorn app.main:app --reload
pytest
```
Practice SQL: `docker compose exec -T db psql -U food_rescue < scripts/queries.sql`

Reset the database: `docker compose down -v`, then `docker compose up -d` and `alembic upgrade head`.

If `docker` is not found in a terminal, open a new terminal, or run
`export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"`.

## Gotchas hit so far
- Homebrew Postgres failed (Command Line Tools too old), so Docker Desktop is used instead.
- Alembic autogenerate duplicated the status CHECK constraint; the duplicate was removed by hand in the migration.
- `app.core.config` builds `Settings()` on import, so CI sets dummy `DATABASE_URL`, `SECRET_KEY`, `ENVIRONMENT`.
- Unpinned ruff drifted (laptop 0.16.10 vs CI 0.17.0, new UP017 rule) and failed CI; ruff is now pinned in `requirements-dev.txt`. Pin the rest of the dependencies during polish.
- `app.main` now imports the database module, which loads settings, so **every test needs settings**: run `cp .env.example .env` locally (CI sets them in the workflow).
- A live check on the seeded data exposed a 500 that the tests missed (output schema re-applying an input rule, plus bad seed data). Tests only stored valid rows, so also try realistic data against a running app.
- In zsh, a loop variable named `path` is tied to `PATH` and breaks commands; use another name in shell loops.
- Starlette's `TestClient` shows a deprecation warning about `httpx` (harmless).

## Ideas that would make the project stand out
1. Matching as a scored, defensible algorithm (distance, accepted food types, capacity, expiry); compare greedy vs optimal assignment (Hungarian) with numbers.
2. Simulation script with hundreds of random records, reporting pounds rescued, miles driven, expired donations.
3. Routing with real constraints (capacity, time windows); nearest-neighbor + 2-opt vs naive.
4. Serious tests: unit tests for services, API tests on a real test DB, Postgres in CI.
5. Map view (Leaflet) with a README screenshot; `SELECT ... FOR UPDATE` concurrency test; one-page design doc.
Skip: microservices, Kubernetes, queues, ML. Be honest in the README: no real users, simple routing is a heuristic.

## Estimate
Roughly 35-40% of the planned work is done, but 0% of the part that makes the project stand out (matching, routing, measured results). Remaining: food-type fields and migration, matching with tests, match/route tables, route grouping, simulation, polish.
