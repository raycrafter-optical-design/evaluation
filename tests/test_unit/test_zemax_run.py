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
