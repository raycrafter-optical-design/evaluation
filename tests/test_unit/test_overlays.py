"""Zemax's points on RayCrafter's plots."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest

from evaluation_tools.from_raycrafter.overlays import (
    field_curvature_overlay,
    per_mm,
    widen_to_include,
)


@pytest.mark.parametrize(
    ("label", "factor"), [("RMS spot radius (um)", 1000.0), ("y (µm)", 1000.0), ("z (mm)", 1.0)]
)
def test_unit_is_read_from_the_axis_label(label: str, factor: float) -> None:
    assert per_mm(label) == factor


def test_a_label_without_a_unit_is_refused() -> None:
    with pytest.raises(ValueError):
        per_mm("RMS spot radius")


def test_limits_widen_for_an_overlay_and_stay_inverted() -> None:
    figure, axes = plt.subplots()
    axes.set_xlim(0, 1)
    axes.set_ylim(2, 0)

    widen_to_include(axes, np.array([0.5, np.nan]), np.array([-1.0, 3.0]))

    assert axes.get_xlim() == (0, 1)
    top, bottom = axes.get_ylim()
    assert top > 3.0 and bottom < -1.0
    plt.close(figure)


@pytest.mark.parametrize(
    ("label", "scale"), [("focus shift from image plane (um)", 1000.0), ("focus shift (mm)", 1.0)]
)
def test_field_curvature_points_follow_the_axis_unit(label: str, scale: float) -> None:
    figure, axes = plt.subplots()
    axes.set_xlabel(label)
    axes.set_ylabel("field angle (deg)")
    angles = np.array([0.0, 5.0, 10.0])
    shifts_mm = np.array([0.0, 0.004, 0.007])

    x, y = field_curvature_overlay(axes, angles, shifts_mm)

    np.testing.assert_allclose(x, shifts_mm * scale)
    np.testing.assert_allclose(y, angles)
    plt.close(figure)


def test_field_curvature_points_follow_a_swapped_orientation() -> None:
    figure, axes = plt.subplots()
    axes.set_xlabel("field angle (deg)")
    axes.set_ylabel("focus shift (um)")

    x, y = field_curvature_overlay(axes, np.array([1.0, 2.0]), np.array([0.001, 0.002]))

    np.testing.assert_allclose(x, [1.0, 2.0])
    np.testing.assert_allclose(y, [1.0, 2.0])
    plt.close(figure)


def test_field_curvature_overlay_lies_on_raycrafters_own_curve() -> None:
    """Zemax's points, given RayCrafter's own shifts, fall on RayCrafter's drawn curve."""
    from raycrafter import Bench

    design = Path("designs/from_raycrafter/asphere_AL7560")
    bench = Bench(empty=True)
    bench.load_project(design / "asphere_AL7560.raycrafter")
    result = bench.field_curvature()
    figure = bench.plot("field_curvature", 0)
    axes = figure.axes[0]
    tangential_line = next(line for line in axes.get_lines() if line.get_label() == "tangential")
    drawn = np.column_stack(tangential_line.get_data())
    x, y = field_curvature_overlay(axes, result.angles, result.tangential_shift)
    # Each overlay point is on the drawn curve: the nearest drawn point is close in both axes.
    span_x = np.ptp(drawn[:, 0]) or 1.0
    span_y = np.ptp(drawn[:, 1]) or 1.0
    for px, py in zip(x[np.isfinite(x)], y[np.isfinite(x)]):
        gap = np.hypot((drawn[:, 0] - px) / span_x, (drawn[:, 1] - py) / span_y).min()
        assert gap < 0.1
    plt.close(figure)
