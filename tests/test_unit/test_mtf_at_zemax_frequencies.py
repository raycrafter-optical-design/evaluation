"""RayCrafter's MTF asked for at the frequencies Zemax printed (raycrafter #440)."""

from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.compare_zemax import Comparison
from evaluation_tools.from_raycrafter.mtf_cutoff import ENDS_EARLY
from evaluation_tools.from_zemax.mtf_at_zemax_frequencies import (
    COMPARED_AT,
    ZEMAX_FREQUENCIES,
    at_zemax_frequencies,
    carried_on,
)
from evaluation_tools.pages.raycrafter_image_rows import frequencies_note, mtf_rows

CUTOFF_PER_MM = 20.0


def true_mtf(frequency: np.ndarray) -> np.ndarray:
    """A curve with a null at 5 cycles/mm, as an image out of focus has."""
    return np.abs(np.cos(np.pi * frequency / 10.0)) * np.clip(
        1 - frequency / CUTOFF_PER_MM, 0, None
    )


class CurveBench:
    """Gives ``true_mtf`` plus ``error``, by default with more points round the null and up to
    ``ends_at`` (cycles/mm); asked for frequencies above ``resolved_to`` it has no number."""

    def __init__(
        self,
        error: float = 0.0,
        geometric_there: bool = False,
        ends_at: float = CUTOFF_PER_MM,
        resolved_to: float = np.inf,
    ) -> None:
        self.error, self.geometric_there = error, geometric_there
        self.ends_at, self.resolved_to = ends_at, resolved_to

    def mtf(self, _index: int, frequencies: np.ndarray | None = None) -> SimpleNamespace:
        asked = frequencies is not None
        if frequencies is None:
            even = np.linspace(0.0, CUTOFF_PER_MM, 11)
            frequencies = np.unique(np.concatenate([even, np.linspace(4.5, 5.5, 11)]))
            frequencies = frequencies[frequencies <= self.ends_at]
        values = true_mtf(np.asarray(frequencies)) + self.error
        values = np.where(np.asarray(frequencies) > self.resolved_to, np.nan, values)
        limit = np.clip(1 - np.asarray(frequencies) / CUTOFF_PER_MM, 0, None)
        return SimpleNamespace(
            frequency=np.asarray(frequencies),
            tangential=values,
            sagittal=values,
            limit_tangential=limit,
            limit_sagittal=limit,
            geometric=asked and self.geometric_there,
            unavailable_reason="",
        )


# Zemax's table: true at each of its points, 3 cycles/mm apart, and past RayCrafter's cutoff
PRINTED = np.arange(0.0, 31.0, 3.0)
THEIRS = {name: (PRINTED, true_mtf(PRINTED)) for name in ("Tangential", "Sagittal")}


def compared(bench: CurveBench) -> tuple[dict, dict]:
    """The comparison at RayCrafter's own frequencies, and at Zemax's."""
    comparison, ours = SimpleNamespace(afocal=False), bench.mtf(0)
    there = at_zemax_frequencies(bench, 0, ours)(THEIRS)
    return (
        Comparison.mtf(comparison, ours, THEIRS),
        Comparison.mtf(comparison, ours, THEIRS, compared=there),
    )


def test_a_line_between_two_of_zemaxs_points_is_not_scored_as_raycrafters_error() -> None:
    at_own, at_zemax = compared(CurveBench())
    assert at_own["tangential"] > 0.1  # the line across the null, not RayCrafter
    assert at_zemax["tangential"] == pytest.approx(0.0, abs=1e-12)
    assert at_zemax["frequencies_compared"] == 6  # 3 to 18: up to RayCrafter's cutoff, not 0
    assert at_zemax[COMPARED_AT] == ZEMAX_FREQUENCIES and COMPARED_AT not in at_own


def test_an_error_of_raycrafters_still_shows_at_zemaxs_frequencies() -> None:
    _, at_zemax = compared(CurveBench(error=0.02))
    assert at_zemax["tangential"] == pytest.approx(0.02)


def test_a_field_with_no_diffraction_mtf_is_left_as_it_is_and_a_change_of_method_stops() -> None:
    nothing = SimpleNamespace(frequency=np.empty(0), unavailable_reason="No light")
    assert at_zemax_frequencies(CurveBench(), 0, nothing)(THEIRS) is nothing
    assert carried_on(nothing, CurveBench().mtf(0)) is nothing  # collimated light has no curve
    bench = CurveBench(geometric_there=True)
    with pytest.raises(ValueError, match="cannot be one comparison"):
        at_zemax_frequencies(bench, 0, bench.mtf(0))(THEIRS)


def test_a_curve_that_ends_far_from_the_cutoff_is_compared_at_every_frequency_of_zemaxs() -> None:
    bench = CurveBench(ends_at=4.6)
    ours = bench.mtf(0)
    there = at_zemax_frequencies(bench, 0, ours)(THEIRS)
    assert list(there.frequency) == list(PRINTED)  # not only 0 and 3 cycles/mm
    whole = carried_on(ours, there)
    assert list(whole.frequency) == [0.0, 2.0, 4.0, 4.5, 4.6, *PRINTED[2:]]
    assert np.array_equal(whole.tangential, true_mtf(whole.frequency))
    ends_at_cutoff = CurveBench().mtf(0)
    assert carried_on(ends_at_cutoff, there) is ends_at_cutoff


def test_no_number_where_zemax_has_one_fails_and_is_never_passed_over() -> None:
    bench, comparison = CurveBench(ends_at=4.6, resolved_to=10.0), SimpleNamespace(afocal=False)
    ours = bench.mtf(0)
    there = at_zemax_frequencies(bench, 0, ours)(THEIRS)
    assert np.isnan(Comparison.mtf(comparison, ours, THEIRS, compared=there)["tangential"])
    # Compared at its own frequencies only (several wavelengths), the end hides nothing either
    assert np.isnan(Comparison.mtf(comparison, ours, THEIRS)["sagittal"])


def field_of(field: float, entry: dict) -> dict:
    """A field of the results with only the one-wavelength MTF compared."""
    return {"field": field, "mtf": entry, "all_wavelengths_mtf": {"not_run": "one wavelength"}}


def test_a_number_missing_in_one_azimuth_only_fails_the_row() -> None:
    entry = {"tangential": 0.001, "sagittal": float("nan"), "frequencies_compared": 6}
    (row, *_) = mtf_rows([field_of(0.0, entry)], afocal=False)
    assert row["result"] == "fail"


def test_the_page_says_where_no_cutoff_is_compared_and_why() -> None:
    known = {"tangential": 0.001, "sagittal": 0.001, "frequencies_compared": 6}
    faded = field_of(1.0, known | {"cutoff_not_comparable": ENDS_EARLY})
    read = field_of(0.0, known | {"cutoff_per_mm": {"raycrafter": 100.0, "zemax": 100.0}})

    def cutoff_row(fields: list[dict]) -> dict:
        return next(row for row in mtf_rows(fields, afocal=False) if "cutoff" in row["label"])

    assert cutoff_row([faded])["result"] is None
    assert cutoff_row([read, faded])["result"] == "match"
    for fields in ([faded], [read, faded]):
        assert f"Not compared at 1 deg: {ENDS_EARLY}" in cutoff_row(fields)["note"]


def test_the_row_says_at_which_frequencies_it_compares() -> None:
    printed = {COMPARED_AT: ZEMAX_FREQUENCIES}
    exact = printed | {"exact": {"tangential": 0.001, "sagittal": 0.001}}
    refused = printed | {"exact": {"not_computed": "why", "refused_by": "ideal lens"}}
    assert frequencies_note([({}, printed), ({}, refused)]) == "At the frequencies Zemax printed."
    assert "exact MTF, at RayCrafter's own" in frequencies_note([({}, printed), ({}, exact)])
    assert frequencies_note([({}, exact)]) == "At RayCrafter's own frequencies."
    assert frequencies_note([({}, {})]) == "At RayCrafter's own frequencies."  # an older result
