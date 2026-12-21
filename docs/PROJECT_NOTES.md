# Project Notes

Working notes so the project can be picked up without the original chat history.

## Goal
Resume project for Summer 2027 internship applications: a FastAPI + PostgreSQL app that matches surplus food from donors (restaurants, grocers) to recipients (shelters, food banks) and groups pickups into routes for volunteer drivers.

## Start here (for a new session)
1. Read this file and [CHECKLIST.md](CHECKLIST.md), then run `git log --oneline -15`.
2. The next task is the **scoring** step of matching (see below). Everything before it is done, pushed, and green in CI (109 tests).
3. Work style that has been working: one small step at a time; explain what and why (with an analogy) before writing; show a summary of what changed; verify live against the running app and the seeded dev data, not only with tests; deliberately break a rule to confirm a test can fail; commit and push only when asked; be honest about flaws and limits.
4. Before running anything database-related: Docker Desktop must be running, then `docker compose up -d`. If `docker` is not found, use `export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"`. Tests and the app need settings: `cp .env.example .env`, or in a throwaway shell `set -a; . ./.env.example; set +a`.

## Status (as of 2026-12-21)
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
- [x] Food categories (donation category, recipient accepted categories) + backfilling migration
- [x] README rewritten; haversine distance; matching eligibility filter
- [ ] Matching service: scoring, greedy and optimal assignment (next: scoring) (with unit tests and a baseline comparison)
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
- **Food categories are text + CHECK constraints**, like status. Recipients store a Postgres `text[]` with two CHECKs (non-empty; contained in the known list, via `<@`). The API converts enums to plain strings when saving arrays.
- **The migration backfills existing rows** (add column with a temporary server default, drop the default, add CHECK). Autogenerate cannot do this and does not create CHECK constraints, so the migration was hand-edited.
- **Matching logic works on plain snapshot objects** (`DonationSnapshot`, `RecipientSnapshot`), not ORM models, so it needs no database or settings. `now` is always passed in, never read from the clock.
- **Capacity is supplied by the caller** as `remaining_capacity_lbs`; `None` means no stated limit (a deliberate choice, one line to change). Computing remaining capacity needs the future `matches` table.
- **Distance is straight-line haversine in miles**, not driving distance; fine for ranking and grouping nearby places.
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
- CI builds test tables with `create_all`, so it does **not** run migrations; a broken migration would only be caught by hand (add an `alembic upgrade head` CI step).
- The dev database still has all seeded donations as `packaged` (the migration default). Reset with `docker compose down -v`, `up -d`, `alembic upgrade head`, `python -m scripts.seed` for realistic data.
- In shell scripts, a command stored in a variable (`PSQL="docker compose exec ..."`) does not word-split in zsh; use a function.
- Starlette's `TestClient` shows a deprecation warning about `httpx` (harmless).

## Next: matching plan (decided, not yet built)
1. **Scoring** (`app/services/`): for each eligible pair, `score = w_distance * closeness + w_slack * time_slack`, each term scaled to 0..1, weights as named constants with tests. Closeness from haversine; slack from time left before `min(pickup_end, expires_at)`.
2. **Urgency** is handled in assignment, not scoring: process donations expiring soonest first.
3. **Greedy assignment**, then **optimal assignment** (Hungarian), and compare total distance on simulated data. Needs a new dependency (scipy) in `requirements.txt`.
4. **`matches` table** (migration) so `matched` records which recipient, and remaining capacity can be computed; use row locking to stop double-matching.
5. **Simulation script** (`scripts/`) printing measured results for the README. Only quote numbers it actually prints; label data as simulated.
6. Then routing (capacity and time windows), driver endpoints, polish. Authentication and deployment are optional.

## Ideas that would make the project stand out
1. Matching as a scored, defensible algorithm (distance, accepted food types, capacity, expiry); compare greedy vs optimal assignment (Hungarian) with numbers.
2. Simulation script with hundreds of random records, reporting pounds rescued, miles driven, expired donations.
3. Routing with real constraints (capacity, time windows); nearest-neighbor + 2-opt vs naive.
4. Serious tests: unit tests for services, API tests on a real test DB, Postgres in CI.
5. Map view (Leaflet) with a README screenshot; `SELECT ... FOR UPDATE` concurrency test; one-page design doc.
Skip: microservices, Kubernetes, queues, ML. Be honest in the README: no real users, simple routing is a heuristic.

## Estimate
Roughly 40-45% of the planned work is done (distance and eligibility finished; scoring, assignment, matches table, simulation and routing remain), but 0% of the part that makes the project stand out (matching, routing, measured results). Remaining: food-type fields and migration, matching with tests, match/route tables, route grouping, simulation, polish.
