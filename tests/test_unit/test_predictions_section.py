"""The table of predicted numbers beside Zemax's on the page of an instrument."""

from __future__ import annotations

import json

from evaluation_tools.from_raycrafter import instrument_check
from evaluation_tools.pages import predictions_section


def write_check(design_dir, zemax):
    """A predictions_check.json with one Strehl ratio, predicted 0.95, limit 0.01."""
    path = design_dir / predictions_section.CHECKED
    path.parent.mkdir(parents=True)
    entry = {"what": "Strehl ratio", "unit": "", "predicted": 0.95, "zemax": zemax, "limit": 0.01}
    path.write_text(json.dumps({"numbers": [entry]}))


def test_the_page_reads_the_file_the_check_writes():
    assert predictions_section.CHECKED == instrument_check.CHECKED


def test_a_number_outside_its_limit_is_said_to_be(tmp_path):
    write_check(tmp_path, 0.93)
    text = predictions_section.predictions_html(tmp_path)
    assert "0.9500" in text and "0.9300" in text and "<b>outside</b>" in text


def test_a_number_inside_its_limit_and_a_design_without_predictions(tmp_path):
    assert predictions_section.predictions_html(tmp_path) == ""
    write_check(tmp_path, 0.945)
    text = predictions_section.predictions_html(tmp_path)
    assert "inside" in text and "outside" not in text


def test_a_moved_mirror_and_the_mirror_at_rest_are_a_pair():
    pair = ("remote_focusing_matched_pair", "remote_focusing_matched_pair_moved_0p10mm")
    assert instrument_check.with_its_pair(pair[0]) == pair
    assert instrument_check.with_its_pair(pair[1]) == pair
    assert instrument_check.with_its_pair("twinkle") is None


def test_an_index_is_shown_finely_enough_for_its_limit():
    entry = {"unit": "", "predicted": 1.3266788643, "zemax": 1.3266790113, "limit": 1e-6}
    assert predictions_section.number_text(entry, "predicted") == "1.3266789"
    assert predictions_section.number_text(entry, "zemax") == "1.3266790"


def test_what_is_left_unexplained_of_the_strehl_ratios_is_said(tmp_path):
    """The verdict table has no Strehl ratio of the other scan positions or out of focus."""
    write_check(tmp_path, 0.945)
    assert "not\n  known" not in predictions_section.predictions_html(tmp_path)
    scan = {"zemax": 0.4286, "raycrafter": 0.4220, "raycrafter_summed_as_zemax": 0.4263}
    focus = {"zemax": 0.5413, "raycrafter": 0.5383, "raycrafter_summed_as_zemax": 0.5388}
    path = tmp_path / predictions_section.CAUSES
    path.write_text(json.dumps({"strehl": scan, "strehl_through_focus": focus}))
    text = predictions_section.predictions_html(tmp_path)
    assert "by up to 0.0066, more than the 0.005 of a Match there" in text
    assert "up to 0.0025 is left" in text  # the largest of the two, not that of the worst position
    scan["raycrafter"] = 0.4246
    path.write_text(json.dumps({"strehl": scan, "strehl_through_focus": focus}))
    assert "of a Match" not in predictions_section.predictions_html(tmp_path)


def test_an_instrument_without_a_moving_mirror_shows_its_focus_too():
    focus = instrument_check.checked_numbers("twinkle")[0]
    assert focus["what"].startswith("Focus") and focus["unit"] == "µm"
    assert abs(focus["predicted"] - focus["zemax"]) < focus["limit"] == 0.2
