# Project Checklist

What is done, in plain language, and what is left. Update this as work lands.

Last updated: 2026-12-21

## Step 1: Scaffolding
- [x] **Git repo and virtual environment.** Version history from day one; `venv/` keeps this project's packages separate from the rest of the machine.
- [x] **Folder structure** (`app/api`, `services`, `models`, `schemas`, `core`, plus `tests/`, `scripts/`). Each layer has one job, so logic stays easy to find and test.
- [x] **Dependencies** in `requirements.txt` (runtime) and `requirements-dev.txt` (tools like pytest and ruff).
- [x] **Config loading** (`app/core/config.py`). Settings come from environment variables, so secrets never live in code. `.env.example` shows the shape; the real `.env` is gitignored.
- [x] **`GET /health` endpoint and test.** The smallest working slice of the app, proving the whole setup runs.
- [x] **README skeleton.** Problem statement, planned features, stack, how to run.

## Step 2: Continuous integration
- [x] **GitHub Actions workflow** (`.github/workflows/ci.yml`). On every push it installs dependencies, runs ruff, then runs pytest on a clean machine.
- [x] **CI badge in the README.** Shows at a glance whether `main` is passing.
- [x] **Pinned ruff version.** CI once failed because a newer ruff than my laptop's added a rule. Pinning keeps lint results the same everywhere.

## Step 3: Database foundation
- [x] **Postgres in Docker** (`docker-compose.yml`). One command starts the database, and `down -v` resets it.
- [x] **SQLAlchemy engine and sessions** (`app/core/database.py`). One session per request through the `get_db` dependency, always closed afterward.
- [x] **Alembic migrations.** Version control for the database structure; reads the URL from app settings so the app and migrations always agree.
- [x] **Explicit driver in the URL** (`postgresql+psycopg2://`). SQLAlchemy 2.x defaults to a different driver that is not installed.

## Step 4: Models and first migration
- [x] **Four models:** `Donor`, `Recipient`, `Driver`, `Donation`. Donors and recipients are separate tables, with shared columns in one mixin.
- [x] **Donation status** stored as text with a CHECK constraint (available, matched, picked_up, delivered, expired). The database rejects invalid values even if app code has a bug.
- [x] **Plain latitude/longitude** columns instead of PostGIS, so distance math stays in testable Python.
- [x] **Initial migration**, tested upgrade, downgrade, upgrade. Alembic autogenerate duplicated a constraint, which I removed by hand.
- [x] **Seed script and practice SQL** (`scripts/seed.py`, `scripts/queries.sql`): sample data plus six queries covering joins, grouping, and a haversine distance calculation.

## Step 5: API layer and test database (in progress: driver endpoints left)
- [x] **Pydantic schemas** for all four resources. Separate Create and Read shapes, with validation: coordinate ranges, positive quantities, valid emails, timezone-aware times, pickup window in a sensible order.
- [x] **Schema tests** (13 tests, no database needed).
- [x] **`DonationStatus` moved to `app/core/enums.py`** so schemas do not depend on the database layer.
- [x] **Test database created** (`food_rescue_test`), separate from dev data.
- [x] **`TEST_DATABASE_URL` setting**, optional so the app starts without it.
- [x] **`tests/conftest.py` engine fixture.** Safety guards refuse to run unless the target database name ends in `_test` and differs from the dev database. Creates the database if missing and rebuilds the tables once per run.
- [x] **`db_session` fixture.** Each test runs in a transaction that is rolled back afterward, so tests cannot affect each other.
- [x] **Isolation test** proving the rollback works.
- [x] **Postgres service in CI**, so database tests run on GitHub, not only locally.
- [x] **`client` test fixture.** Swaps the app's database dependency for the rolled-back test session, so API tests never touch dev data.
- [x] **Donor endpoints:** `POST /donors` (201), `GET /donors/{id}` (404 if missing), `GET /donors` with `limit`/`offset` paging, ordered by id so pages are stable.
- [x] **Recipient endpoints:** same three, including optional `capacity_lbs`.
- [x] **Donation endpoints:** create (404 if the donor does not exist), get one, list with a `?status=` filter and paging.
- [x] **Donation status rules** in `app/services/donation_status.py`: available -> matched or expired; matched -> picked_up or available; picked_up -> delivered; delivered and expired are final. Unit tested with no database.
- [x] **`PATCH /donations/{id}/status`** applies those rules and returns 409 Conflict for an invalid move.
- [x] **Bug found by a live check and fixed.** `DonationRead` inherited the input-only "pickup must end after it starts" rule, so one stored row that broke it made the whole list fail with a 500. The rule now lives only on `DonationCreate`, with a regression test; the seed script's bad data was fixed too.
- [x] **API tests:** success and failure cases for every endpoint (70 tests in total, all passing locally and in CI).
- [ ] **Driver endpoints** (create, get one, list). Not needed until routing, so deferred.

## Step 6: Food categories and matching (in progress)
- [x] **Food categories.** Fixed list (bread, produce, dairy, prepared, packaged). Each donation has one `food_category`; each recipient has a non-empty `accepted_categories` list. Both enforced by CHECK constraints.
- [x] **Second Alembic migration** (`e048b50cec78`) that backfills existing rows (donations become `packaged`, recipients accept everything). Hand-edited from the autogenerated draft, which would have failed on existing data and omitted the CHECK constraints. Tested on a scratch database.
- [x] **README rewrite** with real example output, endpoint table, tested setup steps, design decisions, roadmap, and known limitations.
- [x] **Haversine distance** (`app/services/geo.py`), miles. Expected values cross-checked with a different formula and with the SQL version in `scripts/queries.sql`.
- [x] **Eligibility filter** (`app/services/eligibility.py`): donation available, pickup window still open, category accepted, quantity fits remaining capacity. Pure functions on plain snapshot objects, `now` passed in, reports the first failing rule. Tests break-checked.
- [ ] **Scoring.** One number per eligible pair: weighted sum of normalized closeness and time slack, weights as named constants.
- [ ] **Greedy assignment**, processing the most urgent donations first.
- [ ] **Optimal assignment** (Hungarian algorithm, likely `scipy.optimize.linear_sum_assignment`), compared with greedy.
- [ ] **`matches` table** so a matched donation records its recipient, and remaining capacity can be computed.
- [ ] **Simulation script** that generates data, runs both matchers, and prints real numbers for the README.

## Later steps
- [ ] **Route grouping** for drivers, with capacity and time-window constraints.
- [ ] **Concurrency safety.** Two matchers must not claim the same donation (row locking), with a test.
- [ ] **Simulation script** producing real metrics for the README.
- [ ] **Map view** (optional) for a README screenshot.
- [ ] **CI step that runs `alembic upgrade head` on an empty database.** CI builds test tables from the models, so a broken migration would not currently be caught.
- [ ] **README screenshot** of the `/docs` page.
- [ ] **Known limits to address:** the status change is check-then-write, so two simultaneous requests could race (row locking will fix this); `matched` does not yet record which recipient; offset paging gets slow on very large tables.
- [ ] **Polish.** Pin all dependency versions, flesh out the README, add a short design doc.
- [ ] **Authentication and deployment** (optional; first things to cut if short on time).
