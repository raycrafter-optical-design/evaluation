"""The fine pupil quadrature."""

import numpy as np

from evaluation_tools.from_raycrafter.spot_convergence import pupil_quadrature


def test_quadrature_gives_the_moments_of_a_uniform_disc() -> None:
    x, y, weight = pupil_quadrature()
    radius_squared = x**2 + y**2

    assert np.isclose(weight.sum(), 1.0)
    assert np.isclose(weight @ radius_squared, 1 / 2)
    assert np.isclose(weight @ radius_squared**5, 1 / 6)
    assert np.isclose(weight @ x, 0.0)
