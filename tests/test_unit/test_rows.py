"""The RMS spot floor (evaluation #65) and the RMS wavefront fail threshold (evaluation #74)."""

from __future__ import annotations

from evaluation_tools.pages.rows import spot_row, wavefront_row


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
