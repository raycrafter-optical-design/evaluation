"""Optiland's grid distortion is read at Zemax's grid points, like for like (evaluation #232).

Optiland's own GridDistortion puts its corner inside Zemax's (linear in angle, at +-sqrt(2)/2 of
the field), so its largest value is that of a smaller field: 1 to 2 % low at 10 to 20 deg.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from optiland import analysis
from optiland.optic import Optic

from evaluation_tools.from_zemax.optiland_grid_distortion import at_zemax_points
from evaluation_tools.pages import zemax_run

MAX_FIELD_DEG = 20.0
HEADER = """Listing of Grid Distortion Data

Units are Millimeters.
Field units are degrees
Wavelength: 0.55000 µm

   i\t   j\t   X-Field  \t   Y-Field  \t   R-Field  \t  Predicted X\t  Predicted Y\t   Real X\t   Real Y\t   Distortion
"""


def singlet() -> Optic:
    """A BK7 singlet behind its stop, with a 20 deg field: about 6 % distortion at the edge."""
    lens = Optic()
    lens.surfaces.add(index=0, thickness=np.inf)
    lens.surfaces.add(index=1, thickness=20.0, is_stop=True)
    lens.surfaces.add(index=2, radius=60.0, thickness=6.0, material="N-BK7")
    lens.surfaces.add(index=3, radius=-60.0, thickness=55.0)
    lens.surfaces.add(index=4)
    lens.set_aperture("EPD", 5.0)
    lens.fields.set_type("angle")
    lens.fields.add(y=0.0)
    lens.fields.add(y=MAX_FIELD_DEG)
    lens.wavelengths.add(0.55, is_primary=True)
    return lens


def write_zemax_placed_listing(path: Path, side: int = 13) -> None:
    """A listing with Zemax's grid of beams: even in tan(field), the corner at the largest field
    radially (tan^2 x + tan^2 y = tan^2 20 deg). Only the field columns are read here."""
    half = side // 2
    lines = [HEADER]
    for i in range(-half, half + 1):
        for j in range(-half, half + 1):
            tangent = math.tan(math.radians(MAX_FIELD_DEG)) / math.sqrt(2)
            x = math.degrees(math.atan(i / half * tangent))
            y = math.degrees(math.atan(j / half * tangent))
            radial = math.degrees(
                math.atan(math.hypot(math.tan(math.radians(x)), math.tan(math.radians(y))))
            )
            lines.append(
                f"  {i}\t  {j}\t {x:.5E}\t {y:.5E}\t {radial:.5E}\t 0.0\t 0.0\t 0.0\t 0.0\t   -1.0%\n"
            )
    path.write_text("".join(lines), encoding="utf-8")


def test_at_zemax_points_the_corner_is_the_distortion_at_the_largest_field(tmp_path: Path) -> None:
    lens = singlet()
    listing = tmp_path / "grid_distortion.txt"
    write_zemax_placed_listing(listing)

    found = at_zemax_points(lens, listing)
    f_tan = analysis.Distortion(lens, num_points=2001).data[0]
    at_edge = abs(float(np.ravel(f_tan)[-1]))  # Optiland's own f-tan distortion at 20 deg

    # Zemax's corner (x = y = 14.43 deg) is the 20 deg field, so there the grid distortion is
    # the f-tan distortion at 20 deg, which is also the largest of the grid
    assert found["zemax_corner_field"] == pytest.approx(14.43, abs=0.01)
    assert found["optiland_at_zemax_corner_percent"] == pytest.approx(at_edge, rel=1e-5)
    assert found["optiland_largest_percent"] == pytest.approx(at_edge, rel=1e-5)

    # Optiland's own grid stops short of that corner (19.6 deg radially): about 4 % lower here
    with np.errstate(invalid="ignore", divide="ignore"):  # its middle point is 0 / 0
        own_grid = analysis.GridDistortion(lens, num_points=13)
    own = float(np.ravel(own_grid.data["max_distortion"])[0])
    assert own < 0.97 * found["optiland_largest_percent"]


def grid_system(grid: dict) -> dict:
    """One system's results with only what the distortion rows read."""
    return {
        "distortion": {
            "f_tan": {"worst_difference_percent": 0.0},
            "f_theta": {"worst_difference_percent": 0.0},
            "grid": grid,
        },
        "field_curvature": {
            "optiland_own_at_edge_mm": [0.0, 0.0],
            "zemax_at_edge_mm": [0.0, 0.0],
            "rays_worst_difference_mm": [0.0, 0.0],
        },
        "folded": False,
    }


def grid_row(grid: dict) -> dict | None:
    rows = zemax_run.distortion_rows([grid_system(grid)])
    return next((row for row in rows if row["label"] == "Grid distortion, largest"), None)


def test_the_row_scores_the_number_at_zemax_points_not_optilands_own_grid() -> None:
    grid = {
        "zemax_largest_percent": 3.1392,
        "optiland_largest_percent": 3.1003,  # its own grid: 0.039 points low, Partial
        "at_zemax_points": {"optiland_largest_percent": 3.13921},
    }
    row = grid_row(grid)
    assert row["result"] == "match"
    assert "Zemax's grid points" in row["note"] and "gives 3.1 % against" in row["note"]


def test_a_result_from_before_has_no_grid_row() -> None:
    # Only Optiland's own grid: no like-for-like number, so no verdict either way
    assert grid_row({"zemax_largest_percent": 3.1392, "optiland_largest_percent": 3.1003}) is None


def test_a_value_that_is_not_finite_is_left_out_of_the_largest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The middle point is 0 / 0, or x / 0 if its chief ray lands a rounding error away from the
    # fitted origin; GridDistortion itself counts only finite values, and so must this
    from optiland.analysis.distortion_strategies import RotationalDistortionModel

    lens = singlet()
    listing = tmp_path / "grid_distortion.txt"
    write_zemax_placed_listing(listing)
    expected = at_zemax_points(lens, listing)["optiland_largest_percent"]

    percent = RotationalDistortionModel.percent

    def with_an_infinite_middle(self, result, *, signed=False):
        values = np.array(percent(self, result, signed=signed), dtype=float)
        values[values.size // 2] = np.inf  # the middle point of the 13 x 13 grid
        return values

    monkeypatch.setattr(RotationalDistortionModel, "percent", with_an_infinite_middle)
    assert at_zemax_points(lens, listing)["optiland_largest_percent"] == pytest.approx(expected)
