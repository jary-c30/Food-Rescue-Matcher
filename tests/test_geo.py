from math import pi

import pytest

from app.services.geo import EARTH_RADIUS_MILES, haversine_miles

NYC = (40.7128, -74.0060)
LA = (34.0522, -118.2437)
LONDON = (51.5074, -0.1278)
PARIS = (48.8566, 2.3522)


def test_same_point_is_zero_miles() -> None:
    assert haversine_miles(*NYC, *NYC) == 0


@pytest.mark.parametrize(
    "a, b, expected_miles",
    [
        (NYC, LA, 2445.6),
        (LONDON, PARIS, 213.5),
        ((0.0, 0.0), (1.0, 0.0), 69.09),  # one degree of latitude
    ],
)
def test_matches_known_distances(
    a: tuple[float, float], b: tuple[float, float], expected_miles: float
) -> None:
    # Expected values come from the spherical law of cosines, a different formula,
    # and agree with published figures. Tolerance covers Earth not being a perfect sphere.
    assert haversine_miles(*a, *b) == pytest.approx(expected_miles, rel=0.005)


def test_distance_is_the_same_in_both_directions() -> None:
    assert haversine_miles(*NYC, *LA) == pytest.approx(haversine_miles(*LA, *NYC))


def test_longitude_degrees_shrink_toward_the_poles() -> None:
    at_equator = haversine_miles(0, 0, 0, 1)
    at_60_north = haversine_miles(60, 0, 60, 1)

    assert at_60_north == pytest.approx(at_equator / 2, rel=0.01)  # cos(60 degrees) = 0.5


def test_crossing_the_date_line_takes_the_short_way() -> None:
    # 179 degrees east to 179 degrees west is 2 degrees apart, not 358.
    assert haversine_miles(0, 179, 0, -179) == pytest.approx(haversine_miles(0, 0, 0, 2))


def test_opposite_points_are_half_the_circumference() -> None:
    assert haversine_miles(0, 0, 0, 180) == pytest.approx(pi * EARTH_RADIUS_MILES)
    assert haversine_miles(90, 0, -90, 0) == pytest.approx(pi * EARTH_RADIUS_MILES)
