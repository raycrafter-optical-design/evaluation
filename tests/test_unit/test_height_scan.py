"""RMS wavefront against object height from Zemax's field scan, where Zemax's RMSField cannot run
on the file (evaluation #294): compared as FTH100-1064's scan is, up to where rays are stopped."""

from __future__ import annotations

import math

from evaluation_tools.from_raycrafter.compare_zemax import rms_field_unavailable
from evaluation_tools.pages.raycrafter_image_rows import height_scan_row, wavefront_rows

NAN = math.nan


def scan() -> dict:
    """objective_olympus_lumplfln40xw's numbers, shortened: the first rays are stopped at 0.033
    mm, and Zemax's operand fails (0, read as NaN) from 0.231 mm."""
    return {
        "field_mm": [0.0, 0.0165, 0.033, 0.0495, 0.231],
        "field_deg": [0.0, 0.29, 0.57, 0.86, 4.0],
        "by_height": True,
        "first_angle_with_stopped_rays_deg": 0.4,
        "rms_wavefront_waves": {
            "zemax": [0.04789, 0.04725, NAN, NAN, NAN],
            "raycrafter": [0.04789, 0.04725, 0.04580, 0.04510, 0.14074],
            "zemax_operand_counts_stopped_rays": [0.04789, 0.04725, 0.04573, 0.04512, NAN],
        },
    }


def test_the_scan_is_scored_up_to_the_first_stopped_rays_and_the_rest_listed():
    row = height_scan_row(scan())
    assert row["label"] == "RMS wavefront against field"
    assert row["result"] == "match"
    assert "compared up to 0.0165 mm" in row["note"] and "evaluation #294" in row["note"]
    assert "2 points are not scored" in row["note"] and "from 0.231 mm it gives 0" in row["note"]
    assert "0.033 mm: 0.0457 against 0.0458 waves" in row["note"]


def test_a_scan_with_no_ray_stopped_does_not_say_that_rays_are_stopped():
    """partly_filled_stop_oap_disc: every ray gets through, and Zemax's RMS against field was not
    asked for; the note said that it aborts on the file and that rays are stopped from 0.5 mm."""
    whole = scan()
    whole["field_mm"], whole["field_deg"] = [0.0, 0.5], [0.0, 0.56]
    whole["rms_wavefront_waves"] = {"zemax": [0.0, 5.58], "raycrafter": [0.0, 5.69]}
    note = height_scan_row(whole)["note"]
    assert "up to 0.5 mm. Every height is scored" in note and "not asked for" in note
    assert "stopped" not in note and "evaluation #72" not in note


def test_a_difference_before_the_stopped_rays_is_not_hidden():
    wrong = scan()
    wrong["rms_wavefront_waves"]["raycrafter"][1] = 0.06
    assert height_scan_row(wrong)["result"] != "match"


def test_the_fields_are_still_compared_one_by_one_beside_the_scan():
    results = {
        "scan": scan(),
        "field_unit": "mm",
        "prescription": {},
        "fields": [
            {"field": 0.0, "rms_wavefront_waves": {"declined": "collimated"}, "strehl": {}},
        ],
    }
    labels = [row["label"] for row in wavefront_rows(results)]
    assert labels[:2] == ["RMS wavefront against field", "RMS wavefront, every field"]


def test_rmsfield_is_unavailable_where_its_step_failed_or_is_skipped():
    failed = {"failed_steps": ["as_exported/rms_wavefront_vs_field (RMSField)"], "settings": {}}
    skipped = {"failed_steps": [], "settings": {"sampling": {"skip": ["rms_wavefront_vs_field"]}}}
    ran = {"failed_steps": [], "settings": {"sampling": {}}}
    assert rms_field_unavailable(failed) and rms_field_unavailable(skipped)
    assert not rms_field_unavailable(ran)
