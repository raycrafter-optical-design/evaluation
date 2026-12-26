"""Reading a cutoff from Zemax's MTF table."""

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.mtf_cutoff import (
    cutoff_is_readable,
    ends_before_the_cutoff,
    stops_on_a_null,
    zemax_cutoff_per_mm,
)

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


def round_pupil(cutoff: float, frequency: np.ndarray) -> np.ndarray:
    nu = np.clip(frequency / cutoff, 0.0, 1.0)
    return 2 / np.pi * (np.arccos(nu) - nu * np.sqrt(1 - nu**2))


def test_a_perfect_pupils_cutoff_is_readable_and_a_faded_ones_is_not() -> None:
    """raycrafter #391: the f/5 sphere's curve is at noise (5e-4) long before its cutoff."""
    frequency = np.linspace(0.0, 400.0, 401)
    perfect = round_pupil(363.0, frequency)
    faded = np.where(frequency < 140.0, round_pupil(363.0, frequency), 5e-4)
    faded[frequency > 361.0] = 0.0

    assert cutoff_is_readable([(frequency, perfect)], zemax_cutoff_per_mm([(frequency, perfect)]))
    assert not cutoff_is_readable([(frequency, faded)], zemax_cutoff_per_mm([(frequency, faded)]))


def test_a_lobe_near_the_cutoff_makes_it_readable_though_90_percent_is_in_a_dip() -> None:
    """cut_cone_object_point: a dip at 313 of 348 cycles/mm, a 5e-3 lobe at 330."""
    frequency = np.array([0.0, 300.0, 313.0, 330.0, 346.0, 350.0, 360.0])
    values = np.array([1.0, 3e-3, 2e-4, 5e-3, 4e-4, 0.0, 0.0])
    cutoff = zemax_cutoff_per_mm([(frequency, values)])

    assert cutoff_is_readable([(frequency, values)], cutoff)


def test_the_same_rule_reads_a_round_pupil_just_short_of_its_edge() -> None:
    """Read where it reaches nothing, a round pupil's cutoff is 0.2 % short of the cone's edge,
    whoever's curve it is (raycrafter #391)."""
    frequency = np.linspace(0.0, 363.0, 101)
    read = zemax_cutoff_per_mm([(frequency, round_pupil(363.0, frequency))])

    assert read == pytest.approx(363.0, rel=3e-3) and read < 363.0


def test_a_table_that_stops_on_a_null_short_of_raycrafters_cutoff_shows_no_cutoff() -> None:
    """Evaluation #293 (finite_object_distortion, 0 mm): Zemax's Huygens table ends at 300
    cycles/mm on a null (9e-05) after a 5e-3 lobe; RayCrafter's cutoff is 344."""
    frequency = np.array([0.0, 275.0, 288.0, 297.0, 299.0, 300.0])
    values = np.array([1.0, 1e-4, 5e-3, 1.7e-3, 4.8e-4, 9e-5])
    curves = [(frequency, values), (frequency, values)]

    assert zemax_cutoff_per_mm(curves) == pytest.approx(300.0, abs=0.1)  # the table's end
    assert stops_on_a_null(curves, expected_cutoff_per_mm=344.0)


def test_a_table_that_reaches_raycrafters_cutoff_still_shows_it() -> None:
    """asphere_ACL2520U: Zemax's last sample, 0 at 1610 cycles/mm, is past RayCrafter's 1607.6."""
    frequency = np.array([0.0, 1590.0, 1600.0, 1610.0])
    values = np.array([1.0, 3e-4, 1.05e-4, 0.0])
    reaches = [(frequency, values)]
    stays = [(frequency, np.array([1.0, 3e-4, 0.0, 0.0]))]

    assert not stops_on_a_null(reaches, expected_cutoff_per_mm=1607.6)
    assert not stops_on_a_null(stays, expected_cutoff_per_mm=1700.0)


def test_a_curve_that_ends_while_the_limit_is_high_does_not_show_the_cutoff() -> None:
    """raycrafter #440: far from focus RayCrafter's curve of oap_built_90deg ends at 22 of 826
    cycles/mm; read as a cutoff, that was a false Fail of 97 %."""
    assert ends_before_the_cutoff([0.9624, 0.9642])
    assert not ends_before_the_cutoff([0.0, 6.3e-6])
    assert not ends_before_the_cutoff([1.1e-4, 1.1e-4])  # a pupil with spider vanes
