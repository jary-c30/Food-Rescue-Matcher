from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Donor

VALID_DONOR = {"name": "Sunrise Bakery", "address": "12 Main St", "latitude": 40.7128, "longitude": -74.006}


def donor_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Donor)) or 0


def test_create_donor_returns_201_and_saves_it(client: TestClient, db_session: Session) -> None:
    response = client.post("/donors", json=VALID_DONOR)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Sunrise Bakery"
    assert body["phone"] is None
    assert "created_at" in body
    saved = db_session.get(Donor, body["id"])
    assert saved is not None
    assert saved.address == "12 Main St"


def test_create_donor_with_bad_latitude_returns_422_and_saves_nothing(
    client: TestClient, db_session: Session
) -> None:
    response = client.post("/donors", json=VALID_DONOR | {"latitude": 500})

    assert response.status_code == 422
    assert donor_count(db_session) == 0


def test_create_donor_without_a_name_returns_422(client: TestClient) -> None:
    body = {k: v for k, v in VALID_DONOR.items() if k != "name"}

    assert client.post("/donors", json=body).status_code == 422


def test_get_donor_returns_200_and_the_donor(client: TestClient, db_session: Session) -> None:
    donor = Donor(**VALID_DONOR)
    db_session.add(donor)
    db_session.commit()

    response = client.get(f"/donors/{donor.id}")

    assert response.status_code == 200
    assert response.json()["id"] == donor.id
    assert response.json()["name"] == "Sunrise Bakery"


def test_get_donor_that_does_not_exist_returns_404(client: TestClient) -> None:
    response = client.get("/donors/999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Donor not found"}


def test_get_donor_with_non_numeric_id_returns_422(client: TestClient) -> None:
    assert client.get("/donors/abc").status_code == 422
