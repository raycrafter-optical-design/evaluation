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
                "rim_rays": 60,
                "path_worst_waves": 6e-4,
                "ray_fan_worst_mm": 3e-7,
                "fan_points_differ": 0,
                "distortion_points": 2e-5,
                "edge": {"worst_mm": 0.006, "light_percent": 0.1, "rays": 60, "stopped": 2},
                "through_focus": {
                    "offset_mm": [0.0, 0.01],
                    "zemax_mm": [1e-3, 5e-3],
                    "raycrafter_mm": [1e-3, 5e-3],
                },
            }
        ],
        "spots": [{"raycrafter": 1.0001e-3, "zemax": 1e-3}],
        "held_out": {"rays": 2859, "slope_worst": 1e-9},
        "own_filling": {"spots": 63, "worst_percent": 1.1, "trimmed_percent": 3.1},
    }


def own_rows() -> list[dict]:
    """Rows of each program's own numbers, all of them apart."""
    return [
        row(rows_module.FAN, 9e-4, tolerances.RAY_POSITION),
        row(rows_module.FAN_EDGE, 2.4, tolerances.BLOCKED_RAYS),
        row(rows_module.SLOPE, 0.02, tolerances.RAY_SLOPE),
        row(rows_module.SPOT, 11.6, tolerances.RMS_SPOT),
        row(rows_module.FOCUS, 4.8, tolerances.RMS_SPOT),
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
    same["spots"][0]["raycrafter"] = 1.1e-3

    assert results(same)[rows_module.SPOT]["result"] == "fail"


def test_nothing_is_set_aside_if_raycrafter_does_not_fill_the_lens_as_the_page_says():
    same = found()
    same["own_filling"]["worst_percent"] = 2.5  # Partial as a row, but too much to call explained

    assert results(same)[rows_module.SPOT]["result"] == "fail"


@pytest.mark.parametrize("held_out", [None, {"rays": 2859, "slope_worst": 1e-3}])
def test_nothing_is_set_aside_unless_directions_from_known_entry_points_agree(held_out):
    """Where most rays enter is solved from their slopes, so those slopes prove nothing."""
    judged = results(found() | {"held_out": held_out})

    assert judged[rows_module.SPOT]["result"] == "fail"
    assert judged[rows_module.FAN]["result"] != "definition"


def test_the_focus_curve_and_an_edge_far_off_stay_scored():
    same = found()
    same["fields"][0]["through_focus"]["raycrafter_mm"] = [1.2e-3, 5e-3]
    same["fields"][0]["edge"]["light_percent"] = 5.0
    judged = results(same)

    assert judged[rows_module.FOCUS]["result"] != "definition"
    assert judged[rows_module.FAN_EDGE]["result"] != "definition"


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


class StandInLens:
    """A launcher of a made-up lens: slope at the image ``-0.3 entry``, a little distorted, landing in
    proportion to its cube; ``fault`` bends the slopes smoothly, zero at the axis and the edge."""

    radius_mm, centre_mm = 10.0, np.zeros(2)

    def __init__(self, fault: float = 0.0):
        self.fault = fault

    def __call__(self, points):
        squared = (points**2).sum(1)[:, None]
        bent = points * (1 + self.fault * squared * np.clip(1 - squared, 0, None) ** 4)
        slopes = -0.3 * bent * (1 + 0.1 * (bent**2).sum(1)[:, None])
        rays = np.column_stack([1e-3 * bent * (bent**2).sum(1)[:, None], slopes])
        return {"rays": rays, "lit": squared[:, 0] <= 1}


def test_entry_points_are_found_from_the_slopes():
    points, _ = same_rays.even_stop()
    slopes = StandInLens()(points)["rays"][:, 2:]

    assert same_rays.matching_pupil_points(StandInLens(), slopes, 0.9 * points) == pytest.approx(
        points, abs=1e-7
    )


def test_a_lens_that_bends_the_rim_wrongly_is_seen_from_zemaxs_own_entry_points():
    turn = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    edge = np.column_stack([np.sin(turn), np.cos(turn)])
    rim = {"px": edge[:, 0], "py": edge[:, 1], "X": 9.0 * edge[:, 0], "Y": 9.0 * edge[:, 1]}
    traced = {"px": np.append(edge[:, 0], 0.0), "py": np.append(edge[:, 1], 0.0)}
    slopes = StandInLens()(np.vstack([0.9 * edge, [[0, 0]]]))["rays"][:, 2:]

    good = same_rays.directions_from_the_rim(StandInLens(), rim, traced, slopes)
    assert good["rim_rays"] == 12 and good["slope_worst"] < 1e-12
    # 9 mm is inside the made-up beam, where the fault is not zero
    bad = same_rays.directions_from_the_rim(StandInLens(5.0), rim, traced, slopes)
    assert bad["slope_worst"] > 1e-4


def test_the_area_rms_of_an_even_disc():
    points, share = same_rays.even_stop()

    assert same_rays.area_rms_mm(*(2 * points).T, share) == pytest.approx(2 / np.sqrt(2))


def test_the_short_table_has_the_light_at_the_edge_too():
    rows = rows_module.with_same_rays(own_rows(), {same_rays.SAME_RAYS: found()})

    table = rows_module.summary_html(rows)
    assert table.count("<tr>") == len(rows_module.SUMMARY)
    assert "Light at the edge" in table
