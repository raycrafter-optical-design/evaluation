"""Tests for the verdict rows of a page's comparison with our own Zemax run."""

import math

from evaluation_tools.pages import (
    rows,
    tolerances,
    zemax_run,
    zemax_run_cases,
    zemax_run_page,
    zemax_run_raycrafter,
)
from evaluation_tools.pages.tolerances import Tolerance

TENTH_AND_ONE = Tolerance(0.1, 1.0, "mm", "for the tests")


def test_status_is_computed_from_the_tolerances():
    assert rows.status_of(0.0, TENTH_AND_ONE) == "match"
    assert rows.status_of(0.5, TENTH_AND_ONE) == "partial"
    assert rows.status_of(2.0, TENTH_AND_ONE) == "fail"
    assert rows.status_of(math.nan, TENTH_AND_ONE) == "fail"
    assert rows.status_of(math.inf, TENTH_AND_ONE) == "fail"


def test_a_closed_table_holds_every_row_once_the_failures_first():
    table_rows = [
        rows.row("good", 0.0, TENTH_AND_ONE),
        rows.row("bad", 5.0, TENTH_AND_ONE),
    ]
    page = zemax_run_page.table_html(table_rows, "optiland", closed=True)
    assert page.startswith('  <details class="drilldown"><summary>Optiland\'s 2 rows')
    assert page.index('id="row-optiland-bad"') < page.index('id="row-optiland-good"')
    assert 'class="tally"' not in page  # the counts are above the side-by-side table


def test_a_missing_run_gives_no_block(tmp_path):
    assert zemax_run_page.build(tmp_path) is None


def test_table_has_every_row_and_its_status():
    table_rows = [
        rows.row("good <one>", 0.0, TENTH_AND_ONE),
        rows.row("bad", 5.0, TENTH_AND_ONE, "a note"),
    ]
    page = zemax_run_page.table_html(table_rows)
    assert "good &lt;one&gt;" in page and "a note" in page
    # The fail row is shown outside the drill-down; the drill-down holds the matching row: each
    # row once (#225, WP7), with the id the side-by-side table links to.
    visible, drill_down = page.split("<details", 1)
    assert "bad" in visible and "good" not in visible.split("Not matching")[1]
    assert drill_down.count('<tr id="row-raycrafter-good-one"><td>') == 1
    assert page.count('<tr id="row-raycrafter-') == 2
    # A Fail shows its severity (#225, WP4): 5 is five times S = 1, a Discrepancy
    assert ">Match</span>" in page and ">Discrepancy</span>" in page
    assert "S = 1 mm" in page and "Match within 0.1 mm" in page


def test_zemax_disagreeing_with_itself_is_not_used_to_score():
    agree = [{"zemax_rms_spot_operand_mm": 1.0, "zemax_rms_spot_own_rays_mm": 1.02}]
    disagree = [{"zemax_rms_spot_operand_mm": 1.0, "zemax_rms_spot_own_rays_mm": 1.4}]
    assert zemax_run.zemax_trusted(agree)[0]
    trusted, gap = zemax_run.zemax_trusted(disagree)
    assert not trusted and abs(gap - 0.4) < 1e-12


def test_a_glass_whose_data_differ_is_named():
    glasses = [
        {"glass": "N-BK7", "difference": 0.0},
        {"glass": "B270", "difference": -1.1e-4},
    ]
    assert zemax_run.glass_note(glasses).endswith("Optiland's data for B270 differ from Zemax's")


def test_one_field_without_a_number_fails_the_row_wherever_it_is():
    fields = [{"opd": 0.0001}, {"opd": math.nan}, {"opd": 0.0002}]
    worst = rows.largest_of(fields, "opd")
    assert math.isnan(worst)
    assert rows.row("OPD", worst, tolerances.OPD_PER_RAY)["result"] == "fail"


def test_fields_with_no_light_can_be_left_out_where_the_row_says_so():
    fields = [{"fan": 0.0001}, {"fan": math.nan}]
    assert rows.largest_of(fields, "fan", skip_missing=True) == 0.0001


def test_a_wavefront_scan_without_optilands_own_numbers_gives_one_row():
    systems = [
        {
            "scan": {
                "rms_wavefront_waves": {
                    "optiland_piston_and_tilt_removed": [0.01, 0.02],
                    "zemax": [0.01, 0.02],
                }
            }
        }
    ]
    rows = zemax_run.optiland_wavefront_rows(systems, [])
    assert [entry["result"] for entry in rows] == ["match"]


def test_a_galvo_scan_with_raycrafter_off_by_a_micrometre_is_partial():
    angles = [
        {
            "chief_distance_from_axis_mm": {"raycrafter": 1.001, "zemax": 1.0},
            "rms_spot_mm": {"raycrafter": 0.01, "zemax": 0.01},
            "rms_wavefront_waves": {"raycrafter": 0.05, "zemax": 0.05},
        }
    ]
    results = [entry["result"] for entry in zemax_run_raycrafter.galvo_rows(angles)]
    assert results == ["partial", "match", "match"]


def test_every_tolerance_has_a_reason_and_partial_is_no_stricter_than_match():
    named = [value for value in vars(tolerances).values() if isinstance(value, Tolerance)]
    assert len(named) > 10
    for tolerance in named:
        assert tolerance.reason
        assert tolerance.partial >= tolerance.match >= 0


def vignetting_for(raycrafter: float, low: float, high: float, aperture_mm: float | None = None):
    """The ``vignetting`` results of one angle (10 deg), as compare_raycrafter writes them."""
    return {
        "zemax_share_through": {
            "10.0": {
                "estimate": (low + high) / 2,
                "low": low,
                "high": high,
                "rays_through": 155,
                "rays_traced": 1261,
                "image_aperture_radius_mm": aperture_mm,
            }
        },
        "zemax_share_before_image_aperture": {"10.0": {"estimate": 0.2, "low": 0.18, "high": 0.22}},
        "raycrafter_share_at_zemax_angles": {"10.0": raycrafter},
    }


def test_a_share_of_light_through_inside_zemaxs_range_matches_whatever_the_counts():
    # evaluation #59: twinkle_collection at 10 deg. The range comes from Zemax's 20 rings.
    assert (
        zemax_run_raycrafter.vignetting_row(vignetting_for(0.19, 0.18, 0.22))["result"] == "match"
    )


def test_a_share_outside_zemaxs_range_fails_and_the_note_gives_both_ranges():
    found = zemax_run_raycrafter.vignetting_row(vignetting_for(0.195, 0.10, 0.16, aperture_mm=2.5))
    assert found["result"] == "fail"
    assert "19.5 %" in found["note"] and "10.0 to 16.0 %" in found["note"]
    assert "18.0 to 22.0 % before the image surface's aperture" in found["note"]
    assert "raycrafter #225" in found["note"]  # the image surface's aperture RayCrafter drops
    inside = zemax_run_raycrafter.vignetting_row(vignetting_for(0.19, 0.18, 0.22))
    assert "#225" not in inside["note"]  # no image-surface aperture in that file


def test_the_not_working_box_lists_every_failing_row_of_each_tool():
    from evaluation_tools.pages.not_working_box import box_html

    not_matching = {
        "Optiland": zemax_run_page.not_matching_rows(
            [
                {"label": "A <x>", "result": "fail", "difference": "3 waves", "note": ""},
                {"label": "G", "result": "fail", "difference": "fails", "note": "boom"},
                {"label": "B", "result": "match", "difference": "0", "note": ""},
            ]
        ),
        "RayCrafter": [],
    }
    box = box_html({}, not_matching)
    assert "Not working on this page" in box and "A &lt;x&gt;" in box and "3 waves" in box
    assert ">G</a>, gives no number (boom)" in box
    assert "differs by fails" not in box
    assert "B" not in box.split("<ul>")[1].split("</ul>")[0]
    assert box_html({}, {"Optiland": [], "RayCrafter": []}) == ""


def test_a_declined_psf_with_the_rms_given_is_compared_with_zemax_map_not_failed():
    sweep = {
        "field_unit": "deg",
        "psf_declined_rms_given": "No diffraction image: far from focus",
        "fields": [
            {"field_deg": 0.0, "rms_wavefront_map_waves": {"zemax": 303.0, "raycrafter": 310.0}},
            {"field_deg": 4.0, "rms_wavefront_map_waves": {"zemax": 409.0, "raycrafter": 377.0}},
            {"field_deg": 12.0},  # no map: Zemax's rays are all stopped
        ],
    }

    rows = zemax_run_cases.wavefront_map_rows(sweep)

    assert [verdict["label"] for verdict in rows] == [
        "RMS wavefront against Zemax's Wavefront Map, every field"
    ]
    assert rows[0]["result"] == "fail"  # 32 waves of 409 is beyond 1 %
    assert "0, 4 deg" in rows[0]["note"]
    assert zemax_run_cases.raycrafter_refusal_rows(sweep) == []


def test_no_map_row_where_the_psf_was_not_declined():
    assert zemax_run_cases.wavefront_map_rows({"field_unit": "deg", "fields": []}) == []


def test_the_not_working_box_of_a_generic_page_lists_rows_and_unmatched_causes():
    from evaluation_tools.pages.generic_page import not_working_html

    design = {
        "not_working": [{"what": "A cause.", "detail": "Details.", "cause": "Known.", "issue": ""}]
    }
    failing = {
        "RayCrafter": [
            {"label": "RMS spot against field", "what": "differs by 6 %", "result": "fail"}
        ]
    }

    page = not_working_html(design, failing)

    assert "RMS spot against field" in page and "differs by 6 %" in page
    # a hand-written entry that names no row is still shown, after the rows
    assert page.index("RMS spot against field") < page.index("A cause.")
    # no failing row: the hand-written text alone, not as "Not working"
    quiet = not_working_html(design, {"RayCrafter": []})
    assert "A cause." in quiet and "Not working on this page" not in quiet


def test_a_black_boxs_missing_seidel_sums_are_a_failing_row_with_raycrafters_words():
    message = "Seidel coefficients need real surfaces: this design has a black box"
    rows_found = zemax_run_cases.raycrafter_refusal_rows({"seidel_unavailable": message})

    assert [(row["label"], row["result"], row["note"]) for row in rows_found] == [
        ("Seidel coefficients", "fail", message)
    ]
    assert zemax_run_cases.raycrafter_refusal_rows({"seidel_unavailable": ""}) == []


def test_a_black_boxs_seidel_refusal_has_no_verdict_where_zemax_warns_its_table_is_invalid():
    message = "Seidel coefficients need real surfaces: this design has a black box"
    warning = "Surface 3 is an unsupported type and may invalidate the results."
    (found,) = zemax_run_cases.raycrafter_refusal_rows(
        {"seidel_unavailable": message, "zemax_seidel_warning": warning}
    )

    assert (found["result"], found["difference"]) == (None, "not comparable")
    assert message in found["note"] and warning in found["note"]


def test_rays_only_optiland_stops_are_a_row():
    # Zemax stops none; Optiland (0.7.0, a glass read as n 1.5) stops most: that must be scored.
    beams = [{"rays": 331, "blocked_zemax": 0, "blocked_optiland": 270, "blocked_differently": 270}]
    [stopped] = zemax_run.blocked_rays_rows(beams)

    assert stopped["result"] == "fail"
    assert "270 of 331" in stopped["note"]
    # Scored on every design, also where neither stops a ray (evaluation #225, WP5).
    [none] = zemax_run.blocked_rays_rows(
        [{**beams[0], "blocked_optiland": 0, "blocked_differently": 0}]
    )
    assert none["result"] == "match" and "0 of 331" in none["note"]
    assert zemax_run.blocked_rays_rows([]) == []


def test_an_mtf_missing_at_one_field_fails_and_says_why_first():
    # thorlabs_oap_MPD129-G01: on axis 0.0117 from Zemax (under the fail limit), none at 1 deg.
    # The Fail is the missing MTF, so the difference cell and the note name it, not the 0.0117.
    reason = "The aberrations at 550 nm are too large for a diffraction MTF: see the spot diagram"
    fields = [
        {"field_deg": 0.0, "mtf_worst_difference": {"tangential": 0.0117, "sagittal": 0.01}},
        {"field_deg": 1.0, "mtf_worst_difference": {"none": reason}},
    ]
    [mtf] = zemax_run_raycrafter.mtf_rows(fields, "mtf_worst_difference", "MTF plot", "")

    assert mtf["result"] == "fail"
    assert mtf["difference"] == "0.0117 at 0 deg; none at 1 deg"
    assert mtf["note"].startswith("RayCrafter gives no MTF at 1 deg")
    assert reason in mtf["note"]
    assert rows.failure_phrase(mtf["difference"]) == (
        "gives no number at 1 deg; differs by 0.0117 at 0 deg"
    )


def test_a_failure_phrase_without_missing_points_is_unchanged():
    assert rows.failure_phrase("0.4898") == "differs by 0.4898"
    assert rows.failure_phrase("none", "RayCrafter gives none") == (
        "gives no number (RayCrafter gives none)"
    )


def test_the_scale_column_shows_s_and_a_footnote_gives_the_share_of_zemax_rule() -> None:
    from evaluation_tools.pages import tolerances
    from evaluation_tools.pages.rows import row, tolerance_footnote

    entry = row(
        "RMS wavefront", 0.001, tolerances.Tolerance(1e-3, 1e-2, "waves", "", fail_fraction=0.01)
    )
    assert entry["tolerance"] == "S = 0.01 waves*"
    assert "1 % of Zemax's value if larger" in entry["tolerance_detail"]
    assert "* S is 1 % of Zemax's own value" in tolerance_footnote([entry])
    assert tolerance_footnote([{"tolerance": ""}]) == ""


def test_an_mtf_row_with_no_field_given_is_one_fail():
    # An old result (2 December) where RayCrafter gave no MTF at any field: one Fail, not a crash
    from evaluation_tools.pages.zemax_run_raycrafter import mtf_rows

    found = [{"field_deg": 0.0, "mtf_worst_difference": {"none": "No MTF here."}}]
    rows = mtf_rows(found, "mtf_worst_difference", "MTF plot (one wavelength)", "")
    assert [row["result"] for row in rows] == ["fail"]
