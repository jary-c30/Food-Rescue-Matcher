from app.core.enums import DonationStatus

# Which statuses a donation may move to from each status. Final states map to nothing.
ALLOWED_TRANSITIONS: dict[DonationStatus, frozenset[DonationStatus]] = {
    DonationStatus.AVAILABLE: frozenset({DonationStatus.MATCHED, DonationStatus.EXPIRED}),
    # A cancelled match returns the donation to the pool.
    DonationStatus.MATCHED: frozenset({DonationStatus.PICKED_UP, DonationStatus.AVAILABLE}),
    DonationStatus.PICKED_UP: frozenset({DonationStatus.DELIVERED}),
    DonationStatus.DELIVERED: frozenset(),
    DonationStatus.EXPIRED: frozenset(),
}


def can_transition(current: DonationStatus, new: DonationStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]
