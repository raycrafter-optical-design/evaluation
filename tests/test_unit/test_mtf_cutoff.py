"""Reading a cutoff from Zemax's MTF table."""

import numpy as np

from evaluation_tools.from_raycrafter.mtf_cutoff import zemax_cutoff_per_mm

FREQUENCY = np.arange(0.0, 101.0, 10.0)


def curve(cutoff: float) -> tuple[np.ndarray, np.ndarray]:
    return FREQUENCY, np.clip(1 - FREQUENCY / cutoff, 0.0, None)


def test_the_cutoff_is_that_of_the_axis_that_reaches_farther() -> None:
    assert zemax_cutoff_per_mm([curve(45.0), curve(85.0)]) == 80.0


def test_a_table_that_ends_below_the_cutoff_gives_none() -> None:
    assert zemax_cutoff_per_mm([curve(45.0), curve(400.0)]) is None
