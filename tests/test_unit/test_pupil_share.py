"""The share of a hexapolar pupil that gets through, with the bounds its rings allow."""

import numpy as np
import pytest

from evaluation_tools.from_zemax.pupil_share import cell_area_by_ring, pupil_share, ring_count


def hexapolar(rings: int) -> tuple[np.ndarray, np.ndarray]:
    """Zemax's pupil grid: a centre ray and 6 k rays on ring k, the rim ray at radius 1."""
    x, y = [0.0], [0.0]
    for ring in range(1, rings + 1):
        angles = 2 * np.pi * np.arange(6 * ring) / (6 * ring)
        x += list(ring / rings * np.cos(angles))
        y += list(ring / rings * np.sin(angles))
    return np.array(x), np.array(y)


def test_the_areas_the_rays_stand_for_add_up_to_the_pupil():
    for rings in (3, 10, 12):
        counts = np.array([1] + [6 * ring for ring in range(1, rings + 1)])
        assert (cell_area_by_ring(rings) * counts).sum() == pytest.approx(1.0)


def test_the_rings_are_found_from_the_number_of_rays():
    assert ring_count(*hexapolar(10)) == 10
    assert ring_count(*hexapolar(100)) == 100
    with pytest.raises(ValueError):
        ring_count(np.zeros(100), np.zeros(100))


def test_a_pupil_that_nothing_cuts_has_no_range():
    x, y = hexapolar(10)
    share = pupil_share(x, y, np.ones(x.size, dtype=bool))
    assert (share.low, share.estimate, share.high) == pytest.approx((1.0, 1.0, 1.0))


def test_a_round_cut_is_placed_between_the_last_ring_through_and_the_first_stopped():
    # evaluation #59, cut_cone_object_point: 169 of Zemax's 331 rays (rings 0 to 7 of 10) get
    # through, so the edge is between radius 0.7 and 0.8: a share of 49 % to 64 %.
    x, y = hexapolar(10)
    share = pupil_share(x, y, np.hypot(x, y) < 0.75)
    assert share.estimate == pytest.approx(0.5625)
    assert share.low == pytest.approx(0.49, abs=0.005)
    assert share.high == pytest.approx(0.64, abs=0.005)


def test_many_rings_narrow_the_range():
    x, y = hexapolar(100)  # clipped_negative_lens: through to 0.54 of the pupil's radius
    share = pupil_share(x, y, np.hypot(x, y) <= 0.545)
    assert share.low < 0.545**2 < share.high
    assert share.high - share.low < 0.012


def test_the_order_of_the_rays_does_not_matter():
    x, y = hexapolar(10)
    through = np.hypot(x, y) < 0.75
    order = np.random.default_rng(0).permutation(x.size)
    shuffled, ordered = pupil_share(x[order], y[order], through[order]), pupil_share(x, y, through)
    assert (shuffled.low, shuffled.estimate, shuffled.high) == pytest.approx(
        (ordered.low, ordered.estimate, ordered.high)
    )


def test_the_gap_is_how_far_a_share_lies_outside_the_range():
    x, y = hexapolar(10)
    share = pupil_share(x, y, np.hypot(x, y) < 0.75)
    assert share.gap_to(0.6) == 0.0
    assert share.gap_to(0.80) == pytest.approx(0.80 - share.high)
    assert share.gap_to(0.30) == pytest.approx(share.low - 0.30)
