"""The comparison of stopped-down designs, on made-up rays."""

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.cut_beam import ray_statistics
from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil


def rays_through_a_small_opening() -> dict[str, np.ndarray]:
    """100 rings over the pupil, of which 10 get through: a disc of radius 0.5 mm, brought to a
    focus 50 mm on, seen 10 mm behind that focus."""
    px, py = (np.array(each) for each in hexapolar_pupil(100))
    through = np.hypot(px, py) <= 0.1 + 1e-12
    height_x, height_y = 5.0 * px, 5.0 * py
    slope_x, slope_y = -height_x / 50.0, -height_y / 50.0
    normal = 1.0 / np.sqrt(1.0 + slope_x**2 + slope_y**2)
    return {
        "px": px,
        "py": py,
        "X": height_x + 60.0 * slope_x,
        "Y": height_y + 60.0 * slope_y,
        "Z": np.zeros_like(px),
        "L": slope_x * normal,
        "M": slope_y * normal,
        "N": normal,
        "opd": np.zeros_like(px),
        "vignetteCode": np.where(through, 0.0, 1.0),
    }


def test_statistics_of_the_rays_that_get_through():
    result = ray_statistics(rays_through_a_small_opening())

    assert result["rays_through"] == 331
    assert result["radius_mm"] == pytest.approx(0.1)
    assert result["rms_spot_mm"] == pytest.approx(0.1 / np.sqrt(2), rel=0.005)
    assert result["divergence_urad"] == pytest.approx(0.01 / np.sqrt(2) * 1e6, rel=0.005)
    assert result["best_focus_offset_mm"] == pytest.approx(-10.0)


def test_too_few_rays_are_refused():
    rays = rays_through_a_small_opening()
    rays["vignetteCode"][1:] = 1.0

    with pytest.raises(ValueError, match="only 1"):
        ray_statistics(rays)
