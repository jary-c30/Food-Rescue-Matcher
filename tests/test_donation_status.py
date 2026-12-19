import pytest

from app.core.enums import DonationStatus
from app.services.donation_status import ALLOWED_TRANSITIONS, can_transition

A, M, P, D, E = (
    DonationStatus.AVAILABLE,
    DonationStatus.MATCHED,
    DonationStatus.PICKED_UP,
    DonationStatus.DELIVERED,
    DonationStatus.EXPIRED,
)


@pytest.mark.parametrize("current, new", [(A, M), (A, E), (M, P), (M, A), (P, D)])
def test_allowed_transitions(current: DonationStatus, new: DonationStatus) -> None:
    assert can_transition(current, new)


@pytest.mark.parametrize(
    "current, new",
    [
        (A, P),  # cannot skip matching
        (A, D),
        (A, A),  # staying put is not a transition
        (M, E),
        (P, A),  # cannot go backwards once collected
        (P, M),
        (D, A),  # final states stay final
        (D, P),
        (E, A),
        (E, M),
    ],
)
def test_forbidden_transitions(current: DonationStatus, new: DonationStatus) -> None:
    assert not can_transition(current, new)


def test_every_status_has_a_rule_entry() -> None:
    # Guards against adding a new status and forgetting to say where it can go.
    assert set(ALLOWED_TRANSITIONS) == set(DonationStatus)
