"""Tests for leaving out the points that graze a rim (evaluation #271).

Rob's decision (2026-12-24): a pupil point that one program stops and the other passes is left out
of the count only if, in both programs, its ray is within the stop-fill inset (1e-7 of the stop's
radius) of the same rim. Any larger miss, or a different rim, still counts.
"""

import numpy as np
import pytest
from optiland.physical_apertures import RadialAperture, RectangularAperture

from evaluation_tools.from_raycrafter.grazing_rays import (
    INSET_FRACTION,
    SurfaceRays,
    distance_to_rim,
    first_stop,
    grazing_points,
)
from evaluation_tools.pages.raycrafter_rows import stopped_rows

STOP_MM = 101.6
RIM_MM = 101.6
INSET_MM = INSET_FRACTION * STOP_MM  # 1.016e-5, as at the corrector of the SCT


def test_the_inset_is_a_ten_millionth_of_the_stop():
    assert INSET_FRACTION == pytest.approx(1e-7, rel=1e-6)
    assert INSET_MM == pytest.approx(1.016e-5, rel=1e-6)


def test_distance_to_a_round_rim_from_inside_and_outside():
    rim = RadialAperture(r_max=10.0)
    heights = np.array([10.0 - 9.5e-6, 10.0 + 6.7e-7, 10.0 - 1e-3, 3.0])
    distance = distance_to_rim(rim, heights, np.zeros(4), 2e-5)
    assert distance[0] == pytest.approx(9.5e-6, rel=2e-3)
    assert distance[1] == pytest.approx(6.7e-7, rel=2e-3)
    assert np.isinf(distance[2:]).all()  # no rim within the limit


def test_distance_to_a_rectangle_edge_and_to_no_aperture():
    rim = RectangularAperture(-5.0, 5.0, -2.0, 2.0)
    distance = distance_to_rim(rim, [1.0, 5.0 - 3e-6], [2.0 + 4e-6, 0.0], 2e-5)
    assert distance == pytest.approx([4e-6, 3e-6], rel=2e-3)
    assert np.isinf(distance_to_rim(None, [1.0], [1.0], 2e-5)).all()


def surface(aperture, radii: list[float], alive: list[bool]) -> SurfaceRays:
    """Rays at a surface, on the x axis at these distances from the axis."""
    return SurfaceRays(aperture, np.array(radii), np.zeros(len(radii)), np.array(alive))


def two_rim_traces(zemax_mm: list[float], raycrafter_mm: list[float], through: list[bool]):
    """Both programs' rays at an object, a first rim of 101.6 mm and a second of 50 mm, the rays
    at the first rim at these heights; the second rim is met at the same height, scaled to it
    (a ray that passes the first rim is at 1 mm from the axis of the second)."""
    first, second = RadialAperture(r_max=RIM_MM), RadialAperture(r_max=50.0)

    def trace(radii: list[float], stopped_by_first: list[bool]) -> list[SurfaceRays]:
        count = len(radii)
        alive = [not stop for stop in stopped_by_first]
        return [
            surface(None, [0.0] * count, [True] * count),
            surface(first, radii, alive),
            surface(second, [1.0] * count, alive),
        ]

    zemax_like = trace(zemax_mm, [radius > RIM_MM for radius in zemax_mm])
    raycrafter = trace(raycrafter_mm, [radius > RIM_MM for radius in raycrafter_mm])
    return np.array(through), raycrafter, zemax_like


def test_a_point_within_the_inset_of_the_same_rim_in_both_programs_is_left_out():
    # Zemax's ray is 6.7e-7 mm outside the rim and stopped; RayCrafter's is 9.5e-6 mm inside (the
    # corrector of sct_8in_f10_flat_corrector).
    through, ours, theirs = two_rim_traces([RIM_MM + 6.7e-7], [RIM_MM - 9.5e-6], [False])
    assert grazing_points(through, ours, theirs, INSET_MM).tolist() == [True]


def test_the_other_way_round_is_left_out_too():
    # RayCrafter stops it (just outside), Zemax passes it (just inside).
    through, ours, theirs = two_rim_traces([RIM_MM - 5e-6], [RIM_MM + 5e-6], [True])
    assert grazing_points(through, ours, theirs, INSET_MM).tolist() == [True]


def test_a_larger_miss_in_either_program_still_counts():
    # 2 x the inset in RayCrafter, or in Zemax, and the same point is a real difference.
    through, ours, theirs = two_rim_traces(
        [RIM_MM + 6.7e-7, RIM_MM + 2 * INSET_MM, RIM_MM + 6.7e-7, RIM_MM + 6.7e-7],
        [RIM_MM - 9.5e-6, RIM_MM - 9.5e-6, RIM_MM - 2 * INSET_MM, RIM_MM - INSET_MM * 0.99],
        [False] * 4,
    )
    assert grazing_points(through, ours, theirs, INSET_MM).tolist() == [True, False, False, True]


def test_a_point_whose_modelled_zemax_ray_does_not_give_zemaxs_verdict_still_counts():
    # RayCrafter stops it 5e-6 mm outside the rim, and the inset undone puts Zemax's ray 3e-6 mm
    # outside as well: the model says Zemax stops it too, but Zemax passes it. Undoing the inset
    # does not explain the difference, so it counts.
    through, ours, theirs = two_rim_traces([RIM_MM + 3e-6], [RIM_MM + 5e-6], [True])
    assert grazing_points(through, ours, theirs, INSET_MM).tolist() == [False]


def test_a_ray_near_a_different_rim_still_counts():
    # Zemax's ray is 6.7e-7 mm outside the first rim and stopped there; RayCrafter's ray is 1 mm
    # inside it. It is also, in the second surface's axes, 1e-6 mm from the second rim, but that
    # is not the rim that stops it.
    through, ours, theirs = two_rim_traces([RIM_MM + 6.7e-7], [RIM_MM - 1.0], [False])
    ours[2].x = np.array([50.0 - 1e-6])
    assert grazing_points(through, ours, theirs, INSET_MM).tolist() == [False]


def test_points_both_programs_decide_alike_are_not_grazing():
    through, ours, theirs = two_rim_traces(
        [RIM_MM + 6.7e-7, RIM_MM - 6.7e-7], [RIM_MM + 5e-6, RIM_MM - 5e-6], [False, True]
    )
    assert grazing_points(through, ours, theirs, INSET_MM).tolist() == [False, False]
    assert first_stop(ours).tolist() == [1, -1]


def test_without_an_inset_nothing_is_left_out():
    through, ours, theirs = two_rim_traces([RIM_MM + 6.7e-7], [RIM_MM - 9.5e-6], [False])
    assert grazing_points(through, ours, theirs, 0.0).tolist() == [False]


def test_the_row_leaves_grazing_points_out_and_says_how_many():
    def field(left_out: int) -> dict:
        stopped = {"points": 469, "zemax": 60, "raycrafter": 58, "differ": 2}
        if left_out:
            stopped |= {"grazing_left_out": left_out, "grazing_inset_mm": INSET_MM}
        return {"rays_stopped": stopped | {"zemax_all_traced": 60}, "rays_paired": True}

    (counted,) = stopped_rows([field(0)])
    assert counted["result"] == "partial"  # 2 of 469: 0.43 %
    assert "grazing" not in counted["note"]
    (left_out,) = stopped_rows([field(2)])
    assert left_out["result"] == "match"
    assert "2 grazing points left out" in left_out["note"]
    assert "1e-7 of the stop radius" in left_out["note"] and "1.02e-05 mm" in left_out["note"]
    (one_left,) = stopped_rows([field(1)])  # the other point is a real difference
    assert one_left["result"] == "partial" and "1 grazing point left out" in one_left["note"]
