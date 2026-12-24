"""The MTF rows where Zemax's pupil mapping is uneven (evaluation #86), and the Strehl rows where
Zemax's Huygens PSF disagrees with its own wavefront map (evaluation #84)."""

from __future__ import annotations

import json
import math

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.diffraction_rows import (
    CUT_BEAM_TEST_DESIGN,
    cut_beam_test_text,
    mtf_row_by_field,
    mtf_rows_by_field,
    strehl_explanation_html,
    strehl_fails,
    strehl_is_inconsistent,
    strehl_rows,
)
from evaluation_tools.pages.raycrafter_image_rows import huygens_numbers, mtf_reference_entry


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


def test_an_uneven_pupil_mapping_does_not_soften_a_field_whose_strehl_ratio_fails_too():
    # fold_SMOD45 at 10 deg: MTF 0.097 off, residual 0.092, and the Strehl ratio 0.351 against
    # 0.308. The FFT method is the explanation only where the wavefront agrees (evaluation #86).
    smod_10 = mtf_field("10 deg", 0.097, 0.092) | {"strehl_fails": True}
    smod_7 = mtf_field("7 deg", 0.05, 0.075) | {"strehl_fails": False}
    result = mtf_row_by_field("MTF", [smod_7, smod_10])
    assert result["result"] == "fail"
    assert "Fail, not Partial, at 10 deg" in result["note"]
    assert "Partial, not Fail, at 7 deg" in result["note"]


def test_a_strehl_ratio_fails_only_where_it_is_compared():
    assert strehl_fails({"zemax": 0.308, "raycrafter": 0.40})
    assert not strehl_fails({"zemax": 0.308, "raycrafter": 0.351})  # 0.043: Partial since #160
    assert not strehl_fails({"zemax": 0.308, "raycrafter": 0.31})
    assert not strehl_fails({"zemax": 0.5, "declined": "too aberrated"})
    assert not strehl_fails({})
    # a not-comparable field (Zemax's Huygens PSF of the opposite sphere) is no evidence
    assert not strehl_fails(strehl(0.157, 0.238, 39.06, 0.083, 0.0055))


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


def clipped_field(residual: float | None) -> dict:
    """fold_clipping_mirror at 2 deg: RayCrafter 0.238, here a Zemax wavefront map of 0.170 (the
    real one, 0.209, is within the scale S of 0.05 since evaluation #160)."""
    clipped = strehl(0.157, 0.238, 39.06, 0.083, 0.0055)
    clipped["zemax_wavefront_map_strehl"] = 0.170
    if residual is not None:
        clipped["pupil_mapping_residual"] = residual
    return clipped


def test_a_gap_to_zemax_s_map_is_explained_where_the_pupil_index_is_not_linear():
    # Zemax's plane-fit residual of 0.0093 is over 0.005: its map and FFT PSF assume linear index
    text = strehl_explanation_html([clipped_field(0.0093)], ["2 deg"], "deg")
    assert (
        "0.068" in text and "Huygens integral" in text and "linear in the direction cosines" in text
    )
    assert "0.0093" in text and "issues/198" in text
    assert "nothing here" not in text and "not checked here" in text


def test_a_gap_to_zemax_s_map_stays_unexplained_where_nothing_explains_it():
    for residual in (None, 0.001):
        text = strehl_explanation_html([clipped_field(residual)], ["2 deg"], "deg")
        assert "0.068" in text and "a difference of RayCrafter's own" in text
        assert "Huygens integral" not in text


def huygens_field(name: str, fft: float, huygens: float, residual: float, own: float) -> dict:
    return mtf_field(name, fft, residual) | {"huygens_difference": huygens, "fft_vs_huygens": own}


def test_an_uneven_field_with_a_huygens_mtf_is_scored_against_the_huygens_mtf():
    # asphere_ACL2520U at 1 deg: 0.060 from the FFT MTF (Partial) but 0.178 from the Huygens MTF
    # (the first, untrusted run), Zemax's own methods 0.02 apart: Zemax is clear, so it fails
    result = mtf_row_by_field("MTF", [huygens_field("1 deg", 0.060, 0.178, 0.024, 0.020)])
    assert result["result"] == "fail"
    assert result["difference"].startswith("0.17")
    # both numbers stay visible, and so does how far Zemax's own two MTFs differ
    assert "0.178" in result["note"] and "0.060" in result["note"] and "0.020" in result["note"]
    assert "Huygens MTF, not its FFT MTF" in result["note"]


def test_where_zemax_s_own_two_mtfs_differ_by_more_than_s_the_row_is_zemax_unsure():
    # the same field with Zemax's FFT and Huygens MTFs 0.210 apart (evaluation #160): neither
    # method can referee, so the Fail is "Zemax unsure", with Zemax's own difference in the note
    result = mtf_row_by_field("MTF", [huygens_field("1 deg", 0.060, 0.178, 0.024, 0.210)])
    assert result["result"] == "unsure"
    assert "Zemax unsure at 1 deg" in result["note"] and "0.210" in result["note"]
    assert result["difference"].startswith("0.17")


def test_a_match_is_never_made_unsure_and_a_clear_fail_elsewhere_still_fails():
    matched = huygens_field("0 deg", 0.5, 0.001, 0.05, 0.5)
    assert mtf_row_by_field("MTF", [matched])["result"] == "match"
    clear = huygens_field("5 deg", 0.2, 0.2, 0.05, 0.001)  # Zemax's methods agree: a Fail
    unsure = huygens_field("1 deg", 0.060, 0.178, 0.024, 0.210)
    assert mtf_row_by_field("MTF", [unsure, clear])["result"] == "fail"
    # between Partial and unsure the larger difference decides: unsure ranks above Partial
    partial = huygens_field("2 deg", 0.02, 0.02, 0.05, 0.001)
    assert mtf_row_by_field("MTF", [partial, unsure])["result"] == "unsure"


def test_a_huygens_mtf_that_agrees_makes_a_field_a_match_whatever_the_fft_difference():
    result = mtf_row_by_field("MTF", [huygens_field("1 deg", 0.5, 0.001, 0.05, 0.5)])
    assert result["result"] == "match"


def test_the_huygens_mtf_is_the_reference_where_the_pupil_mapping_is_even_too():
    # mtf_far_from_focus_f50 (#260): even mapping, but the FFT MTF keeps h/f' away from the focus
    field = huygens_field("0 deg", 0.0358, 0.004, 0.00001, 0.0265)
    result = mtf_row_by_field("MTF", [field])
    assert result["result"] == "match"
    assert "0.036" in result["note"] and "not its FFT MTF" in result["note"]
    # and a difference from it is scored, however well the FFT MTF agrees
    assert mtf_row_by_field("MTF", [huygens_field("0 deg", 0.001, 0.2, 0.002, 0.01)])["result"] == (
        "fail"
    )


def test_the_cutoff_is_read_from_the_same_zemax_mtf_as_the_curve():
    huygens = {"tangential": 0.004, "sagittal": 0.004, "frequencies_compared": 100}
    huygens["cutoff_per_mm"] = {"zemax": 31.7, "raycrafter": 31.8}
    entry = {
        "tangential": 0.036,
        "cutoff_per_mm": {"zemax": 33.8, "raycrafter": 31.8},
        "huygens": huygens,
        "zemax_fft_vs_huygens": {"tangential": 0.03, "sagittal": 0.03},
    }
    assert mtf_reference_entry(entry, {}) is huygens
    coarse = entry | {"huygens_untrusted": "its window is too small"}
    assert mtf_reference_entry(coarse, {}) is coarse
    # one mirror: Zemax's Huygens PSF has its reference sphere reversed (#84), and so has its MTF
    one_mirror = strehl(0.077, 0.090, 39.06, 0.0348, 0.0038)
    assert strehl_is_inconsistent(one_mirror)
    assert mtf_reference_entry(entry, one_mirror) is entry
    assert "#84" in huygens_numbers(entry, one_mirror)["huygens_untrusted"]
    del entry["huygens"]
    assert mtf_reference_entry(entry, {}) is entry


def test_the_strehl_guard_and_the_partial_stopgap_apply_only_without_a_huygens_mtf():
    uneven = mtf_field("7 deg", 0.05, 0.075)
    assert mtf_row_by_field("MTF", [uneven])["result"] == "partial"
    assert mtf_row_by_field("MTF", [uneven | {"huygens_difference": 0.05}])["result"] == "fail"
    assert mtf_row_by_field("MTF", [uneven | {"huygens_difference": 0.0}])["result"] == "match"


def test_the_cut_beam_test_is_quoted_from_its_own_file_and_only_for_its_own_beam(tmp_path):
    # The confirmation came from one design; the generic text must read its numbers from that
    # design's comparison file and say whose beam it was, not claim it for every cut beam.
    assert cut_beam_test_text(tmp_path) == ""
    folder = tmp_path / CUT_BEAM_TEST_DESIGN / "raycrafter_analysis"
    folder.mkdir(parents=True)
    strehl = {
        "zemax": 0.24,
        "raycrafter": 0.2381,
        "zemax_wavefront_map_strehl": 0.2094,
        "zemax_fft_psf_peak": 0.2110,
    }
    fields = [{}, {"strehl": strehl}]
    (folder / "zemax_comparison.json").write_text(json.dumps({"fields": fields}))
    text = cut_beam_test_text(tmp_path)
    assert all(number in text for number in ("0.240", "0.238", "0.209", "0.211"))
    assert CUT_BEAM_TEST_DESIGN in text and "for that beam" in text


def bracket_field(
    name: str,
    apart: float,
    spread: float,
    outside: float = 0.0,
    fft: float = 0.07,
    huygens: float | None = None,
) -> dict:
    """A field whose Zemax FFT and Huygens MTFs are ``apart``, with the pupil's ray density
    varying ``spread`` times, RayCrafter ``fft`` from the FFT MTF, ``huygens`` from the Huygens
    MTF (the rest of ``apart``, if not given) and ``outside`` the band between them."""
    return {
        "field": name,
        "difference": fft,
        "huygens_difference": apart - fft if huygens is None else huygens,
        "fft_vs_huygens": apart,
        "density_spread": spread,
        "outside_range": outside,
        "residual": 0.05,
    }


def test_two_zemax_mtfs_far_apart_by_a_uneven_pupil_density_are_not_comparable_with_numbers():
    # The SMOD objective's axis after raycrafter #236: methods 0.146 apart, density spread 2.7,
    # RayCrafter between them.
    rows = mtf_rows_by_field("MTF, every field", [bracket_field("0 deg", 0.146, 2.7)])
    assert len(rows) == 1  # nothing left to score
    (row,) = rows
    assert row["result"] is None and row["difference"] == "not comparable"
    for text in ("0 deg", "0.146", "2.70", "0.070", "0.076", "J^-1/2", "fail limit"):
        assert text in row["note"]


def test_the_other_fields_of_the_row_are_still_scored():
    rows = mtf_rows_by_field(
        "MTF, every field",
        [bracket_field("0 deg", 0.146, 2.7), bracket_field("1 deg", 0.001, 1.01, fft=0.0005)],
    )
    assert [row["result"] for row in rows] == ["match", None]
    assert rows[0]["label"] == "MTF, other fields"
    assert "1 deg" not in rows[1]["note"].split("At each field:")[1]


def test_a_row_with_no_field_left_out_is_the_scored_row_unchanged():
    field = bracket_field("1 deg", 0.001, 1.01, fft=0.0005)
    (row,) = mtf_rows_by_field("MTF, every field", [field])
    assert row == mtf_row_by_field("MTF, every field", [field])


def test_the_aspheres_at_one_degree_are_scored_not_left_out_and_zemax_unsure_at_a_wide_gap():
    # ACL2520U at 1 deg: methods 0.11 apart but the density spread is 1.2, below what the
    # weighting needs to explain a gap of 0.04 (tolerances.PUPIL_DENSITY_SPREAD): scored, one row,
    # and since Zemax's two methods differ by more than S it is "Zemax unsure", not a Fail
    rows = mtf_rows_by_field("MTF, every field", [bracket_field("1 deg", 0.110, 1.23, fft=0.05)])
    assert [row["result"] for row in rows] == ["unsure"]


def test_methods_less_than_twice_the_old_limit_apart_are_scored_even_at_a_high_spread():
    # a RayCrafter halfway between them could still be inside the old limit of both: the rule
    # for "not comparable" keeps its numbers (MTF_BAND_MARGIN), so the field is scored. Zemax's
    # methods 0.036 apart are over S of 0.03, so a Partial there is "Zemax unsure".
    apart = tolerances.MTF_METHODS_APART * 0.9
    rows = mtf_rows_by_field("MTF, every field", [bracket_field("0 deg", apart, 3.0, fft=0.02)])
    assert [row["result"] for row in rows] == ["unsure"]
    near = tolerances.MTF.partial * 0.9  # under S: Zemax is clear, so the Partial stays
    rows = mtf_rows_by_field("MTF, every field", [bracket_field("0 deg", near, 3.0, fft=0.02)])
    assert [row["result"] for row in rows] == ["partial"]


def test_a_real_error_outside_the_band_of_zemax_curves_is_scored_not_hidden():
    # further outside the band than the band is wide: neither Zemax method explains it
    rows = mtf_rows_by_field(
        "MTF, every field", [bracket_field("0 deg", 0.146, 2.7, outside=0.3, fft=0.4, huygens=0.5)]
    )
    assert [row["result"] for row in rows] == ["fail"]


def test_a_missing_number_never_turns_a_field_into_not_comparable():
    for missing in ("density_spread", "outside_range", "huygens_difference"):
        field = bracket_field("0 deg", 0.146, 2.7)
        del field[missing]
        assert mtf_rows_by_field("MTF, every field", [field])[0]["result"] is not None


def test_a_field_whose_strehl_ratio_fails_is_scored_even_between_the_zemax_curves():
    # A wavefront error can leave RayCrafter's MTF inside a band 0.15 wide; the Strehl ratio of
    # the same field sees it (fold_SMOD45 at 10 deg: 0.356 against Zemax's 0.308).
    field = bracket_field("10 deg", 0.146, 2.7) | {"strehl_fails": True}
    rows = mtf_rows_by_field("MTF, every field", [field])
    assert [row["result"] for row in rows] == ["unsure"]  # scored (not left out) and Zemax unsure
    assert (
        "Strehl ratio does not fail"
        in mtf_rows_by_field("MTF, every field", [bracket_field("0 deg", 0.146, 2.7)])[0]["note"]
    )


def test_a_strehl_ratio_off_by_more_than_the_match_shows_the_equal_amplitude_number():
    # asphere_AL2550G at 1 deg with the dev 0190880 pin: the shift from the f066206 pin is the
    # energy-conserving weighting of raycrafter #236 (0.32273 with every ray equal, as before).
    fields = [
        {"zemax": 1.0, "raycrafter": 0.9999992, "raycrafter_equal_amplitude": 0.9999992},
        {"zemax": 0.327, "raycrafter": 0.320825, "raycrafter_equal_amplitude": 0.322729},
    ]
    (row,) = strehl_rows(fields, ["0 deg", "1 deg"], "note")
    assert row["result"] == "partial"
    assert "0.3227 at 1 deg (0.0043 from Zemax's 0.327, against 0.0062 as it is)" in row["note"]
    assert "0 deg" not in row["note"]  # a field that matches is not listed
    assert "scores RayCrafter as it is" in row["note"]


def test_a_matching_strehl_row_has_no_equal_amplitude_note():
    fields = [{"zemax": 0.5, "raycrafter": 0.501, "raycrafter_equal_amplitude": 0.5}]
    (row,) = strehl_rows(fields, ["0 deg"], "note")
    assert row["result"] == "match" and row["note"] == "note"
