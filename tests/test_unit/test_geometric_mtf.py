"""RayCrafter's geometric MTF only against Zemax's Geometric MTF, and its Strehl bound scored
one-sided (raycrafter #551; evaluation #225, WP8)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from raycrafter.core import geometric_mtf as raycrafter_geometric_mtf

from evaluation_tools.from_raycrafter.geometric_mtf import (
    GEOMETRIC_INSTEAD,
    NOT_COMPARED,
    NOT_MULTIPLIED,
    NOT_YET_RUN,
    at_frequencies,
    at_zemax_frequencies,
    geometric_mtf_entry,
)
from evaluation_tools.from_raycrafter.strehl_evidence import strehl_bound_of
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.pages.diffraction_rows import STREHL_BOUND_LABEL, strehl_rows
from evaluation_tools.pages.geometric_mtf_rows import (
    GEOMETRIC_LABEL,
    NOT_COMPARED_LABEL,
    geometric_mtf_rows,
)

MULTIPLIED = {"sampling": {"geometric_mtf": {"multiply_by_diffraction_limit": True}}}
# RayCrafter's own choice of a geometric MTF's frequencies, which ``asked_at`` swaps (#253)
RAYCRAFTERS_FREQUENCIES = raycrafter_geometric_mtf.frequencies


class FakeResult:
    """What the comparisons read of RayCrafter's MTF."""

    def __init__(self, **values):
        self.__dict__.update(values)


class FakeBench:
    """A RayCrafter whose MTF falls linearly to 0 at 10 cycles/mm. ``too_aberrated``: its MTF
    is then its geometric one even when the diffraction MTF is asked for (raycrafter #551).

    Its frequencies are 11 from 0 to 10 cycles/mm (``last``, ``count``), as RayCrafter chooses
    its own, unless others are asked for (``asked_at``); ``curve`` gives its value at any
    frequency."""

    def __init__(self, too_aberrated=False, curve=lambda f: 1.0 - f / 10.0, last=10.0, count=11):
        self.too_aberrated = too_aberrated
        self.curve = curve
        self.last = last
        self.count = count

    def mtf(self, index, geometric=False):
        frequency = np.linspace(0.0, self.last, self.count)
        if geometric and raycrafter_geometric_mtf.frequencies is not RAYCRAFTERS_FREQUENCIES:
            frequency = raycrafter_geometric_mtf.frequencies([], self.last, self.count)
        values = self.curve(frequency)
        return FakeResult(
            frequency=frequency,
            tangential=values,
            sagittal=values,
            geometric=geometric or self.too_aberrated,
            notes=["Too aberrated for a diffraction MTF (550 nm): geometric"],
            unavailable_reason="",
        )


def write_curves(folder, offset, name="geometric_mtf_curves.csv"):
    """A Zemax MTF file: the fake bench's line, raised by ``offset``."""
    lines = ["plot,description,curve,x_label,x,y"]
    for azimuth in ("Tangential", "Sagittal"):
        for x in np.linspace(0.0, 30.0, 61):
            lines.append(
                f"0,Field: 1.0000 (deg),{azimuth},Spatial Frequency,{x},"
                f"{max(0.0, 1 - x / 10) + offset}"
            )
    (folder / name).write_text("\n".join(lines) + "\n")


def test_a_geometric_mtf_is_never_compared_with_zemaxs_fft_mtf(tmp_path):
    from evaluation_tools.from_zemax.compare_raycrafter import compare_mtf

    write_curves(tmp_path, 0.2, "fft_mtf_curves.csv")
    theirs = zemax.curves(tmp_path / "fft_mtf_curves.csv")
    found = compare_mtf(FakeBench(too_aberrated=True).mtf(0), theirs)
    assert set(found) == {GEOMETRIC_INSTEAD}
    # A diffraction MTF is compared as before
    assert compare_mtf(FakeBench().mtf(0), theirs)["tangential"] == pytest.approx(0.2)


def write_text_table(folder, rows):
    """A Zemax ``geometric_mtf.txt``: its header, then ``(frequency, tangential, sagittal)``."""
    lines = [
        "Polychromatic Geometric MTF",
        "",
        "Spatial Frequency units are cycles per mm.",
        "Modulation is relative to 1.0.",
        "",
        "Field: 1.0000 (deg)",
        "Spatial Frequency\t  Tangential\t    Sagittal",
    ]
    lines += [f"{f:17.6f}\t{t:12.6f}\t{s:12.6f}" for f, t, s in rows]
    (folder / "geometric_mtf.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_raycrafters_geometric_mtf_is_scored_against_zemaxs_geometric_mtf(tmp_path):
    def entry(bench, settings, gave):
        return geometric_mtf_entry(bench, 1, tmp_path, settings, gave)

    # No Zemax Geometric MTF: nothing where RayCrafter gave its diffraction MTF, and "not yet
    # run" where it gave its geometric one
    assert entry(FakeBench(), MULTIPLIED, False) == {}
    assert entry(FakeBench(True), MULTIPLIED, True) == {}  # Zemax made no MTF at all here
    write_curves(tmp_path, 0.0, "fft_mtf_curves.csv")
    assert entry(FakeBench(True), MULTIPLIED, True) == {NOT_COMPARED: NOT_YET_RUN}
    write_curves(tmp_path, 0.02)
    write_text_table(tmp_path, [(f, 1 - f / 10 + 0.02, 1 - f / 10 + 0.02) for f in range(9)])
    found = entry(FakeBench(), MULTIPLIED, False)
    assert found == pytest.approx({"tangential": 0.02, "sagittal": 0.02, "frequencies_compared": 8})
    # Zemax's made without "Multiply by diffraction limit" is not RayCrafter's quantity
    assert entry(FakeBench(), {"sampling": {"geometric_mtf": True}}, False) == {}
    assert entry(FakeBench(True), {"sampling": {"geometric_mtf": True}}, True) == {
        NOT_COMPARED: NOT_MULTIPLIED
    }


def test_the_geometric_mtf_is_scored_at_zemaxs_own_frequencies_not_its_plot(tmp_path):
    """Evaluation #256: Zemax's plot series is drawn between its frequencies (and clipped at 0),
    so a gap between them is not Zemax's. Only the frequencies of its text output are scored,
    with the size of its signed number, and only as far as RayCrafter's curve goes."""
    # The plot series is 0.5 off RayCrafter's line between Zemax's points; the table is not.
    write_curves(tmp_path, 0.5)
    write_text_table(
        tmp_path,
        [(0.0, 1.0, 1.0), (4.0, 0.61, 0.6), (8.0, -0.2, 0.2), (12.0, 0.9, 0.9)],
    )
    found = geometric_mtf_entry(FakeBench(), 1, tmp_path, MULTIPLIED, False)
    # 4 c/mm: 0.6 against 0.61; 8 c/mm: 0.2 against |-0.2|; 12 c/mm is past RayCrafter's last
    # frequency (10), where it gives no number, so 0.9 is not compared.
    assert found == pytest.approx({"tangential": 0.01, "sagittal": 0.0, "frequencies_compared": 2})
    # RayCrafter gives no curve: its reason
    empty = FakeBench().mtf(0)
    empty.frequency = np.array([])
    empty.unavailable_reason = "no light"
    assert at_zemax_frequencies(empty, zemax.mtf_text(tmp_path / "geometric_mtf.txt")) == {
        "none": "no light"
    }


def test_raycrafters_curve_is_worked_out_at_zemaxs_frequencies_not_read_between_its_points(
    tmp_path,
):
    """Evaluation #253: RayCrafter's curve read by straight lines between its own points missed
    Zemax's by up to 0.023 where it crosses a null between them. Each of Zemax's frequencies is
    now RayCrafter's own number there."""
    # A null at 5 c/mm, between RayCrafter's own points 0, 3, 6 and 9 c/mm: read between 3 and
    # 6 it would be 0.267, where the curve itself is 0, as Zemax's is.
    bench = FakeBench(curve=lambda f: np.abs(1.0 - f / 5.0), last=9.0, count=4)
    write_text_table(tmp_path, [(0.0, 1.0, 1.0), (2.0, 0.6, 0.6), (5.0, 0.0, -0.0), (9.5, 0, 0)])
    found = geometric_mtf_entry(bench, 1, tmp_path, MULTIPLIED, False)
    assert found == pytest.approx({"tangential": 0.0, "sagittal": 0.0, "frequencies_compared": 2})
    # RayCrafter's own frequencies are back once the comparison is done
    assert raycrafter_geometric_mtf.frequencies is RAYCRAFTERS_FREQUENCIES


def test_a_frequency_raycrafter_gives_no_number_at_is_not_compared(tmp_path):
    write_text_table(tmp_path, [(0.0, 1.0, 1.0), (4.0, 0.6, 0.6), (8.0, 0.9, 0.9)])
    bench = FakeBench(curve=lambda f: np.where(f > 6.0, np.nan, 1.0 - f / 10.0))
    # RayCrafter's own curve stops after 6 c/mm, so 8 c/mm is not asked for at all
    assert geometric_mtf_entry(bench, 1, tmp_path, MULTIPLIED, False) == pytest.approx(
        {"tangential": 0.0, "sagittal": 0.0, "frequencies_compared": 1}
    )


def test_raycrafter_takes_the_frequencies_asked_for():
    """The swap in ``asked_at`` reaches the RayCrafter that is pinned: its geometric MTF comes at
    the frequencies asked for, with its own numbers at its own frequencies."""
    from raycrafter import Bench

    bench = Bench()
    bench.autofocus()
    own = bench.mtf(0, geometric=True)
    some = np.asarray(own.frequency, dtype=float)[[0, 10, 40]]
    asked = np.sort(np.r_[some, 0.5 * (some[1] + some[2])])
    found = at_frequencies(bench, 0, asked)
    assert np.array_equal(found.frequency, asked)
    for name in ("tangential", "sagittal"):
        ours = np.asarray(getattr(own, name), dtype=float)[[0, 10, 40]]
        assert np.asarray(getattr(found, name))[[0, 1, 3]] == pytest.approx(ours, rel=1e-9)
    assert bench.mtf(0, geometric=True).frequency.tolist() == own.frequency.tolist()


def test_a_raycrafter_that_ignores_the_frequencies_asked_for_is_refused():
    class OwnFrequencies(FakeBench):
        """A RayCrafter that chooses its frequencies where ``asked_at`` does not reach."""

        def mtf(self, index, geometric=False):
            return FakeBench.mtf(self, index, geometric=False)

    with pytest.raises(RuntimeError, match="#253"):
        at_frequencies(OwnFrequencies(), 0, np.array([0.0, 2.5]))


def test_raycrafters_own_frequencies_are_back_when_its_mtf_fails():
    """A RayCrafter that raises while the frequencies are swapped leaves its own choice of
    frequencies in place, so later analyses in the same run are RayCrafter's own."""

    class Failing(FakeBench):
        def mtf(self, index, geometric=False):
            raise ValueError("no light")

    with pytest.raises(ValueError, match="no light"):
        at_frequencies(Failing(), 0, np.array([0.0, 2.5]))
    assert raycrafter_geometric_mtf.frequencies is RAYCRAFTERS_FREQUENCIES


def test_zemaxs_mtf_text_is_read_at_its_own_frequencies(tmp_path):
    write_text_table(tmp_path, [(0.0, 1.0, 1.0), (0.5, 0.932808, -0.0779)])
    table = zemax.mtf_text(tmp_path / "geometric_mtf.txt")
    frequency, sagittal = table["Sagittal"]
    assert frequency.tolist() == [0.0, 0.5]
    assert sagittal.tolist() == [1.0, -0.0779]  # as printed: signed
    assert table["Tangential"][1][1] == pytest.approx(0.932808)


def test_the_geometric_mtf_rows():
    rows = geometric_mtf_rows(
        [
            ("0 deg", {"tangential": 0.004, "sagittal": 0.002}),
            ("1 deg", {"tangential": 0.011, "sagittal": 0.02}),
            ("2 deg", {NOT_COMPARED: NOT_YET_RUN}),
        ]
    )
    scored, waiting = rows
    assert scored["label"] == GEOMETRIC_LABEL
    assert scored["result"] == "partial" and scored["delta"] == pytest.approx(0.02)
    assert waiting["label"] == NOT_COMPARED_LABEL and waiting["result"] is None
    assert "not yet run" in waiting["note"] and "2 deg" in waiting["note"]
    # Only fields with no Zemax Geometric MTF: one row, with no verdict
    (only,) = geometric_mtf_rows([("2 deg", {NOT_COMPARED: NOT_YET_RUN})])
    assert only["result"] is None
    # RayCrafter gives none where Zemax gives one: a Fail
    (missing,) = geometric_mtf_rows([("0 deg", {"none": "no light"})])
    assert missing["result"] == "fail"
    assert geometric_mtf_rows([]) == []


def test_the_strehl_bound_is_read_from_the_results_field():
    assert strehl_bound_of(0.004) == 0.004
    assert strehl_bound_of(math.nan) is None  # the Strehl ratio was worked out
    assert strehl_bound_of(1.0) is None  # a bound of 1 says nothing (raycrafter's is_known)


@pytest.mark.parametrize(
    ("zemax_strehl", "bound", "result"),
    [
        (0.001, 0.008, "match"),  # at most the bound
        (0.008, 0.008, "match"),
        (0.012, 0.008, "partial"),  # above it, by less than S
        (0.09, 0.008, "fail"),  # above it by more than S (0.05)
    ],
)
def test_the_strehl_bound_is_scored_one_sided(zemax_strehl, bound, result):
    every_field, bounded = strehl_rows(
        [
            {"zemax": 0.5, "raycrafter": 0.5},
            {"zemax": zemax_strehl, "raycrafter_bound": bound},
        ],
        ["0 deg", "1.5 deg"],
        "",
        declined_fails=True,
    )
    assert every_field["result"] == "match"
    assert bounded["label"] == STREHL_BOUND_LABEL
    assert bounded["result"] == result
    assert bounded["delta"] == pytest.approx(max(0.0, zemax_strehl - bound))
    assert "1.5 deg: Zemax" in bounded["note"] and "≈ 0 (< 0.01)" in bounded["note"]


def test_a_geometric_mtf_that_stops_short_is_compared_as_far_as_it_goes():
    from evaluation_tools.from_raycrafter.geometric_mtf import as_far_as_given

    result = FakeBench(True).mtf(0)
    result.tangential = result.tangential.copy()
    result.tangential[-3:] = np.nan
    trimmed = as_far_as_given(result)
    assert len(trimmed.frequency) == 8 and np.isfinite(trimmed.tangential).all()
    assert len(result.frequency) == 11  # the result itself is not changed
