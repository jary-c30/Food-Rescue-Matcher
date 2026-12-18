from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Donor


def donor_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Donor)) or 0


# These two tests must run in this order: the first leaves data behind (if the
# rollback were broken) and the second checks that it is gone. Pytest runs tests
# in file order, so the second only proves something after the first has run.
def test_first_test_commits_a_donor(db_session: Session) -> None:
    db_session.add(Donor(name="Bakery", address="1 Main St", latitude=40.7, longitude=-74.0))
    db_session.commit()

    assert donor_count(db_session) == 1


def test_second_test_sees_no_leftover_data(db_session: Session) -> None:
    assert donor_count(db_session) == 0
