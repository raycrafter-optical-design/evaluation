"""RayCrafter's rays ray by ray and its RMS spot against focus, for designs made in Zemax and
black boxes (evaluation #180): the pairing, the files read and the rows, on small synthetic data."""

from __future__ import annotations

import csv
import math
from types import SimpleNamespace

import numpy as np

from evaluation_tools.from_raycrafter import image_rays
from evaluation_tools.from_zemax import compare_raycrafter, raycrafter_rays_focus
from evaluation_tools.pages import tolerances, zemax_run_ray_rows

ONE_RING = 7  # a hexapolar pattern of one ring: 1 + 3 * 1 * 2 points


def spot_of(points: np.ndarray, **overrides) -> SimpleNamespace:
    """A spot whose rays are ``points`` (``(n, 4)``: x, y, dx/dz, dy/dz), all drawn."""
    count = len(points)
    fields = dict(
        position_x=points[:, 0],
        position_y=points[:, 1],
        slope_x=points[:, 2],
        slope_y=points[:, 3],
        drawn=np.ones(count, dtype=bool),
        x=points[:, 0],
        pattern_rays_through=count,
    )
    return SimpleNamespace(**(fields | overrides))


def pattern_points() -> np.ndarray:
    """Seven distinct rays, as one ring of rays would be."""
    angle = np.linspace(0, 2 * np.pi, 7)
    return np.column_stack([np.cos(angle), np.sin(angle), 0.01 * angle, -0.02 * angle])


def test_rays_that_agree_are_paired_and_the_worst_position_and_slope_are_found():
    theirs = pattern_points()
    ours = theirs.copy()
    ours[3] += [3e-6, 4e-6, 0.0, 0.0]  # a position 5e-6 mm off
    ours[5] += [0.0, 0.0, 6e-7, 8e-7]  # a slope 1e-6 off

    found = image_rays.pair_ray_differences(spot_of(ours), theirs, np.ones(7, bool), rings=1)

    assert found["paired"] and found["compared"] == 7
    assert math.isclose(found["position_worst_mm"], 5e-6, rel_tol=1e-6)
    assert math.isclose(found["slope_worst"], 1e-6, rel_tol=1e-6)


def test_a_ray_zemax_stops_is_counted_and_left_out_of_the_comparison():
    theirs = pattern_points()
    survive = np.ones(7, bool)
    survive[2] = False  # Zemax stops point 2, RayCrafter's pattern has it
    ours = theirs.copy()
    ours[2] += [1.0, 1.0, 0.0, 0.0]  # a mismatch that must not be scored: Zemax has no ray there

    found = image_rays.pair_ray_differences(spot_of(ours), theirs, survive, rings=1)

    assert found["paired"] and found["compared"] == 6
    assert found["stopped"]["differ"] == 1  # stopped in one program only
    assert found["position_worst_mm"] < 1e-12


def test_rays_are_not_paired_where_raycrafter_has_fitted_its_pattern_to_an_opening():
    theirs = pattern_points()
    refitted = spot_of(theirs[:5], pattern_rays_through=3)

    found = image_rays.pair_ray_differences(refitted, theirs, np.ones(7, bool), rings=1)

    assert found["paired"] is False
    assert "compared" not in found


def test_a_field_where_no_ray_gets_through_in_both_has_nothing_to_score():
    theirs = pattern_points()
    found = image_rays.pair_ray_differences(
        spot_of(theirs[:0].reshape(0, 4), pattern_rays_through=0, x=np.empty(0)),
        theirs,
        np.zeros(7, bool),
        rings=1,
    )
    assert found["paired"] and found["compared"] == 0
    assert "position_worst_mm" not in found


def ray_table(path, fields):
    """Write a ``rays_at_image.csv`` of ``{field: rays}``, each ray ``(px, py, X, Y, L, M)``."""
    columns = "field,px,py,X,Y,Z,L,M,N,opd,ErrorCode,vignetteCode".split(",")
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for field, rays in fields.items():
            for px, py, x, y, light_x, light_y in rays:
                n = math.sqrt(1 - light_x**2 - light_y**2)
                writer.writerow([field, px, py, x, y, 0, light_x, light_y, n, 0, 0, 0])


DESCRIPTION = {
    "afocal_image_space": False,
    "surfaces": [
        {"index": 1.0, "material": "", "radius_mm": 0.0},
        {"index": 1.0, "material": "", "radius_mm": 0.0},
    ],
}


def test_zemaxs_slopes_are_turned_after_an_odd_number_of_mirrors():
    traced = {
        "X": np.array([1.0]),
        "Y": np.array([2.0]),
        "Z": np.array([0.0]),
        "L": np.array([0.03]),
        "M": np.array([-0.04]),
        "N": np.array([math.sqrt(1 - 0.03**2 - 0.04**2)]),
    }
    plain = raycrafter_rays_focus.zemax_rays_at_image(traced, DESCRIPTION)
    one_mirror = DESCRIPTION | {
        "surfaces": [
            {**DESCRIPTION["surfaces"][0], "material": "MIRROR"},
            DESCRIPTION["surfaces"][1],
        ]
    }
    folded = raycrafter_rays_focus.zemax_rays_at_image(traced, one_mirror)

    assert plain[0, :2].tolist() == [1.0, 2.0]
    assert math.isclose(plain[0, 2], 0.03 / traced["N"][0])
    assert np.allclose(folded[0, 2:], -plain[0, 2:]) and np.allclose(folded[0, :2], plain[0, :2])


def test_an_afocal_image_in_another_medium_is_not_paired():
    description = DESCRIPTION | {
        "afocal_image_space": True,
        "surfaces": [
            {"index": 1.0, "material": "", "radius_mm": 0.0},
            {"index": 1.5, "material": "", "radius_mm": 0.0},
            {"index": 1.0, "material": "", "radius_mm": 0.0},
        ],
    }
    found = raycrafter_rays_focus.rays_one_by_one(None, {}, description, rings=1)
    assert found["paired"] is False and "afocal" in found["reason"]


def curve_file(path, name, offsets, microns):
    """A ``rms_spot_vs_focus_curves.csv`` with one curve."""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["plot", "description", "curve", "x_label", "x", "y"])
        for offset, value in zip(offsets, microns):
            writer.writerow([0, "Focus units are in Millimeters.", name, "Focus", offset, value])


def bench_with_range(offsets, reason=""):
    return SimpleNamespace(
        through_focus=lambda index: SimpleNamespace(
            offsets=np.asarray(offsets, dtype=float), unavailable_reason=reason
        )
    )


def test_the_focus_curve_is_taken_where_both_ranges_overlap(tmp_path, monkeypatch):
    path = tmp_path / "rms_spot_vs_focus_curves.csv"
    curve_file(path, "Field  1", [-1.0, -0.5, 0.0, 0.5, 1.0], [30, 20, 10, 20, 30])
    # RayCrafter's own curve at the offsets it is asked for: 1 % high
    monkeypatch.setattr(
        image_rays,
        "rms_spot_at_offsets",
        lambda bench, index, at: 1.01 * (10 + 20 * np.abs(at)) / 1000,
    )

    found = image_rays.through_focus_against_curve(
        bench_with_range([-0.6, 0.6]), 0, path, "Field  1"
    )

    assert found["offset_mm"] == [-0.5, 0.0, 0.5]  # Zemax's own, inside RayCrafter's range
    assert found["zemax_mm"] == [0.02, 0.01, 0.02]
    assert np.allclose(found["raycrafter_mm"], [0.0202, 0.0101, 0.0202])


def test_a_focus_curve_runs_along_the_light_after_an_odd_number_of_mirrors(tmp_path, monkeypatch):
    path = tmp_path / "rms_spot_vs_focus_curves.csv"
    curve_file(path, "Field  1", [-0.4, 0.0, 0.2], [3, 1, 2])
    monkeypatch.setattr(image_rays, "rms_spot_at_offsets", lambda bench, index, at: at * 0)

    found = image_rays.through_focus_against_curve(
        bench_with_range([-1, 1]), 0, path, "Field  1", parity=-1
    )

    assert found["offset_mm"] == [-0.2, 0.0, 0.4]
    assert found["zemax_mm"] == [0.002, 0.001, 0.003]


def test_a_focus_curve_raycrafter_does_not_give_is_declined_with_its_reason(tmp_path):
    path = tmp_path / "rms_spot_vs_focus_curves.csv"
    curve_file(path, "Field  1", [0.0], [1])
    found = image_rays.through_focus_against_curve(
        bench_with_range([], "no spot"), 0, path, "Field  1"
    )
    assert found == {"declined": "no spot"}


def test_no_focus_curve_is_read_where_zemax_saved_none_for_the_field(tmp_path):
    assert raycrafter_rays_focus.through_focus_of_field(None, 0, 1.0, tmp_path, DESCRIPTION) is None
    curve_file(tmp_path / "rms_spot_vs_focus_curves.csv", "Field  2", [0.0], [1])
    assert raycrafter_rays_focus.through_focus_of_field(None, 0, 1.0, tmp_path, DESCRIPTION) is None


def test_another_wavelength_is_compared_only_at_the_fields_raycrafter_has_there(tmp_path):
    ring = [(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)] + [
        (math.cos(a), math.sin(a), 0.1 * math.cos(a), 0.1 * math.sin(a), 0.01 * math.cos(a), 0.0)
        for a in np.linspace(0, 2 * np.pi, 7)[:6]
    ]
    path = tmp_path / "rays_at_image_wavelength_3.csv"
    ray_table(path, {1.0: ring, 2.0: ring})
    on_axis_only = SimpleNamespace(
        fields=[SimpleNamespace(angle_deg=0.0, wavelength_nm=900.0)],
    )
    # RayCrafter's rays are Zemax's, so each pair agrees to rounding
    traced = raycrafter_rays_focus.zemax_rays_at_image(
        {name: np.array([row[i] for row in ring]) for name, i in zip("XYLM", (2, 3, 4, 5))}
        | {"Z": np.zeros(7), "N": np.sqrt(1 - np.array([r[4] ** 2 + r[5] ** 2 for r in ring]))},
        DESCRIPTION,
    )
    spot = spot_of(traced)
    numbers = [
        {"field": 1.0, "field_y_deg": 0.0},
        {"field": 2.0, "field_y_deg": 5.0},
    ]

    found = compare_raycrafter.other_wavelength_rays(
        on_axis_only,
        [spot],
        path,
        DESCRIPTION,
        numbers,
        np.array([0.0, 5.0]),
        900.0,
        ("deg", 1e-6, 1),
    )

    assert [entry["field"] for entry in found] == [0.0]  # no beam at 5 deg and 900 nm
    assert found[0]["paired"] and found[0]["compared"] == 7
    assert found[0]["position_worst_mm"] < 1e-12


# ------------------------------------------------------------------------------ rows ---
def pair(field, position_mm=1e-7, slope=1e-9, compared=331, paired=True):
    """One field's ``rays_by_ray``."""
    found = {"field": field, "paired": paired, "stopped": {}}
    if compared:
        found |= {"compared": compared, "position_worst_mm": position_mm, "slope_worst": slope}
    return found


def test_the_ray_rows_score_every_field_and_wavelength_and_name_them():
    sweep = {
        "field_unit": "deg",
        "fields": [{"rays_by_ray": pair(0.0)}, {"rays_by_ray": pair(5.0, position_mm=4e-4)}],
        "other_wavelengths": [
            {"wavelength_um": 0.68, "rays_by_ray": [pair(0.0, slope=2e-6)]},
            {"wavelength_um": 1.0},
        ],
    }

    position, slope = zemax_run_ray_rows.ray_by_ray_rows(sweep)

    assert position["label"] == "Rays at the image, ray by ray: position"
    assert position["delta"] == 4e-4 and position["result"] == "partial"
    assert slope["delta"] == 2e-6 and slope["result"] == "partial"  # the other wavelength's
    assert "993 rays at 0 and 5 deg" in position["note"]  # every wavelength's
    assert "0.68 µm at 0 deg" in position["note"]


def test_the_ray_rows_use_the_rays_tolerances(monkeypatch):
    sweep = {"fields": [{"rays_by_ray": pair(0.0, position_mm=1e-4, slope=1e-9)}]}
    with tolerances.overridden(tolerances.SURROGATE):
        position, slope = zemax_run_ray_rows.ray_by_ray_rows(sweep)
    assert position["result"] == "match" and slope["result"] == "match"
    position, _ = zemax_run_ray_rows.ray_by_ray_rows(sweep)  # the shared limits
    assert position["result"] == "partial"


def test_fields_whose_rays_do_not_pair_are_named_in_a_row_without_a_verdict():
    sweep = {
        "field_unit": "deg",
        "fields": [
            {"rays_by_ray": pair(0.0)},
            {"rays_by_ray": pair(9.0, compared=0, paired=False)},
        ],
    }

    position, slope, unpaired = zemax_run_ray_rows.ray_by_ray_rows(sweep)

    assert unpaired["result"] is None and "9 deg" in unpaired["note"]
    assert position["result"] == "match"


def test_no_ray_row_where_zemax_saved_no_rays():
    assert zemax_run_ray_rows.ray_by_ray_rows({"fields": [{}], "other_wavelengths": []}) == []


def focus_curve(error=0.0):
    zemax_mm = [0.04, 0.02, 0.01, 0.02, 0.04]
    return {
        "offset_mm": [-1, -0.5, 0, 0.5, 1],
        "zemax_mm": zemax_mm,
        "raycrafter_mm": [value + error for value in zemax_mm],
    }


def test_the_focus_row_is_a_percentage_of_the_largest_spot_and_names_its_fields():
    sweep = {
        "fields": [
            {"through_focus": focus_curve()},
            {"through_focus": focus_curve(error=0.002)},  # 5 % of the largest, 0.04 mm
        ]
    }

    (row,) = zemax_run_ray_rows.focus_rows(sweep)

    assert row["label"] == "RMS spot against focus, every field"
    assert math.isclose(row["delta"], 5.0) and row["result"] == "partial"


def test_the_focus_row_leaves_out_fields_where_zemax_stops_rays():
    sweep = {
        "fields": [
            {"through_focus": focus_curve()},
            {"with_apertures": {}},  # no curve: Zemax's operand counts the stopped rays
        ]
    }

    (row,) = zemax_run_ray_rows.focus_rows(sweep)

    assert row["label"] == "RMS spot against focus, fields with no ray stopped"
    assert row["result"] == "match"


def test_a_focus_curve_raycrafter_declines_is_a_failing_row_with_its_reason():
    sweep = {"fields": [{"through_focus": {"declined": "beam too slow"}}]}

    (row,) = zemax_run_ray_rows.focus_rows(sweep)

    assert row["result"] == "fail" and row["note"] == "beam too slow"


def test_there_is_no_focus_row_where_zemax_saved_no_curve():
    assert zemax_run_ray_rows.focus_rows({"fields": [{}, {}]}) == []


# ---------------------------------------------------- edge cases (review of PR #181) ---
def test_a_grid_that_is_not_the_pattern_keeps_raycrafters_count_and_says_why():
    found = image_rays.pair_ray_differences(
        spot_of(pattern_points()), pattern_points()[:6], np.ones(6, bool), rings=1
    )
    assert found["paired"] is False
    assert found["stopped"] == {"raycrafter": 0}  # the RayCrafter page reads this key
    assert "not the 7 of the pattern" in found["reason"]


def test_rays_too_many_to_place_are_not_paired(monkeypatch):
    monkeypatch.setattr(image_rays, "MAX_PLACING", 10)  # 6 rays x 7 points is beyond it
    theirs = pattern_points()
    ours = np.delete(theirs, 3, axis=0)  # RayCrafter stops a point Zemax does not: a search
    spot = spot_of(ours, pattern_rays_through=6)

    found = image_rays.pair_ray_differences(spot, theirs, np.ones(7, bool), rings=1)

    assert found["paired"] is False and "too many rays" in found["reason"]


def test_a_focus_curve_outside_raycrafters_range_says_so(tmp_path):
    path = tmp_path / "rms_spot_vs_focus_curves.csv"
    curve_file(path, "Field  1", [0.02, 0.1, 0.2], [10, 20, 30])

    found = image_rays.through_focus_against_curve(
        bench_with_range([-0.01, 0.0, 0.01]), 0, path, "Field  1"
    )

    assert "no_overlap" in found and "zemax_mm" not in found


def test_a_focus_curve_outside_the_range_is_a_row_without_a_verdict():
    sweep = {"fields": [{"through_focus": focus_curve()}, {"through_focus": {"no_overlap": "x"}}]}
    scored, outside = zemax_run_ray_rows.focus_rows(sweep)
    assert scored["result"] == "match" and outside["result"] is None


def test_another_wavelength_scored_with_no_primary_field_still_gets_its_rows():
    sweep = {
        "field_unit": "deg",
        "fields": [{"rays_by_ray": pair(5.0, compared=0, paired=False)}],
        "other_wavelengths": [
            {"wavelength_um": 0.91, "rays_by_ray": [pair(0.0, position_mm=5e-3)]}
        ],
    }

    position, _, unpaired = zemax_run_ray_rows.ray_by_ray_rows(sweep)

    assert position["result"] == "fail" and "0.91 µm at 0 deg" in position["note"]
    assert "5 deg" in unpaired["note"]


def test_another_wavelength_with_no_field_paired_is_named_without_a_crash():
    sweep = {
        "field_unit": "deg",
        "fields": [{"rays_by_ray": pair(0.0)}],
        "other_wavelengths": [
            {"wavelength_um": 0.93, "rays_by_ray": [pair(0.0, compared=0, paired=False)]},
            {"wavelength_um": 0.91, "rays_by_ray": []},
        ],
    }

    position, _, unpaired = zemax_run_ray_rows.ray_by_ray_rows(sweep)

    assert position["result"] == "match"
    assert "0.93 µm at 0 deg" in unpaired["note"]


def test_rays_not_paired_for_another_cause_give_that_cause_not_an_aperture():
    refused = pair(0.0, compared=0, paired=False) | {
        "reason": "afocal image space in another medium"
    }

    (row,) = zemax_run_ray_rows.ray_by_ray_rows({"fields": [{"rays_by_ray": refused}]})

    assert row["result"] is None
    assert "afocal image space" in row["note"] and "aperture" not in row["note"]


def test_the_obvious_placing_is_the_one_the_search_finds():
    from evaluation_tools.from_raycrafter import blocked_rays

    theirs = pattern_points()
    survive = np.ones(7, bool)
    survive[[2, 5]] = False  # both programs stop points 2 and 5
    ours = theirs[survive] + 1e-6
    pairs = [(point, point) for point in range(7)]

    obvious = blocked_rays.obvious_placing(7, ours, theirs, survive)

    assert (
        obvious == blocked_rays.place_survivors(pairs, 7, ours, theirs, survive) == [0, 1, 3, 4, 6]
    )
    assert blocked_rays.obvious_placing(7, theirs[:6], theirs, survive) is None  # needs a search


def test_many_rays_both_programs_stop_alike_are_paired_without_the_search(monkeypatch):
    monkeypatch.setattr(image_rays, "MAX_PLACING", 10)
    theirs = pattern_points()
    survive = np.ones(7, bool)
    survive[2] = False
    spot = spot_of(theirs[survive], pattern_rays_through=6, x=theirs[survive][:, 0])

    found = image_rays.pair_ray_differences(spot, theirs, survive, rings=1)

    assert found["paired"] and found["compared"] == 6
