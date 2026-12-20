import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Recipient

VALID_RECIPIENT = {
    "name": "Hope Shelter",
    "address": "200 Elm St",
    "latitude": 40.7,
    "longitude": -74.01,
    "capacity_lbs": 300,
    "accepted_categories": ["bread", "produce"],
}


def recipient_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Recipient)) or 0


def add_recipients(session: Session, count: int) -> list[Recipient]:
    recipients = [Recipient(**VALID_RECIPIENT | {"name": f"Recipient {i}"}) for i in range(1, count + 1)]
    session.add_all(recipients)
    session.commit()
    return recipients


def test_create_recipient_returns_201_and_saves_it(client: TestClient, db_session: Session) -> None:
    response = client.post("/recipients", json=VALID_RECIPIENT)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Hope Shelter"
    assert body["capacity_lbs"] == 300
    saved = db_session.get(Recipient, body["id"])
    assert saved is not None
    assert saved.capacity_lbs == 300


def test_create_recipient_without_capacity_stores_none(client: TestClient) -> None:
    body = {k: v for k, v in VALID_RECIPIENT.items() if k != "capacity_lbs"}

    response = client.post("/recipients", json=body)

    assert response.status_code == 201
    assert response.json()["capacity_lbs"] is None


def test_create_recipient_with_zero_capacity_returns_422_and_saves_nothing(
    client: TestClient, db_session: Session
) -> None:
    response = client.post("/recipients", json=VALID_RECIPIENT | {"capacity_lbs": 0})

    assert response.status_code == 422
    assert recipient_count(db_session) == 0


def test_create_recipient_with_bad_longitude_returns_422(client: TestClient) -> None:
    assert client.post("/recipients", json=VALID_RECIPIENT | {"longitude": 181}).status_code == 422


def test_get_recipient_returns_200_and_the_recipient(client: TestClient, db_session: Session) -> None:
    recipient = add_recipients(db_session, 1)[0]

    response = client.get(f"/recipients/{recipient.id}")

    assert response.status_code == 200
    assert response.json()["id"] == recipient.id
    assert response.json()["capacity_lbs"] == 300


def test_get_recipient_that_does_not_exist_returns_404(client: TestClient) -> None:
    response = client.get("/recipients/999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Recipient not found"}


def test_list_recipients_returns_empty_list_when_there_are_none(client: TestClient) -> None:
    response = client.get("/recipients")

    assert response.status_code == 200
    assert response.json() == []


def test_list_recipients_pages_through_results_in_id_order(client: TestClient, db_session: Session) -> None:
    recipients = add_recipients(db_session, 3)

    everything = client.get("/recipients").json()
    second_page = client.get("/recipients", params={"limit": 2, "offset": 2}).json()

    assert [r["id"] for r in everything] == [r.id for r in recipients]
    assert [r["id"] for r in second_page] == [recipients[2].id]


def test_list_recipients_rejects_invalid_paging_values(client: TestClient) -> None:
    assert client.get("/recipients", params={"limit": 0}).status_code == 422
    assert client.get("/recipients", params={"offset": -1}).status_code == 422


def test_create_recipient_stores_and_returns_accepted_categories(
    client: TestClient, db_session: Session
) -> None:
    response = client.post("/recipients", json=VALID_RECIPIENT)

    assert response.status_code == 201
    assert response.json()["accepted_categories"] == ["bread", "produce"]
    assert db_session.get(Recipient, response.json()["id"]).accepted_categories == ["bread", "produce"]  # type: ignore[union-attr]


def test_create_recipient_drops_duplicate_categories(client: TestClient) -> None:
    response = client.post("/recipients", json=VALID_RECIPIENT | {"accepted_categories": ["dairy", "dairy", "bread"]})

    assert response.status_code == 201
    assert response.json()["accepted_categories"] == ["dairy", "bread"]


@pytest.mark.parametrize("categories", [[], ["candy"], "bread"])
def test_create_recipient_with_bad_categories_returns_422(
    client: TestClient, db_session: Session, categories: object
) -> None:
    response = client.post("/recipients", json=VALID_RECIPIENT | {"accepted_categories": categories})

    assert response.status_code == 422
    assert recipient_count(db_session) == 0


def test_create_recipient_without_categories_returns_422(client: TestClient) -> None:
    body = {k: v for k, v in VALID_RECIPIENT.items() if k != "accepted_categories"}

    assert client.post("/recipients", json=body).status_code == 422


@pytest.mark.parametrize("categories", [[], ["candy"]])
def test_database_itself_rejects_bad_categories(db_session: Session, categories: list[str]) -> None:
    # The API blocks these first; this proves the CHECK constraints are the backstop.
    db_session.add(Recipient(**VALID_RECIPIENT | {"accepted_categories": categories}))

    with pytest.raises(IntegrityError):
        db_session.flush()
