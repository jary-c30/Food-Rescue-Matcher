# Food Rescue Matcher

[![CI](https://github.com/jary-c30/Food-Rescue-Matcher/actions/workflows/ci.yml/badge.svg)](https://github.com/jary-c30/Food-Rescue-Matcher/actions/workflows/ci.yml)

Every day, restaurants and grocers throw away edible food while shelters and food banks nearby go short. Closing that gap is hard because pickups are time-sensitive, donations are irregular, and volunteer drivers have limited time. Food Rescue Matcher matches surplus food from donors to the recipients that need it, then groups pickups into efficient routes for volunteer drivers.

> **Status: work in progress.** The API, data model, and test infrastructure are built. The matching and routing logic, which is the core of the project, is **not built yet**. See [Roadmap](#roadmap).

## What works today

- REST API (FastAPI) for **donors**, **recipients**, and **donations**: create, fetch one, and list with paging
- Donations carry a **food category**, and recipients list the categories they accept, so matching can filter on what a recipient can actually take
- A **donation status workflow** with enforced transitions: `available → matched → picked_up → delivered`, plus `expired`. An invalid move returns `409 Conflict`
- Input validation at the API boundary (coordinate ranges, positive quantities, timezone-aware pickup windows) with database CHECK constraints as a second line of defence
- PostgreSQL schema managed with Alembic migrations
- 85 automated tests against a real PostgreSQL database, run in CI on every push

## Example

Create a donation (the donor must exist, otherwise the API returns `404`):

```bash
curl -X POST localhost:8000/donations -H 'Content-Type: application/json' -d '{
  "donor_id": 2,
  "description": "Day-old sourdough loaves",
  "food_category": "bread",
  "quantity_lbs": 40,
  "pickup_start": "2026-12-20T16:00:00Z",
  "pickup_end": "2026-12-20T18:00:00Z",
  "expires_at": "2026-12-21T09:00:00Z"
}'
```

```json
{
  "donor_id": 2,
  "description": "Day-old sourdough loaves",
  "food_category": "bread",
  "quantity_lbs": 40.0,
  "pickup_start": "2026-12-20T16:00:00Z",
  "pickup_end": "2026-12-20T18:00:00Z",
  "expires_at": "2026-12-21T09:00:00Z",
  "id": 7,
  "status": "available",
  "created_at": "2026-12-20T02:52:22.820511Z"
}
```

Status changes follow the workflow. Moving a `matched` donation straight to `delivered` is rejected:

```
PATCH /donations/7/status  {"status": "delivered"}
409  {"detail": "Cannot change status from 'matched' to 'delivered'"}
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| POST | `/donors` | Create a donor |
| GET | `/donors`, `/donors/{id}` | List (with `limit`, `offset`) or fetch one |
| POST | `/recipients` | Create a recipient, including `capacity_lbs` and `accepted_categories` |
| GET | `/recipients`, `/recipients/{id}` | List or fetch one |
| POST | `/donations` | Create a donation (`404` if the donor does not exist) |
| GET | `/donations`, `/donations/{id}` | List (with `status`, `limit`, `offset`) or fetch one |
| PATCH | `/donations/{id}/status` | Change status (`409` if the transition is not allowed) |

Interactive documentation is generated at `http://localhost:8000/docs` when the app is running.

## Tech stack

- **Backend:** Python 3.14, FastAPI, Pydantic v2
- **Database:** PostgreSQL 17, SQLAlchemy 2, Alembic
- **Testing and linting:** pytest, httpx, ruff
- **Infrastructure:** Docker Compose (local database), GitHub Actions (CI with a Postgres service)

## How to run locally

Requires Python, Docker, and git.

```bash
git clone https://github.com/jary-c30/Food-Rescue-Matcher.git
cd Food-Rescue-Matcher

python3 -m venv venv
source venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env          # values already match docker-compose.yml

docker compose up -d          # start PostgreSQL
alembic upgrade head          # create the tables
python -m scripts.seed        # optional: load sample data

uvicorn app.main:app --reload
```

Then open <http://localhost:8000/docs>.

Run the tests (the test database is created automatically):

```bash
pytest
```

## Project structure

```
app/
  api/        HTTP routes only, no business rules
  services/   business logic (donation status rules; matching and routing will live here)
  models/     SQLAlchemy models, one per table
  schemas/    Pydantic models for what the API accepts and returns
  core/       settings, database session, shared enums
migrations/   Alembic migration history
scripts/      sample data loader and practice SQL queries
tests/        unit, API, and database tests
```

A request flows `api` → `schemas` (validation) → `services` (rules) → `models` (storage).

## Design decisions

- **Rules live in `services/`, not in routes.** The status transition table is a plain function with no web or database code, so it is unit tested without either.
- **Input rules stay off output schemas.** A stored row must always be returnable, so rules like "pickup must end after it starts" apply only when creating.
- **Status and category are stored as text with CHECK constraints**, not native Postgres enums, so adding a value later is a simple change.
- **Plain latitude/longitude columns, not PostGIS**, so distance calculations stay in testable Python.
- **Tests are isolated by rollback.** Each test runs in a transaction that is undone afterward, and a guard refuses to run unless the target database name ends in `_test`, so tests can never touch development data.
- **Migrations backfill existing rows**, so they work on databases that already hold data. This is tested on a scratch database, not just an empty one.

## Roadmap

- [ ] **Matching service:** filter eligible pairs (accepted category, capacity, not expired), score by distance and time to expiry, then assign. Compare a greedy matcher against an optimal assignment on simulated data.
- [ ] **Match records**, so a matched donation points at its recipient
- [ ] **Route grouping** for volunteer drivers, with capacity and time-window constraints
- [ ] **Simulation script** that reports measured results (food matched, distance driven, donations expired)
- [ ] Driver endpoints
- [ ] Concurrency safety (row locking) so two matchers cannot claim the same donation
- [ ] Optional: authentication, map view, deployment

## Known limitations

- Matching and routing are not implemented yet.
- Locations are plain coordinates supplied by the client; there is no geocoding of street addresses.
- Status changes read and then write, so two simultaneous requests could race. Row locking is planned.
- There is no authentication, so the API is for local use only.
