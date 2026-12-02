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
