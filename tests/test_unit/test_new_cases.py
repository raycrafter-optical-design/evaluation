"""Tests for ignored surfaces, image-height fields and what else only some designs have."""

import math

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.export_zmx import only_expected
from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.from_zemax.compare_raycrafter import carried_fan, shared_pupil_fan
from evaluation_tools.from_zemax.zemax_text import drop_ignored_surfaces
from evaluation_tools.pages import zemax_run_cases
from evaluation_tools.pages.rows import first_order_row

TEXT = "HEAD\nSURF 0\n  DISZ 1\nSURF 1\n  DISZ 4\nSURF 2\n  DISZ 2\nTOL TOFF\n"


def test_an_ignored_surface_goes_with_its_thickness_and_the_rest_are_renumbered():
    assert (
        drop_ignored_surfaces(TEXT, [1]) == "HEAD\nSURF 0\n  DISZ 1\nSURF 1\n  DISZ 2\nTOL TOFF\n"
    )
    assert drop_ignored_surfaces(TEXT, []) == TEXT


def test_traced_surfaces_leave_out_coordinate_breaks_and_ignored_ones():
    surfaces = [
        {"surface": 0, "type": "Standard"},  # an older run, with no "ignored"
        {"surface": 1, "type": "Coordinate Break", "ignored": "False"},
        {"surface": 2, "type": "Standard", "ignored": "True"},
        {"surface": 3, "type": "Standard", "ignored": "False"},
    ]
    kept = zemax_reference.traced_surfaces({"surfaces": surfaces})
    assert [surface["surface"] for surface in kept] == [0, 3]


def test_fields_may_be_heights():
    rows = [{"field_y_mm": 0.0}, {"field_y_mm": 5.0}]
    assert zemax_reference.field_unit(rows) == "mm"
    assert zemax_reference.field_values(rows).tolist() == [0.0, 5.0]


def test_ray_fans_are_compared_only_where_both_have_a_point():
    pupil = np.linspace(-1, 1, 11)  # step 0.2
    ours, theirs = shared_pupil_fan(
        np.linspace(-1, 1, 5), np.linspace(-1, 1, 5) ** 3, pupil, 1000 * pupil**3
    )
    # -1, 0 and 1 are shared; -0.5 and 0.5 would be wrong if interpolated on this cubic
    assert len(ours) == 3
    np.testing.assert_allclose(ours, theirs, atol=1e-15)


def test_a_fan_is_carried_on_along_the_rays():
    rays = {
        "px": np.array([0.0, 0.5, -0.5, 0.0]),
        "py": np.array([0.0, 0.0, 0.0, 0.5]),
        "X": np.array([0.0, 1.0, -1.0, 0.0]),
        "L": np.array([0.0, 0.6, -0.6, 0.0]),
        "N": np.array([1.0, 0.8, 0.8, 1.0]),
    }
    pupil, position = carried_fan(rays, field=0.0, beyond_mm=4.0)
    assert pupil.tolist() == [-0.5, 0.5]
    np.testing.assert_allclose(position, [-4.0, 4.0])
    with pytest.raises(NotImplementedError):
        carried_fan(rays, field=1.0, beyond_mm=4.0)


def test_only_a_pupil_at_infinity_or_at_the_image_in_both_is_set_aside():
    check = zemax_run_cases.nothing_to_compare
    assert check("exit_pupil_position_mm", 1e10, -math.inf)
    assert check("exit_pupil_position_mm", -1.2e-5, 0.0)
    assert check("exit_pupil_position_mm", 1e10, 500.0) is None
    assert check("exit_pupil_position_mm", -1.2e-5, 3.0) is None
    assert check("effective_focal_length_mm", 50.0, math.inf) is None
    assert check("effective_focal_length_mm", 1e-5, 0.0) is None


@pytest.mark.parametrize(
    ("ours", "theirs", "result"),
    [(math.inf, 1e10, "match"), (500.0, 1e10, "fail"), (math.inf, 50.0, "fail")],
)
def test_a_focal_length_infinite_in_both_matches_and_in_one_only_fails(ours, theirs, result):
    pairs = {"effective_focal_length_mm": ([ours], [theirs])}
    assert first_order_row("Focal length", pairs)["result"] == result
    # The f-number beside it is compared as before.
    pairs["f_number"] = ([5.0], [6.0])
    assert first_order_row("Focal length and f-number", pairs)["result"] == "fail"


def test_a_note_for_a_row_that_does_not_exist_is_an_error():
    rows = [{"label": "Rays", "note": "first"}]
    assert zemax_run_cases.with_notes(rows, {"Rays": "second"})[0]["note"] == "first. second"
    with pytest.raises(ValueError, match="Rais"):
        zemax_run_cases.with_notes(rows, {"Rais": "typo"})


def test_only_field_colours_may_be_left_out_of_an_export_without_a_warning():
    start = "A ZMX file cannot hold all of this design. Not stored in it:\n"
    assert only_expected(start + "  - the fields' colours\nSave a project file.")
    assert not only_expected(start + "  - the fields' colours\n  - the fields' offsets\n")
    assert not only_expected("Something else entirely")


def test_what_a_design_expects_the_export_to_leave_out_is_not_passed_on():
    message = "Not stored in it:\n  - a model glass's dispersion\nSave a project file."
    assert not only_expected(message)
    assert only_expected(message, ["- a model glass's dispersion"])
