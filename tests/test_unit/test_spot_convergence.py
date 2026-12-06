"""The fine pupil quadrature."""

import numpy as np

from evaluation_tools.from_raycrafter.spot_convergence import (
    fine_rms_spot,
    pupil_grid,
    pupil_quadrature,
)


def test_quadrature_gives_the_moments_of_a_uniform_disc() -> None:
    x, y, weight = pupil_quadrature()
    radius_squared = x**2 + y**2

    assert np.isclose(weight.sum(), 1.0)
    assert np.isclose(weight @ radius_squared, 1 / 2)
    assert np.isclose(weight @ radius_squared**5, 1 / 6)
    assert np.isclose(weight @ x, 0.0)


def test_the_even_grid_covers_the_disc_evenly() -> None:
    x, y, weight = pupil_grid()

    assert np.isclose(weight.sum(), 1.0)
    assert np.isclose(weight @ (x**2 + y**2), 1 / 2, rtol=1e-3)


def test_the_fine_spot_says_which_pupil_pattern_it_used():
    from raycrafter import Bench

    from evaluation_tools.designs import DESIGNS_FOLDER, FROM_RAYCRAFTER, REPO_ROOT

    def pattern_of(design: str) -> str:
        bench = Bench(empty=True)
        bench.load_project(
            next((REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / design).glob("*.raycrafter"))
        )
        return fine_rms_spot(bench, 0)[1]

    assert pattern_of("250mm_TL_achro_obj_at_infinity") == "quadrature"
    assert pattern_of("cut_cone_object_point") == "grid"


def test_the_spot_against_focus_is_evaluated_at_the_offsets_asked_not_interpolated():
    """Between RayCrafter's own 6 um steps the V-shaped curve is not a straight line (#141)."""
    from raycrafter import Bench

    from evaluation_tools.designs import DESIGNS_FOLDER, FROM_RAYCRAFTER, REPO_ROOT
    from evaluation_tools.from_raycrafter.spot_convergence import rms_spot_at_offsets

    bench = Bench(empty=True)
    bench.load_project(
        next(
            (REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / "250mm_TL_achro_obj_at_infinity").glob(
                "*.raycrafter"
            )
        )
    )
    curve = bench.through_focus(0)
    grid = curve.offsets
    best = int(np.argmin(curve.rms_current))

    # at its own steps it is RayCrafter's curve
    assert np.allclose(rms_spot_at_offsets(bench, 0, grid), curve.rms_current, rtol=1e-9)
    # half a step either side of best focus the exact value is below the chord (the V is convex)
    middle = (grid[best] + grid[best + 1]) / 2
    exact = rms_spot_at_offsets(bench, 0, np.array([middle]))[0]
    chord = np.interp(middle, grid, curve.rms_current)
    assert exact < chord
    assert chord - exact > 1e-4 * curve.rms_current[best]
