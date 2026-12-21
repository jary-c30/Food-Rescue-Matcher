import enum
from dataclasses import dataclass
from datetime import datetime

from app.core.enums import DonationStatus, FoodCategory


@dataclass(frozen=True)
class DonationSnapshot:
    """The facts about a donation that matching needs, with the donor's location."""

    id: int
    status: DonationStatus
    food_category: FoodCategory
    quantity_lbs: float
    pickup_end: datetime
    expires_at: datetime
    latitude: float
    longitude: float


@dataclass(frozen=True)
class RecipientSnapshot:
    """The facts about a recipient that matching needs."""

    id: int
    accepted_categories: frozenset[FoodCategory]
    # Room left after what is already matched to them; None means no stated limit.
    remaining_capacity_lbs: float | None
    latitude: float
    longitude: float


class Ineligible(enum.Enum):
    NOT_AVAILABLE = "donation is not available"
    PICKUP_CLOSED = "pickup window has closed or the food has expired"
    CATEGORY_NOT_ACCEPTED = "recipient does not accept this food category"
    OVER_CAPACITY = "donation does not fit in the recipient's remaining capacity"


def ineligibility_reason(
    donation: DonationSnapshot, recipient: RecipientSnapshot, now: datetime
) -> Ineligible | None:
    """Why this donation cannot go to this recipient, or None if it can.

    `now` is passed in rather than read from the clock so results are repeatable.
    The first failing rule is reported.
    """
    if donation.status is not DonationStatus.AVAILABLE:
        return Ineligible.NOT_AVAILABLE
    if now >= min(donation.pickup_end, donation.expires_at):
        return Ineligible.PICKUP_CLOSED
    if donation.food_category not in recipient.accepted_categories:
        return Ineligible.CATEGORY_NOT_ACCEPTED
    if recipient.remaining_capacity_lbs is not None and donation.quantity_lbs > recipient.remaining_capacity_lbs:
        return Ineligible.OVER_CAPACITY
    return None


def is_eligible(donation: DonationSnapshot, recipient: RecipientSnapshot, now: datetime) -> bool:
    return ineligibility_reason(donation, recipient, now) is None


def eligible_pairs(
    donations: list[DonationSnapshot], recipients: list[RecipientSnapshot], now: datetime
) -> list[tuple[DonationSnapshot, RecipientSnapshot]]:
    """Every allowed (donation, recipient) pairing, in the order the inputs were given."""
    return [(d, r) for d in donations for r in recipients if is_eligible(d, r, now)]
