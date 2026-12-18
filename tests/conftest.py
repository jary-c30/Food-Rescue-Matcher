from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Engine for the test database, with a fresh schema built once per test run.

    What it does: checks the target is a test database, creates it if missing,
    rebuilds all tables, and closes the connections after the last test.
    scope="session" means this runs once for the whole run, not once per test.

    Example:
        TEST_DATABASE_URL ending in /food_rescue_test  -> runs
        TEST_DATABASE_URL ending in /food_rescue       -> stops the run

    Analogy: setting up a practice lab in the morning. First make sure you are
    not in the real lab, then lay out fresh equipment for the day.
    """
    # Imported here so tests that don't need a database run without any settings.
    import app.models  # noqa: F401  registers models on Base.metadata
    from app.core.config import settings
    from app.core.database import Base

    test_url = settings.TEST_DATABASE_URL
    if test_url is None:
        pytest.exit("TEST_DATABASE_URL is not set; refusing to run database tests.", returncode=2)
    url = make_url(test_url)
    # Safety guard: these tests drop every table, so never let them near the dev database.
    if test_url == settings.DATABASE_URL or not (url.database or "").endswith("_test"):
        pytest.exit(f"Refusing to run: '{url.database}' does not look like a test database.", returncode=2)

    _create_database_if_missing(url.database or "", url.set(database="postgres"))

    engine = create_engine(test_url, pool_pre_ping=True)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    """A session whose changes are all undone after the test.

    What it does: starts a transaction, hands the test a session, and rolls
    everything back when the test finishes.

    Example:
        def test_add_donor(db_session):
            db_session.add(Donor(name="Bakery", address="1 Main St",
                                 latitude=40.7, longitude=-74.0))
            db_session.commit()
        # The next test sees no "Bakery" row.

    Analogy: drawing on tracing paper laid over a clean page. Scribble freely,
    then lift the paper off and the page is untouched.
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        # create_savepoint: a commit() inside the test only releases a savepoint,
        # so the rollback below still undoes it.
        with Session(
            bind=connection,
            autoflush=False,  # same session options as the app's SessionLocal
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """A test client whose requests use the rolled-back test session, not the dev database."""
    from app.core.database import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _create_database_if_missing(name: str, admin_url: object) -> None:
    """Create the database called `name` unless it already exists.

    What it does: connects to Postgres's built-in "postgres" database (you
    cannot connect to one that does not exist yet), looks `name` up in the
    list of databases, and creates it only if it is not there.
    The leading underscore means it is a private helper, not a fixture.

    Example:
        first run:  food_rescue_test is missing -> it gets created
        later runs: food_rescue_test exists     -> nothing happens

    Analogy: checking for a folder in a filing cabinet before an assignment.
    If it is there, use it; if not, make one.
    """
    # CREATE DATABASE cannot run inside a transaction, hence AUTOCOMMIT.
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")  # type: ignore[arg-type]
    with admin.connect() as conn:
        exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name}).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
