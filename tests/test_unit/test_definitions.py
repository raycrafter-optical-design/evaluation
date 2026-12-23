"""Rows a tool defines differently from Zemax are shown and not counted, but only where the same
quantity is scored like for like (evaluation #225)."""

import json
import math

import pytest

from evaluation_tools.pages import definitions, tolerances
from evaluation_tools.pages.comparison import drilldown_html, tally_counts
from evaluation_tools.pages.rows import failed, row
from evaluation_tools.pages.zemax_run_page import verdict_table_of

OWN = "RMS spot against field, RmsSpotSizeVsField as it comes"
FROM_RAYS = "RMS spot against field, from Optiland's rays"


def spot(label, difference=50.0, note="A different meaning: about the chief ray"):
    return row(label, difference, tolerances.RMS_SPOT, note)


def results(rows):
    return [entry["result"] for entry in definitions.optiland_definitions(rows)]


def test_an_own_analysis_is_set_aside_beside_its_scored_partner():
    assert results([spot(FROM_RAYS, 0.0), spot(OWN)]) == ["match", "definition"]


def test_it_is_set_aside_when_it_matches_too():
    assert results([spot(FROM_RAYS, 0.0), spot(OWN, 0.0)]) == ["match", "definition"]


@pytest.mark.parametrize(
    "rows",
    [
        [spot(OWN)],  # nothing scores the quantity like for like
        [spot(FROM_RAYS, 0.0), spot(OWN, note="")],  # no reason given
        [spot(FROM_RAYS, 0.0), spot(OWN, note="The beam is dropped (issue 46)")],  # a fault
        [spot(FROM_RAYS, 0.0), spot(OWN, math.nan)],  # no number
        [spot(FROM_RAYS, 0.0), failed(OWN, "refused", "an error")],
    ],
)
def test_it_still_fails_without_a_partner_a_reason_or_a_number(rows):
    assert results(rows)[-1] == "fail"


def test_beside_a_failing_partner_it_is_another_view_not_counted():
    # The error is counted once, in the like-for-like row (evaluation #225, WP5).
    rows = definitions.optiland_definitions([spot(FROM_RAYS), spot(OWN)])
    assert rows[1]["result"] == "another view"
    assert rows[1]["note"].startswith("Another view of the row")
    assert NOT_ALL_TEXT not in rows[1]["note"]


NOT_ALL_TEXT = definitions.NOT_ALL.strip()


def test_an_analysis_with_zemaxs_meaning_stays_scored():
    label = "Field curvature, FieldCurvature as it comes"
    assert results([spot("Field curvature, from Optiland's rays", 0.0), spot(label)])[1] == "fail"


def test_it_is_counted_apart_and_stays_in_sight():
    rows = definitions.optiland_definitions([spot(FROM_RAYS, 0.0), spot(OWN)])
    counts = tally_counts(rows)
    assert (counts["match"], counts["fail"], counts["definition"]) == (1, 0, 1)
    assert counts["improvable"] == 0
    visible = drilldown_html(verdict_table_of, rows).split("<details")[0]
    assert "RmsSpotSizeVsField" in visible and "Not scored" in visible


# ------------------------------------------------------------- an off-axis parabola's focal length
def zemax_output(folder, chief_y_mm, field_y_deg=1.0):
    folder.joinpath("fields.csv").write_text(
        f"field,field_y_deg,chief_y_mm\n1,0.0,0.0\n2,{field_y_deg},{chief_y_mm}\n",
        encoding="utf-8",
    )
    text = json.dumps({"afocal_image_space": False})
    folder.joinpath("system.json").write_text(text, encoding="utf-8")
    return folder


def focal_length_result(folder, raycrafter=50.8, zemax=25.4, f_numbers=(2.2222, 1.1111)):
    first = {
        "effective_focal_length_mm": {"raycrafter": raycrafter, "zemax": zemax},
        "f_number": {"raycrafter": f_numbers[0], "zemax": f_numbers[1]},
    }
    rows = [row("Focal length and f-number", 100.0, tolerances.FIRST_ORDER)]
    return definitions.raycrafter_definitions(rows, first, folder)[0]["result"]


def test_the_reflected_focal_length_is_set_aside_where_zemaxs_rays_show_it(tmp_path):
    height_mm = 50.8 * math.tan(math.radians(1))
    assert focal_length_result(zemax_output(tmp_path, height_mm)) == "definition"


def test_a_focal_length_zemaxs_rays_do_not_support_still_fails(tmp_path):
    height_mm = 25.4 * math.tan(math.radians(1))  # Zemax's number is the right one
    assert focal_length_result(zemax_output(tmp_path, height_mm)) == "fail"


def test_an_f_number_wrong_by_another_factor_still_fails(tmp_path):
    height_mm = 50.8 * math.tan(math.radians(1))
    folder = zemax_output(tmp_path, height_mm)
    assert focal_length_result(folder, f_numbers=(3.3, 1.1111)) == "fail"


def test_a_field_on_the_axis_alone_shows_nothing(tmp_path):
    assert focal_length_result(zemax_output(tmp_path, 0.0, field_y_deg=0.0)) == "fail"
