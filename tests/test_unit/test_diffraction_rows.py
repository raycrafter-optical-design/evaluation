"""The MTF rows where Zemax's pupil mapping is uneven (evaluation #86), and the Strehl rows where
Zemax's Huygens PSF disagrees with its own wavefront map (evaluation #84)."""

from __future__ import annotations

import math

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.diffraction_rows import (
    mtf_row_by_field,
    strehl_explanation_html,
    strehl_is_inconsistent,
    strehl_rows,
)


def mtf_field(name: str, difference: float, residual: float) -> dict:
    return {"field": name, "difference": difference, "residual": residual}


def test_a_failing_mtf_field_with_an_uneven_pupil_mapping_is_partial_with_the_numbers():
    result = mtf_row_by_field(
        "MTF", [mtf_field("0 deg", 0.001, 0.012), mtf_field("1 deg", 0.060, 0.024)]
    )
    assert result["result"] == "partial"
    assert "1 deg" in result["note"] and "0.024" in result["note"] and "0.060" in result["note"]
    assert "Huygens MTF" in result["note"]


def test_an_mtf_difference_with_an_even_pupil_mapping_still_fails():
    result = mtf_row_by_field("MTF", [mtf_field("0 deg", 0.06, 0.004)])
    assert result["result"] == "fail"
    assert "Partial, not Fail" not in result["note"]


def test_the_threshold_is_fixed_not_a_tolerance_that_grows_with_the_departure():
    # fold_SMOD45 at 10 deg: a difference of 0.097 with a residual of 0.092 is not made a match
    # or hidden: it is Partial, with its number, and the row still shows the largest difference.
    result = mtf_row_by_field("MTF", [mtf_field("10 deg", 0.097, 0.092)])
    assert result["result"] == "partial"
    assert result["difference"] == "0.097"
    # just under the threshold, a difference that fails stays a fail whatever its size
    just_under = tolerances.PUPIL_MAPPING_UNEVEN * 0.99
    assert mtf_row_by_field("MTF", [mtf_field("a", 0.5, just_under)])["result"] == "fail"
    # and a larger residual never turns a match, or a Partial, into anything else
    assert mtf_row_by_field("MTF", [mtf_field("a", 0.001, 0.5)])["result"] == "match"


def test_an_mtf_field_without_a_number_or_a_residual_fails():
    assert mtf_row_by_field("MTF", [mtf_field("a", math.nan, 0.5)])["result"] == "fail"
    assert mtf_row_by_field("MTF", [{"field": "a", "difference": 0.5}])["result"] == "fail"


def strehl(
    zemax: float, raycrafter: float, exit_pupil: float, as_is: float, reverse: float
) -> dict:
    return {
        "zemax": zemax,
        "raycrafter": raycrafter,
        "exit_pupil_position_mm": exit_pupil,
        "grid_difference_as_is": as_is,
        "grid_difference_reversed": reverse,
        "zemax_wavefront_map_strehl": raycrafter + 0.001,
    }


def test_a_positive_exit_pupil_that_the_reversed_sphere_explains_is_not_comparable():
    fold = strehl(0.077, 0.090, 39.06, 0.035, 0.003)
    assert strehl_is_inconsistent(fold)
    # a negative position is Zemax right (fold_periscope): compared, as it is
    periscope = strehl(0.089, 0.090, -39.06, 0.003, 0.041)
    assert not strehl_is_inconsistent(periscope)
    # a positive position far away gives the same grid either way: nothing to tell, compared
    far = strehl(0.50, 0.50, 648.0, 0.002, 0.002)
    assert not strehl_is_inconsistent(far)
    # a positive position where neither sign reproduces the grid: not decided, compared
    unclear = strehl(0.50, 0.40, 76.0, 0.30, 0.20)
    assert not strehl_is_inconsistent(unclear)
    # no sign test made (a negative position, or no grid): compared
    assert not strehl_is_inconsistent({"zemax": 0.5, "raycrafter": 0.5})


def test_the_strehl_rows_split_the_comparable_fields_from_the_not_comparable_ones():
    fields = [
        strehl(0.991, 0.991, 39.06, 1e-5, 1e-5),  # on axis: both signs agree
        strehl(0.077, 0.090, 39.06, 0.035, 0.003),
    ]
    rows = strehl_rows(fields, ["0 deg", "2 deg"], "note", "the section below")
    verdict, unscored = rows
    assert verdict["label"] == "Strehl ratio, fields where Zemax's Huygens PSF is consistent"
    assert verdict["result"] == "match"
    assert unscored["result"] is None
    assert unscored["difference"] == "not comparable"
    assert "2 deg" in unscored["note"] and "0.077" in unscored["note"]
    assert "disagrees with its own wavefront map" in unscored["label"]


def test_every_field_is_compared_where_none_is_inconsistent():
    fields = [strehl(0.5, 0.51, -39.0, 0.001, 0.04)]
    (row,) = strehl_rows(fields, ["2 deg"], "note")
    assert row["label"] == "Strehl ratio, every field"
    assert row["result"] == "partial"  # 0.01 apart


def test_a_field_raycrafter_gives_no_strehl_ratio_for_fails_where_it_must_read_the_file():
    fields = [{"zemax": 0.5, "declined": "too aberrated"}]
    assert strehl_rows(fields, ["a"], "note") == []  # the caller reports it
    (row,) = strehl_rows(fields, ["a"], "note", declined_fails=True)
    assert row["result"] == "fail" and "too aberrated" in row["note"]


def test_the_explanation_shows_both_strehl_ratios_the_map_the_sign_test_and_the_twins():
    fold = strehl(0.077, 0.090, 39.06, 0.0353, 0.0033)
    fold["zemax_fft_psf_peak"] = 0.0906
    fold["same_wavefront_map_elsewhere"] = [
        {"design": "fold_periscope", "zemax_huygens": 0.089, "exit_pupil_position_mm": -39.06}
    ]
    on_axis = strehl(0.991, 0.991, 39.06, 1e-5, 1e-5)
    on_axis["zemax_fft_psf_peak"] = 0.9912
    text = strehl_explanation_html([on_axis, fold], ["0 deg", "2 deg"], "deg")
    for expected in ("0.077", "0.090", "0.091", "0.0906", "0.0353", "0.0033", "fold_periscope"):
        assert expected in text
    assert "disagrees with Zemax's own wavefront map" in text
    assert "0.9912" in text  # the scale of the FFT PSF, read off the on-axis field
    assert strehl_explanation_html([on_axis], ["0 deg"], "deg") == ""
