from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.core.enums import DonationStatus, FoodCategory
from app.services.eligibility import (
    DonationSnapshot,
    Ineligible,
    RecipientSnapshot,
    eligible_pairs,
    ineligibility_reason,
    is_eligible,
)

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)

DONATION = DonationSnapshot(
    id=1,
    status=DonationStatus.AVAILABLE,
    food_category=FoodCategory.BREAD,
    quantity_lbs=40,
    pickup_end=NOW + 2 * HOUR,
    expires_at=NOW + 5 * HOUR,
    latitude=40.7,
    longitude=-74.0,
)
RECIPIENT = RecipientSnapshot(
    id=10,
    accepted_categories=frozenset({FoodCategory.BREAD, FoodCategory.PRODUCE}),
    remaining_capacity_lbs=100,
    latitude=40.8,
    longitude=-74.1,
)


def test_a_normal_pair_is_eligible() -> None:
    assert ineligibility_reason(DONATION, RECIPIENT, NOW) is None
    assert is_eligible(DONATION, RECIPIENT, NOW)


@pytest.mark.parametrize(
    "status",
    [DonationStatus.MATCHED, DonationStatus.PICKED_UP, DonationStatus.DELIVERED, DonationStatus.EXPIRED],
)
def test_only_available_donations_are_eligible(status: DonationStatus) -> None:
    donation = replace(DONATION, status=status)

    assert ineligibility_reason(donation, RECIPIENT, NOW) is Ineligible.NOT_AVAILABLE


def test_closed_pickup_window_is_ineligible() -> None:
    donation = replace(DONATION, pickup_end=NOW - HOUR)

    assert ineligibility_reason(donation, RECIPIENT, NOW) is Ineligible.PICKUP_CLOSED


def test_expired_food_is_ineligible_even_if_the_window_looks_open() -> None:
    # Bad stored data (expiry before the window ends) must not slip through.
    donation = replace(DONATION, expires_at=NOW - HOUR)

    assert ineligibility_reason(donation, RECIPIENT, NOW) is Ineligible.PICKUP_CLOSED


def test_the_deadline_itself_is_too_late() -> None:
    donation = replace(DONATION, pickup_end=NOW)

    assert ineligibility_reason(donation, RECIPIENT, NOW) is Ineligible.PICKUP_CLOSED
    assert ineligibility_reason(donation, RECIPIENT, NOW - timedelta(seconds=1)) is None


def test_category_the_recipient_does_not_accept_is_ineligible() -> None:
    donation = replace(DONATION, food_category=FoodCategory.DAIRY)

    assert ineligibility_reason(donation, RECIPIENT, NOW) is Ineligible.CATEGORY_NOT_ACCEPTED


def test_donation_larger_than_remaining_capacity_is_ineligible() -> None:
    recipient = replace(RECIPIENT, remaining_capacity_lbs=39.9)

    assert ineligibility_reason(DONATION, recipient, NOW) is Ineligible.OVER_CAPACITY


def test_donation_exactly_filling_the_capacity_is_eligible() -> None:
    recipient = replace(RECIPIENT, remaining_capacity_lbs=40)

    assert ineligibility_reason(DONATION, recipient, NOW) is None


def test_recipient_with_no_stated_capacity_has_no_limit() -> None:
    recipient = replace(RECIPIENT, remaining_capacity_lbs=None)
    donation = replace(DONATION, quantity_lbs=1_000_000)

    assert ineligibility_reason(donation, recipient, NOW) is None


def test_recipient_with_no_room_left_is_ineligible() -> None:
    recipient = replace(RECIPIENT, remaining_capacity_lbs=0)

    assert ineligibility_reason(DONATION, recipient, NOW) is Ineligible.OVER_CAPACITY


def test_first_failing_rule_is_the_one_reported() -> None:
    donation = replace(DONATION, status=DonationStatus.EXPIRED, food_category=FoodCategory.DAIRY)

    assert ineligibility_reason(donation, RECIPIENT, NOW) is Ineligible.NOT_AVAILABLE


def test_eligible_pairs_keeps_only_allowed_pairings_in_input_order() -> None:
    bread = DONATION
    dairy = replace(DONATION, id=2, food_category=FoodCategory.DAIRY)
    takes_bread = RECIPIENT
    takes_dairy = replace(RECIPIENT, id=11, accepted_categories=frozenset({FoodCategory.DAIRY}))
    takes_both = replace(RECIPIENT, id=12, accepted_categories=frozenset({FoodCategory.BREAD, FoodCategory.DAIRY}))

    pairs = eligible_pairs([bread, dairy], [takes_bread, takes_dairy, takes_both], NOW)

    assert [(d.id, r.id) for d, r in pairs] == [(1, 10), (1, 12), (2, 11), (2, 12)]


def test_eligible_pairs_with_nothing_to_match_is_empty() -> None:
    assert eligible_pairs([], [RECIPIENT], NOW) == []
    assert eligible_pairs([DONATION], [], NOW) == []
