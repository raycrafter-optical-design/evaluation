"""Tests for the scoreboard: the landing page's counts, and the rows behind them, as text."""

from evaluation_tools.designs import BLACKBOX, FROM_RAYCRAFTER, FROM_ZEMAX
from evaluation_tools.pages.comparison import tally_counts, verdicts
from evaluation_tools.scoreboard import design_scores, report_text, totals


def zemax_entry() -> dict:
    """A made-in-Zemax design compared in both tools."""
    return {
        "dir_name": "lens_a",
        "kind": FROM_ZEMAX,
        "counts": {"match": 1, "partial": 0, "fail": 1},
        "rows": [
            {"label": "Focal length", "result": "match"},
            {"label": "RMS spot", "result": "fail"},
        ],
        "raycrafter_counts": {"match": 1, "partial": 1, "fail": 0},
        "raycrafter_rows": [
            {"label": "Focal length", "result": "match"},
            {"label": "RMS spot", "result": "partial"},
        ],
    }


def test_verdicts_keep_the_rows_that_tally_counts():
    rows = [
        {"label": "a", "result": "match", "raycrafter_result": "fail"},
        {"label": "b", "result": "partial"},
    ]
    assert verdicts(rows) == [
        {"label": "a", "result": "match"},
        {"label": "b", "result": "partial"},
    ]
    assert verdicts(rows, "raycrafter_result") == [{"label": "a", "result": "fail"}]
    counts = tally_counts(rows, "raycrafter_result")
    assert len(verdicts(rows, "raycrafter_result")) == sum(
        counts[status] for status in ("match", "partial", "fail", "unsure")
    )


def test_design_scores_list_only_the_rows_that_do_not_match():
    scores = design_scores(zemax_entry())
    assert scores["tools"]["optiland"]["rows"] == [{"label": "RMS spot", "result": "fail"}]
    assert scores["tools"]["raycrafter"]["rows"] == [{"label": "RMS spot", "result": "partial"}]


def test_a_design_zemax_has_not_been_run_on_has_no_tools():
    entry = {"dir_name": "bench_b", "kind": FROM_RAYCRAFTER, "design": {}}
    scores = design_scores(entry)
    assert scores["tools"] == {}
    assert "Zemax not run yet: bench_b" in report_text([scores])


def test_totals_sum_each_tool_over_designs():
    raycrafter_only = {
        "dir_name": "bench_c",
        "kind": FROM_RAYCRAFTER,
        "raycrafter_counts": {"match": 2, "partial": 0, "fail": 3},
        "raycrafter_rows": [],
    }
    all_scores = [design_scores(zemax_entry()), design_scores(raycrafter_only)]
    assert totals(all_scores, "raycrafter") == {
        "match": 3,
        "partial": 1,
        "fail": 3,
        "unsure": 0,
        "definition": 0,
        "another view": 0,
        "improvable": 0,
    }
    assert totals(all_scores, "optiland") == {
        "match": 1,
        "partial": 0,
        "fail": 1,
        "unsure": 0,
        "definition": 0,
        "another view": 0,
        "improvable": 0,
    }


def test_report_lists_optiland_rows_only_when_asked():
    all_scores = [design_scores(zemax_entry())]
    assert "Optiland: rows that do not match" not in report_text(all_scores)
    assert "fail     lens_a: RMS spot" in report_text(all_scores, list_optiland=True)


def test_a_black_box_surrogate_is_not_counted_as_optiland():
    surrogate = {
        "dir_name": "box_d",
        "kind": BLACKBOX,
        "counts": {"match": 5, "partial": 1, "fail": 1},
        "rows": [{"label": "Import of the vendor's file as authored", "result": "fail"}],
    }
    all_scores = [design_scores(zemax_entry()), design_scores(surrogate)]
    assert totals(all_scores, "optiland")["match"] == 1
    assert totals(all_scores, "optiland")["fail"] == 1
    assert totals(all_scores, "surrogate")["match"] == 5
    assert totals(all_scores, "surrogate")["fail"] == 1
    text = report_text(all_scores, list_optiland=True)
    assert "Surrogate m/p/f" in text
    assert "fail     box_d: Import of the vendor's file as authored" in text
