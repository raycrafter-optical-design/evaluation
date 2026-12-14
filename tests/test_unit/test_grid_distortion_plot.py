"""Tests of the grid distortion figure's reading and interpolation (evaluation #176)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import matplotlib
import numpy as np
import pytest

matplotlib.use("Agg")

from evaluation_tools.grid_distortion_plot import (  # noqa: E402
    at_zemax_points,
    grid_distortion_comparison_figure,
    grid_distortion_figure,
    magnification_shown,
    raycrafter_at_zemax_points,
    read_zemax_grid,
)

HEADER = """Listing of Grid Distortion Data

Units are Millimeters.
Field units are degrees
Wavelength: 0.55500 µm
Reference Coordinates: Xref =  0.00000E+00, Yref =  0.00000E+00

   i\t   j\t   X-Field  \t   Y-Field  \t   R-Field  \t  Predicted X\t  Predicted Y\t   Real X\t   Real Y\t   Distortion
"""


def write_listing(path: Path, percent_of: callable) -> None:
    """A 3 x 3 listing, i (x) outer and j (y) inner as Zemax writes it."""
    lines = [HEADER]
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            x, y = float(i), 2.0 * j  # y field twice x, to tell the axes apart
            percent = percent_of(x, y)
            scale = 1 + percent / 100
            lines.append(
                f"  {i}\t  {j}\t {x:.5E}\t {y:.5E}\t {np.hypot(x, y):.5E}\t {10 * x:.5E}\t"
                f" {10 * y:.5E}\t {10 * x * scale:.5E}\t {10 * y * scale:.5E}\t   {percent:.6f}%\n"
            )
    lines.append("\nMaximum distortion: 0%\n")
    path.write_text("".join(lines), encoding="utf-8")


def test_read_puts_y_along_the_first_axis(tmp_path: Path) -> None:
    path = tmp_path / "grid_distortion.txt"
    write_listing(path, lambda x, y: 0.1 * x + 0.01 * y)
    grid = read_zemax_grid(path)
    assert grid.field_x[0].tolist() == [-1.0, 0.0, 1.0]
    assert grid.field_y[:, 0].tolist() == [-2.0, 0.0, 2.0]
    assert grid.distortion_percent[2, 0] == pytest.approx(-0.1 + 0.02)
    assert grid.wavelength_um == pytest.approx(0.555)
    assert grid.field_units == "degrees"


def test_read_refuses_a_grid_that_is_not_square(tmp_path: Path) -> None:
    path = tmp_path / "grid_distortion.txt"
    write_listing(path, lambda x, y: 0.0)
    text = path.read_text(encoding="utf-8").splitlines(keepends=True)
    del text[-3]  # one point fewer
    path.write_text("".join(text), encoding="utf-8")
    with pytest.raises(ValueError, match="square"):
        read_zemax_grid(path)


def test_magnification_is_one_two_or_five_times_a_power_of_ten() -> None:
    offsets = [np.array([0.0, 1e-4, -2e-4])]
    # 0.06 x 2 / 2e-4 = 600, so 500.
    assert magnification_shown(offsets, 2.0) == 500
    assert magnification_shown([np.array([0.5])], 2.0) == 1  # already large: to scale


def ours_on(grid, percent_of: callable) -> SimpleNamespace:
    """A stand-in for RayCrafter's result, on the same field points as ``grid``."""
    percent = percent_of(grid.field_x, grid.field_y)
    percent[1, 1] = np.nan  # RayCrafter's middle point is 0/0
    return SimpleNamespace(
        object_x=grid.field_x,
        object_y=grid.field_y,
        grid_distortion_percent=percent,
        image_x=grid.real_x,
        image_y=grid.real_y,
        ideal_x=grid.predicted_x,
        ideal_y=grid.predicted_y,
        output_angles=False,
    )


def test_interpolation_at_the_same_points_gives_the_same_values(tmp_path: Path) -> None:
    path = tmp_path / "grid_distortion.txt"
    write_listing(path, lambda x, y: 0.1 * x + 0.01 * y)
    grid = read_zemax_grid(path)
    ours = ours_on(grid, lambda x, y: 0.1 * x + 0.01 * y)
    np.testing.assert_allclose(raycrafter_at_zemax_points(ours, grid), grid.distortion_percent)


def test_the_figure_draws(tmp_path: Path) -> None:
    path = tmp_path / "grid_distortion.txt"
    write_listing(path, lambda x, y: 0.05 * (x * x + y * y))
    grid = read_zemax_grid(path)
    figure = grid_distortion_figure(ours_on(grid, lambda x, y: 0.05 * (x * x + y * y)), grid)
    assert len(figure.axes) == 3  # the grid, the difference and its colour bar


def test_a_blocked_point_does_not_stop_the_interpolation(tmp_path: Path) -> None:
    # scipy's cubic refuses NaN; a design whose grid corner is vignetted must still compare.
    axis = np.linspace(-1, 1, 5)
    x, y = np.meshgrid(axis, axis)
    values = 0.1 * x + 0.2 * y
    values[0, 0] = np.nan
    ours = SimpleNamespace(object_x=x, object_y=y)
    theirs = SimpleNamespace(field_x=x, field_y=y)
    result = at_zemax_points(ours, values, theirs)
    assert np.isnan(result[0, 0])
    np.testing.assert_allclose(result[2:, 2:], values[2:, 2:])


@pytest.mark.parametrize(
    ("units_line", "finite", "drawn"),
    [
        ("Field units are degrees\n", False, True),
        ("Field units are degrees\n", True, False),
        ("", False, False),  # an image-height field (no units line) for beams at angles
        ("", True, True),
    ],
)
def test_no_figure_when_the_programs_measure_the_field_differently(
    tmp_path: Path, units_line: str, finite: bool, drawn: bool
) -> None:
    path = tmp_path / "grid_distortion.txt"
    write_listing(path, lambda x, y: 0.0)
    path.write_text(
        path.read_text(encoding="utf-8").replace("Field units are degrees\n", units_line),
        encoding="utf-8",
    )
    grid = read_zemax_grid(path)
    bench = SimpleNamespace(
        fields=[SimpleNamespace(wavelength_nm=555.0)],
        _state=lambda index: SimpleNamespace(has_finite_object=finite),
        distortion=lambda index, grid_points: SimpleNamespace(
            unavailable_reason="", has_grid=True, **vars(ours_on(grid, lambda x, y: 0 * x))
        ),
    )
    figure = grid_distortion_comparison_figure(bench, path)
    assert (figure is not None) == drawn
