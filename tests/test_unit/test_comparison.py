"""Unit tests for the verdict logic and HTML generation, using small synthetic data."""

import math

import pytest

from evaluation_tools.pages.comparison import (
    classify,
    evaluate_rows,
    resolve,
    score,
    tally_counts,
    verdict_rows_html,
)


def test_resolve_indexes_lists_and_dotted_keys():
    documents = {"a.json": {"strehl": {"1.1": [0.8, 0.5, 0.1]}}}
    assert resolve("a.json:strehl/1.1/0", documents) == 0.8
    assert resolve("a.json:strehl/1.1/-1", documents) == 0.1


def test_classify_absolute_difference():
    row = {"mode": "abs", "tol": 0.001, "partial_tol": 0.1}
    assert classify([1.0], [1.0005], row)[0] == "match"
    assert classify([1.0], [1.05], row)[0] == "partial"
    assert classify([1.0], [1.5], row)[0] == "fail"


def test_classify_ratio_is_symmetric():
    row = {"mode": "ratio", "tol": 0.1, "partial_tol": 5}
    assert classify([1.0], [1.05], row)[0] == "match"
    assert classify([1.0], [3.0], row)[0] == "partial"
    assert classify([3.0], [1.0], row)[0] == "partial"
    assert classify([0.01], [10.0], row)[0] == "fail"


def test_worst_value_decides_when_several_wavelengths():
    row = {"mode": "abs", "tol": 0.01, "partial_tol": 0.2}
    status, worst = classify([1.0, 1.0, 1.0], [1.0, 1.0, 0.85], row)
    assert status == "partial"
    assert abs(worst - 0.15) < 1e-12


def test_rows_with_manual_status_and_tally():
    comparison = {
        "rows": [
            {"label": "layout", "status": "match"},
            {
                "label": "x",
                "zemax": [1.0],
                "optiland": ["r.json:x/0"],
                "mode": "abs",
                "tol": 0.01,
                "partial_tol": 0.1,
                "decimals": 2,
            },
        ]
    }
    rows = evaluate_rows(comparison, {"r.json": {"x": [2.0]}})
    assert [r["result"] for r in rows] == ["match", "fail"]
    assert tally_counts(rows) == {
        "match": 1,
        "partial": 0,
        "fail": 1,
        "unsure": 0,
        "definition": 0,
        "another view": 0,
        "improvable": 1,
    }
    assert "chip bad" in verdict_rows_html(rows)


def test_small_ratio_differences_are_shown_as_percent():
    row = {
        "id": "x",
        "label": "x",
        "zemax": [10.0],
        "optiland": ["r.json:v/0"],
        "mode": "ratio",
        "tol": 0.005,
        "partial_tol": 1.05,
        "decimals": 3,
    }
    rows = evaluate_rows({"rows": [row]}, {"r.json": {"v": [10.014]}})
    assert rows[0]["difference_text"] == "0.14%"
    assert rows[0]["result"] == "match"


RATIO_ROW = {"mode": "ratio", "tol": 0.01, "partial_tol": 1.5, "decimals": 3}
ABS_ROW = {"mode": "abs", "tol": 0.01, "partial_tol": 0.1, "decimals": 3}


def test_a_ratio_with_the_wrong_sign_fails():
    # Before, -1/1 gave max(-1, -1) = -1, below 1 + tol: a match.
    status, worst = classify([1.0], [-1.0], RATIO_ROW)
    assert status == "fail" and math.isinf(worst)
    assert score([1.0], [-1.0], RATIO_ROW)[2] == "sign differs"


def test_a_tool_value_that_is_not_a_number_fails_wherever_it_is():
    for row in (RATIO_ROW, ABS_ROW):
        assert classify([1.0, 1.0], [1.0, math.nan], row)[0] == "fail"
        assert classify([1.0, 1.0], [math.nan, 1.0], row)[0] == "fail"
    assert score([1.0], [math.nan], ABS_ROW)[2] == "no number"


def test_a_row_with_more_zemax_values_than_tool_values_is_refused():
    with pytest.raises(ValueError):
        classify([1.0, 2.0], [1.0], ABS_ROW)


def test_a_whole_difference_has_no_trailing_point():
    assert score([0.0], [1.0], ABS_ROW)[2] == "1"
