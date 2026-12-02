"""Reading a cutoff from Zemax's MTF table."""

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.mtf_cutoff import zemax_cutoff_per_mm

FREQUENCY = np.arange(0.0, 101.0, 10.0)


def curve(cutoff: float) -> tuple[np.ndarray, np.ndarray]:
    return FREQUENCY, np.clip(1 - FREQUENCY / cutoff, 0.0, None)


def test_the_cutoff_is_that_of_the_axis_that_reaches_farther() -> None:
    assert zemax_cutoff_per_mm([curve(45.0), curve(85.0)]) == pytest.approx(90.0, rel=1e-3)


def test_a_table_that_ends_below_the_cutoff_gives_none() -> None:
    assert zemax_cutoff_per_mm([curve(45.0), curve(400.0)]) is None


def test_the_cutoff_is_interpolated_to_where_the_curve_reaches_nothing() -> None:
    # 3e-4 at 40 cycles/mm and 0 at 50: it crosses 1e-4 two thirds of the way between them.
    values = np.zeros_like(FREQUENCY)
    values[:4] = [1.0, 0.7, 0.3, 0.05]
    values[4] = 3e-4

    assert zemax_cutoff_per_mm([(FREQUENCY, values)]) == pytest.approx(46.667, rel=1e-3)
