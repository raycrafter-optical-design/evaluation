"""Both programs on the same rays, for a lens with its stop inside (``blackbox/same_rays.py``), and
which rows that may set aside (``pages/same_rays_rows.py``)."""

from __future__ import annotations

import copy

import numpy as np
import pytest

from evaluation_tools.blackbox import same_rays
from evaluation_tools.pages import same_rays_rows as rows_module
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import row, summary_of


@pytest.fixture(autouse=True)
def black_box_tolerances():
    """A black box's page has tolerances of its own for its rays."""
    with tolerances.overridden(tolerances.SURROGATE):
        yield


def found() -> dict:
    """What ``same_rays.compare`` gives for a lens that agrees on the same rays."""
    return {
        "fields": [
            {
                "wavelength_um": 0.92,
                "rays": 331,
                "position_worst_mm": 2e-7,
                "slope_worst": 3e-7,
                "path_worst_waves": 6e-4,
                "ray_fan_worst_mm": 3e-7,
                "fan_points_differ": 0,
                "distortion_points": 2e-5,
                "edge": {"worst_mm": 0.006, "light_percent": 0.1, "rays": 60, "stopped": 2},
                "rms_spot_mm": {"raycrafter": 1.0001e-3, "zemax": 1e-3},
                "through_focus": {
                    "offset_mm": [0.0, 0.01],
                    "zemax_mm": [1e-3, 5e-3],
                    "raycrafter_mm": [1e-3, 5e-3],
                },
            }
        ],
        "own_filling": {"spots": 63, "worst_percent": 1.1},
    }


def own_rows() -> list[dict]:
    """Rows of each program's own numbers, all of them apart."""
    return [
        row(rows_module.FAN, 9e-4, tolerances.RAY_POSITION),
        row(rows_module.FAN_EDGE, 2.4, tolerances.BLOCKED_RAYS),
        row(rows_module.SLOPE, 0.02, tolerances.RAY_SLOPE),
        row(rows_module.SPOT, 11.6, tolerances.RMS_SPOT),
        row(rows_module.DISTORTION, 0.0099, tolerances.DISTORTION),
        row(rows_module.GRID, 0.0099, tolerances.DISTORTION),
        row("MTF plot (one wavelength)", 0.0101, tolerances.MTF),
    ]


def results(same: dict) -> dict[str, dict]:
    """The rows after the check, by label."""
    rows = rows_module.with_same_rays(own_rows(), {same_rays.SAME_RAYS: same})
    return {entry["label"]: entry for entry in rows}


def test_rows_that_agree_on_the_same_rays_are_set_aside_and_say_why():
    judged = results(found())

    for label in (rows_module.FAN, rows_module.SLOPE, rows_module.SPOT, rows_module.GRID):
        assert judged[label]["result"] == "definition"
        assert "Not an error of the lens model" in judged[label]["note"]
    assert judged[rows_module.SPOT + rows_module.SUFFIX]["result"] == "match"
    # 0.01 %, not the 0 % that the row's floor of 1 nm makes of it
    assert "the difference is 0.01 %" in summary_of(judged[rows_module.SPOT]["note"])
    assert judged["MTF plot (one wavelength)"]["result"] == "partial"  # no same-ray row: left alone


@pytest.mark.parametrize(
    ("key", "value", "stays"),
    [
        ("ray_fan_worst_mm", 5e-4, [rows_module.FAN]),
        ("fan_points_differ", 1, [rows_module.FAN_EDGE]),
        ("distortion_points", 0.009, [rows_module.DISTORTION, rows_module.GRID]),
        # The rays themselves: then nothing is explained
        ("position_worst_mm", 5e-4, [rows_module.FAN, rows_module.SPOT, rows_module.GRID]),
        ("slope_worst", 1e-4, [rows_module.SLOPE, rows_module.SPOT]),
        ("path_worst_waves", 0.5, [rows_module.SLOPE, rows_module.SPOT]),
    ],
)
def test_a_row_that_the_same_rays_do_not_explain_stays_scored(key, value, stays):
    same = found()
    same["fields"][0][key] = value
    judged = results(same)

    for label in stays:
        assert judged[label]["result"] in ("partial", "fail")
        assert judged[label]["note"].startswith("Only part of this is how each program fills")


def test_a_spot_that_differs_on_the_same_rays_stays_a_fail():
    same = found()
    same["fields"][0]["rms_spot_mm"]["raycrafter"] = 1.1e-3

    assert results(same)[rows_module.SPOT]["result"] == "fail"


def test_nothing_is_set_aside_if_raycrafter_does_not_fill_the_lens_as_the_page_says():
    same = found()
    same["own_filling"]["worst_percent"] = 20.0
    judged = results(same)

    assert judged[rows_module.SPOT]["result"] == "fail"
    assert judged[rows_module.OWN]["result"] == "fail"


def test_a_row_with_no_number_is_never_set_aside():
    rows = [row(rows_module.SPOT, float("nan"), tolerances.RMS_SPOT)]

    assert rows_module.with_same_rays(rows, {same_rays.SAME_RAYS: found()})[0]["result"] == "fail"


def test_other_designs_are_left_as_they_are():
    rows = own_rows()

    assert rows_module.with_same_rays(copy.deepcopy(rows), {}) == rows


def test_the_even_filling_is_even():
    points, share = same_rays.even_stop()
    radius = np.hypot(*points.T)

    assert share.sum() == pytest.approx(1)
    assert share @ radius**2 == pytest.approx(1 / 2)  # a disc's mean square radius
    assert share @ radius**4 == pytest.approx(1 / 3)


def test_entry_points_are_carried_over_to_other_pupil_points():
    pupil, _ = same_rays.even_stop()
    entry = np.column_stack([pupil[:, 0] + 0.02 * pupil[:, 1] ** 3, 0.98 * pupil[:, 1]])

    carried = same_rays.carried_to(entry, pupil, np.array([[0.0, 1.0], [0.3, -0.4]]))

    assert carried == pytest.approx(np.array([[0.02, 0.98], [0.3 - 0.02 * 0.064, -0.392]]))


def test_rays_to_one_point_with_equal_paths_have_no_path_difference():
    slopes = np.linspace(-0.3, 0.3, 5)
    along_z = 1 / np.sqrt(1 + slopes**2)
    centre_mm = 0.7
    traced = {
        "rays": np.column_stack([0 * slopes, 0 * slopes + centre_mm, 0 * slopes, slopes]),
        "direction": np.column_stack([0 * slopes, slopes * along_z, along_z]),
        "path_mm": np.full(5, 12.0),
    }

    path = same_rays.path_difference_waves(traced, 2, (80.0, centre_mm), 1.33, 0.92)
    assert path == pytest.approx(np.zeros(5), abs=1e-6)

    traced["path_mm"][0] += 0.92e-3  # one wave longer
    path = same_rays.path_difference_waves(traced, 2, (80.0, centre_mm), 1.33, 0.92)
    assert path[0] == pytest.approx(-1)
