"""Tests for the verdict rows of a page's comparison with our own Zemax run."""

import math

from evaluation_tools.pages import zemax_run


def test_status_is_computed_from_the_tolerances():
    assert zemax_run.status_of(0.0, 0.1, 1.0) == "match"
    assert zemax_run.status_of(0.5, 0.1, 1.0) == "partial"
    assert zemax_run.status_of(2.0, 0.1, 1.0) == "fail"
    assert zemax_run.status_of(math.nan, 0.1, 1.0) == "fail"


def test_relative_ignores_signs_and_is_in_percent():
    assert abs(zemax_run.relative([-1.01], [1.0]) - 1.0) < 1e-9


def test_a_missing_run_gives_no_block(tmp_path):
    assert zemax_run.build(tmp_path) is None


def test_table_has_every_row_and_its_status():
    rows = [
        zemax_run.row("good <one>", 0.0, 0.1, 1.0, "mm"),
        zemax_run.row("bad", 5.0, 0.1, 1.0, "mm", "a note"),
    ]
    page = zemax_run.table_html(rows)
    assert "good &lt;one&gt;" in page and "a note" in page
    assert page.count("<tr><td>") == 2
    assert ">Match</span>" in page and ">Fail</span>" in page


def test_zemax_disagreeing_with_itself_is_not_used_to_score():
    agree = [{"zemax_rms_spot_operand_mm": 1.0, "zemax_rms_spot_own_rays_mm": 1.02}]
    disagree = [{"zemax_rms_spot_operand_mm": 1.0, "zemax_rms_spot_own_rays_mm": 1.4}]
    assert zemax_run.zemax_trusted(agree)[0]
    trusted, gap = zemax_run.zemax_trusted(disagree)
    assert not trusted and abs(gap - 0.4) < 1e-12


def test_relative_leaves_out_fields_with_no_light():
    assert abs(zemax_run.relative([1.1, math.nan], [1.0, 5.0]) - 10.0) < 1e-9


def test_a_glass_whose_data_differ_is_named():
    glasses = [
        {"glass": "N-BK7", "difference": 0.0},
        {"glass": "B270", "difference": -1.1e-4},
    ]
    assert zemax_run.glass_note(glasses).endswith("Optiland's data for B270 differ from Zemax's")
