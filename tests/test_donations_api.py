from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import DonationStatus, FoodCategory
from app.models import Donation, Donor

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)


def add_donor(session: Session) -> Donor:
    donor = Donor(name="Sunrise Bakery", address="12 Main St", latitude=40.7, longitude=-74.0)
    session.add(donor)
    session.commit()
    return donor


def donation_body(donor_id: int, **overrides: object) -> dict[str, object]:
    return {
        "donor_id": donor_id,
        "description": "Day-old bread",
        "food_category": "bread",
        "quantity_lbs": 40,
        "pickup_start": NOW.isoformat(),
        "pickup_end": (NOW + 2 * HOUR).isoformat(),
        "expires_at": (NOW + 3 * HOUR).isoformat(),
    } | overrides


def add_donation(
    session: Session, donor: Donor, status: DonationStatus = DonationStatus.AVAILABLE
) -> Donation:
    donation = Donation(
        donor_id=donor.id,
        description="Day-old bread",
        food_category=FoodCategory.BREAD,
        quantity_lbs=40,
        pickup_start=NOW,
        pickup_end=NOW + 2 * HOUR,
        expires_at=NOW + 3 * HOUR,
        status=status,
    )
    session.add(donation)
    session.commit()
    return donation


def donation_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Donation)) or 0


# --- create ---


def test_create_donation_returns_201_defaults_to_available_and_saves_it(
    client: TestClient, db_session: Session
) -> None:
    donor = add_donor(db_session)

    response = client.post("/donations", json=donation_body(donor.id))

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "available"
    assert body["donor_id"] == donor.id
    saved = db_session.get(Donation, body["id"])
    assert saved is not None
    assert saved.status is DonationStatus.AVAILABLE


def test_create_donation_for_unknown_donor_returns_404_and_saves_nothing(
    client: TestClient, db_session: Session
) -> None:
    response = client.post("/donations", json=donation_body(999999))

    assert response.status_code == 404
    assert response.json() == {"detail": "Donor not found"}
    assert donation_count(db_session) == 0


def test_create_donation_ending_before_it_starts_returns_422(client: TestClient, db_session: Session) -> None:
    donor = add_donor(db_session)
    body = donation_body(donor.id, pickup_end=(NOW - HOUR).isoformat())

    assert client.post("/donations", json=body).status_code == 422


def test_create_donation_without_timezone_returns_422(client: TestClient, db_session: Session) -> None:
    donor = add_donor(db_session)
    body = donation_body(donor.id, pickup_start="2026-12-20T12:00:00")

    assert client.post("/donations", json=body).status_code == 422


def test_create_donation_with_zero_quantity_returns_422(client: TestClient, db_session: Session) -> None:
    donor = add_donor(db_session)

    assert client.post("/donations", json=donation_body(donor.id, quantity_lbs=0)).status_code == 422


# --- get one ---


def test_get_donation_returns_200(client: TestClient, db_session: Session) -> None:
    donation = add_donation(db_session, add_donor(db_session))

    response = client.get(f"/donations/{donation.id}")

    assert response.status_code == 200
    assert response.json()["id"] == donation.id


def test_get_donation_that_does_not_exist_returns_404(client: TestClient) -> None:
    response = client.get("/donations/999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Donation not found"}


# --- list ---


def test_list_donations_returns_empty_list_when_there_are_none(client: TestClient) -> None:
    response = client.get("/donations")

    assert response.status_code == 200
    assert response.json() == []


def test_list_donations_filters_by_status(client: TestClient, db_session: Session) -> None:
    donor = add_donor(db_session)
    available = add_donation(db_session, donor)
    add_donation(db_session, donor, DonationStatus.MATCHED)

    everything = client.get("/donations").json()
    only_available = client.get("/donations", params={"status": "available"}).json()

    assert len(everything) == 2
    assert [d["id"] for d in only_available] == [available.id]


def test_list_donations_rejects_unknown_status_filter(client: TestClient) -> None:
    assert client.get("/donations", params={"status": "bogus"}).status_code == 422


def test_list_donations_pages_through_results_in_id_order(client: TestClient, db_session: Session) -> None:
    donor = add_donor(db_session)
    donations = [add_donation(db_session, donor) for _ in range(3)]

    first_page = client.get("/donations", params={"limit": 2}).json()
    second_page = client.get("/donations", params={"limit": 2, "offset": 2}).json()

    assert [d["id"] for d in first_page] == [donations[0].id, donations[1].id]
    assert [d["id"] for d in second_page] == [donations[2].id]


# --- change status ---


def test_valid_status_change_returns_200_and_is_saved(client: TestClient, db_session: Session) -> None:
    donation = add_donation(db_session, add_donor(db_session))

    response = client.patch(f"/donations/{donation.id}/status", json={"status": "matched"})

    assert response.status_code == 200
    assert response.json()["status"] == "matched"
    assert db_session.get(Donation, donation.id).status is DonationStatus.MATCHED  # type: ignore[union-attr]


def test_invalid_status_change_returns_409_and_leaves_status_alone(
    client: TestClient, db_session: Session
) -> None:
    donation = add_donation(db_session, add_donor(db_session))

    response = client.patch(f"/donations/{donation.id}/status", json={"status": "delivered"})

    assert response.status_code == 409
    assert response.json() == {"detail": "Cannot change status from 'available' to 'delivered'"}
    assert db_session.get(Donation, donation.id).status is DonationStatus.AVAILABLE  # type: ignore[union-attr]


def test_final_status_cannot_change(client: TestClient, db_session: Session) -> None:
    donation = add_donation(db_session, add_donor(db_session), DonationStatus.DELIVERED)

    response = client.patch(f"/donations/{donation.id}/status", json={"status": "available"})

    assert response.status_code == 409


def test_status_change_on_missing_donation_returns_404(client: TestClient) -> None:
    assert client.patch("/donations/999999/status", json={"status": "matched"}).status_code == 404


def test_status_change_with_unknown_status_returns_422(client: TestClient, db_session: Session) -> None:
    donation = add_donation(db_session, add_donor(db_session))

    assert client.patch(f"/donations/{donation.id}/status", json={"status": "bogus"}).status_code == 422


# --- food category ---


def test_create_donation_stores_and_returns_food_category(client: TestClient, db_session: Session) -> None:
    donor = add_donor(db_session)

    response = client.post("/donations", json=donation_body(donor.id, food_category="dairy"))

    assert response.status_code == 201
    assert response.json()["food_category"] == "dairy"
    assert db_session.get(Donation, response.json()["id"]).food_category is FoodCategory.DAIRY  # type: ignore[union-attr]


def test_create_donation_with_unknown_category_returns_422(client: TestClient, db_session: Session) -> None:
    donor = add_donor(db_session)

    assert client.post("/donations", json=donation_body(donor.id, food_category="candy")).status_code == 422


def test_create_donation_without_category_returns_422(client: TestClient, db_session: Session) -> None:
    donor = add_donor(db_session)
    body = {k: v for k, v in donation_body(donor.id).items() if k != "food_category"}

    assert client.post("/donations", json=body).status_code == 422
