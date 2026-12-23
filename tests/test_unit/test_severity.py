"""The severity of a Fail (#225, WP4): Discrepancy up to ten times S, Failure beyond or with no
number; a label on a Fail, never a new verdict. Synthetic rows at the boundaries."""

from __future__ import annotations

import math

import pytest

from evaluation_tools.note_length import long_blocks
from evaluation_tools.pages import comparison, landing, severity, tolerances, why_differ
from evaluation_tools.pages.rows import (
    failed,
    fails_outright,
    ratio_by_value,
    row,
    share_row,
    with_missing_points,
)
from evaluation_tools.pages.tolerances import Tolerance

# S = 1 (no scale rule), match limit 0.01: the ratio is the difference itself
UNIT = Tolerance(1e-3, 1.0, "mm", "a synthetic tolerance")
SHARE = Tolerance(1e-3, 1.0, "waves", "S or 10 % of Zemax's value", fail_fraction=0.1)
FACTOR = tolerances.SEVERITY_FACTOR


def test_the_factor_is_ten_and_has_a_reason():
    assert FACTOR == 10
    assert "visible" in tolerances.SEVERITY_REASON


@pytest.mark.parametrize(
    ("difference", "result", "tier"),
    [
        (0.5, "partial", None),  # within S: a Partial has no tier
        (1.0, "partial", None),  # at S exactly: still Partial
        (1.0001, "fail", severity.DISCREPANCY),  # just past S
        (FACTOR, "fail", severity.DISCREPANCY),  # at ten times S: still a Discrepancy
        (FACTOR * 1.0001, "fail", severity.FAILURE),  # just past ten times S
        (1e6, "fail", severity.FAILURE),
        (math.nan, "fail", severity.FAILURE),  # no number
    ],
)
def test_tier_at_the_boundaries(difference, result, tier):
    entry = row("a row", difference, UNIT)
    assert entry["result"] == result
    assert severity.tier_of(entry) == tier


def test_match_has_no_tier():
    assert severity.tier_of(row("a row", 0.0, UNIT)) is None


def test_refusal_and_rows_with_no_number_are_failures():
    assert severity.tier_of(failed("Import of the file as authored", "refused", "no")) == (
        severity.FAILURE
    )
    assert severity.ratio_text(failed("x", "refused", "no")) == "no number"


def test_a_number_missing_at_some_points_is_a_failure_even_if_small_elsewhere():
    found = row("a row", 2.0, UNIT)  # a Discrepancy at the points it has
    assert severity.tier_of(found) == severity.DISCREPANCY
    assert severity.tier_of(with_missing_points(found, 1, 3)) == severity.FAILURE


def test_a_fail_within_s_failed_for_something_else_and_is_a_failure():
    """A row forced to Fail with its difference within S (a ray blocked in one program only)."""
    forced = row("Chief ray", 0.5, UNIT)
    forced["result"] = "fail"
    assert severity.tier_of(forced) == severity.FAILURE
    assert severity.tier_of(fails_outright(row("Chief ray", 2.0, UNIT))) == severity.FAILURE


def test_zero_scale_fails_as_a_failure():
    warnings = Tolerance(0, 0, "warnings", "any warning")
    entry = row("Zemax reads what was meant", 2.0, warnings)
    assert severity.tier_of(entry) == severity.FAILURE
    assert "S = 0" in severity.ratio_text(entry)


def test_a_limit_that_grows_with_zemax_is_used_point_by_point():
    """With a fail fraction, each point is set against max(S, fraction x Zemax's value)."""
    # 50 waves off where Zemax has 100 (limit 10): 5 x; 3 off where Zemax has 1 (limit 1): 3 x
    assert ratio_by_value([50, 3], [100, 1], SHARE) == pytest.approx(5.0)
    entry = share_row("Zernike", [50.0, 3.0], [100.0, 1.0], SHARE, "Zemax's value")
    assert entry["result"] == "fail"
    assert severity.tier_of(entry) == severity.DISCREPANCY  # 50 / S alone would be a Failure
    entry = share_row("Zernike", [150.0], [100.0], SHARE, "Zemax's value")
    assert severity.tier_of(entry) == severity.FAILURE


def test_the_tier_survives_into_the_landing_entry():
    rows = [row("a", 3.0, UNIT), row("b", 30.0, UNIT), row("c", 0.0, UNIT)]
    kept = comparison.verdicts(rows)
    assert [severity.tier_of(entry) for entry in kept] == [
        severity.DISCREPANCY,
        severity.FAILURE,
        None,
    ]


def test_severity_is_a_label_not_a_verdict():
    """Counts are unchanged: the tiers add up to the Fails."""
    rows = [row(str(d), d, UNIT) for d in (0.0, 0.5, 3.0, 30.0, math.nan)]
    counts = comparison.tally_counts(rows)
    tiers = severity.tier_counts(rows)
    assert counts["fail"] == 3
    assert tiers == {severity.FAILURE: 2, severity.DISCREPANCY: 1}
    assert sum(tiers.values()) == counts["fail"]
    assert [entry["result"] for entry in rows] == ["match", "partial", "fail", "fail", "fail"]


def test_chips_and_counts_show_the_tier():
    discrepancy = row("a", 3.0, UNIT)
    chip = severity.chip_html(discrepancy)
    assert "Discrepancy" in chip and "chip disc" in chip and "3 × S" in chip
    assert "Failure" in severity.chip_html(row("b", 30.0, UNIT))
    assert "Partial" in severity.chip_html(row("c", 0.5, UNIT))
    counts = landing.with_tiers(
        comparison.tally_counts([discrepancy]), [discrepancy, row("b", 30, UNIT)]
    )
    assert "1 Discrepancy" in landing.count_parts(counts)
    assert "1 Failure" in landing.count_parts(counts)
    assert "Discrepanc" not in landing.count_parts(comparison.tally_counts([discrepancy]))


def test_split_text():
    assert severity.split_text({"failure": 2, "discrepancy": 1}) == "2 Failures, 1 Discrepancy"
    assert severity.split_text({"failure": 0, "discrepancy": 3}) == "3 Discrepancies"
    assert severity.split_text({}) == ""


def test_panel_splits_fails_and_the_residual_counts_failures():
    records = [
        {"result": "fail", "tier": severity.FAILURE},
        {"result": "fail", "tier": severity.DISCREPANCY},
        {"result": "partial", "tier": None},
    ]
    phrase = why_differ.tiers_phrase(records)
    assert "1 Failure" in phrase and "1 Discrepancy" in phrase
    assert why_differ.tiers_phrase([records[2]]) == ""


def test_meaning_is_short():
    assert not long_blocks(f"<p>{severity.MEANING}</p><p>{severity.SHORT}</p>")


def test_a_strehl_or_mtf_more_than_a_tenth_off_is_a_failure():
    # Rob, 2026-12-23: Strehl and MTF lie between 0 and 1, so their Fails cannot reach 10 x S;
    # one more than 0.1 off is a Failure whatever its ratio (S = 0.05 here: 0.43 is 8.6 x S)
    scale = Tolerance(5e-4, 0.05, "", "a synthetic Strehl tolerance")
    assert tolerances.BOUNDED_FAILURE == 0.1
    assert severity.tier_of(row("Strehl ratio, every field", 0.43, scale)) == severity.FAILURE
    assert (
        severity.tier_of(row("MTF (one wavelength), every field", 0.12, scale)) == severity.FAILURE
    )
    # at or below 0.1 the ratio decides, as for any row
    assert severity.tier_of(row("Strehl ratio, every field", 0.076, scale)) == severity.DISCREPANCY
    assert severity.tier_of(row("MTF, every field", 0.1, scale)) == severity.DISCREPANCY
    # an MTF cutoff frequency is in cycles/mm, not bounded by 1
    cutoff = Tolerance(0.01, 1.0, "cycles/mm", "a synthetic cutoff tolerance")
    assert severity.tier_of(row("MTF cutoff frequency", 3.0, cutoff)) == severity.DISCREPANCY
