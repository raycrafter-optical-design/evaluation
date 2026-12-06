"""The RMS spot floor (evaluation #65) and the RMS wavefront fail threshold (evaluation #74)."""

from __future__ import annotations

from evaluation_tools.pages.rows import first_order_row, spot_row, wavefront_row


def test_spot_under_the_floor_is_a_match_whatever_the_percentage():
    # immersion_ideal_lens_into_water: Zemax 9.3 nm, RayCrafter 0.
    result = spot_row("spot", [0.0], [9.3e-6])
    assert result["result"] == "match"
    assert "under 15 nm" in result["note"]


def test_spot_above_the_floor_is_scored_by_percentage():
    assert spot_row("spot", [0.0], [3e-5])["result"] == "fail"
    assert spot_row("spot", [1.01e-2], [1.0e-2])["result"] == "partial"


def test_spot_floor_applies_to_each_value_not_the_row():
    # one value under the floor is forgiven; the other, above it, still fails
    result = spot_row("spot", [0.0, 0.5], [9e-6, 1.0])
    assert result["result"] == "fail"


def test_wavefront_fails_only_beyond_one_percent_of_zemax_when_larger():
    # 0.21 waves of 23 (0.9 %): Partial, as the match threshold is unchanged
    assert wavefront_row("w", [23.21], [23.0])["result"] == "partial"
    # 1.5 % of 23 waves: Fail
    assert wavefront_row("w", [23.35], [23.0])["result"] == "fail"


def test_wavefront_small_values_keep_the_flat_thresholds():
    assert wavefront_row("w", [0.0005], [0.0])["result"] == "match"
    assert wavefront_row("w", [0.005], [0.0])["result"] == "partial"
    assert wavefront_row("w", [0.02], [0.0])["result"] == "fail"


def test_wavefront_threshold_is_per_point():
    # the big wavefront's allowance does not excuse the small one's difference
    assert wavefront_row("w", [23.1, 0.05], [23.0, 0.0])["result"] == "fail"


def test_missing_wavefront_fails():
    assert wavefront_row("w", [float("nan")], [1.0])["result"] == "fail"


def f_number_row(f_ours, f_zemax, focal_ours=50.0, focal_zemax=50.0):
    return first_order_row(
        "Focal length and f-number",
        {
            "effective_focal_length_mm": ([focal_ours], [focal_zemax]),
            "f_number": ([f_ours], [f_zemax]),
        },
    )


def test_f_number_within_a_hundredth_is_partial_not_fail():
    # US005899585_Example01P: 3.457 against Zemax's 3.4523 (0.13 %)
    result = f_number_row(3.457, 3.4523)
    assert result["result"] == "partial"  # 0.13 %: over S / 100 = 0.01 %, within S = 1 %


def test_f_number_beyond_a_hundredth_and_the_relative_limit_fails():
    assert f_number_row(3.47, 3.4523)["result"] == "partial"  # 0.5 %, within S of 1 %
    assert f_number_row(3.50, 3.4523)["result"] == "fail"  # 1.4 %, and 0.048 absolute


def test_f_number_relative_rule_is_unchanged_for_large_values():
    assert f_number_row(100.05, 100.0)["result"] == "partial"  # 0.05 %, absolute 0.05
    assert f_number_row(100.5, 100.0)["result"] == "partial"  # 0.5 %, within S of 1 %
    assert f_number_row(102.0, 100.0)["result"] == "fail"


def test_f_number_exact_match_stays_a_match():
    assert f_number_row(3.4523, 3.4523)["result"] == "match"


def test_row_is_the_worse_of_focal_length_and_f_number():
    assert f_number_row(3.457, 3.4523, focal_ours=51.0)["result"] == "fail"  # 2 % of 50
    assert f_number_row(3.457, 3.4523, focal_ours=float("nan"))["result"] == "fail"


def test_missing_f_number_fails():
    assert f_number_row(float("nan"), 3.4523)["result"] == "fail"


def test_row_without_f_number_is_scored_as_before():
    result = first_order_row("Focal length", {"effective_focal_length_mm": ([50.04], [50.0])})
    assert result["result"] == "partial"


def test_one_missing_point_still_shows_the_difference_at_the_others():
    nan = float("nan")
    wavefront = wavefront_row("w", [1.001, nan, 2.0], [1.0, 1.0, 2.0])
    spot = spot_row("spot", [1.01, nan, 2.0], [1.0, 1.0, 2.0])

    assert wavefront["result"] == "fail"
    assert wavefront["difference"].startswith("0.001 waves at the other points")
    assert "none at 1 of 3" in wavefront["difference"]
    assert spot["result"] == "fail"
    assert spot["difference"].startswith("1 % at the other points")
    assert "no number at 1 of 3 points" in spot["note"]


def test_a_row_with_no_number_at_any_point_is_still_none():
    nan = float("nan")

    assert wavefront_row("w", [nan, nan], [1.0, 1.0])["difference"] == "none waves"
    assert spot_row("spot", [nan], [1.0])["difference"] == "none %"


def test_a_point_zemax_has_no_number_for_is_not_a_missing_point():
    nan = float("nan")
    result = wavefront_row("w", [1.0, 5.0], [1.0, nan])

    assert result["result"] == "match"
    assert "other points" not in result["difference"]
