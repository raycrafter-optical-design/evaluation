"""RayCrafter's geometric MTF only against Zemax's Geometric MTF, and its Strehl bound scored
one-sided (raycrafter #551; evaluation #225, WP8)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.geometric_mtf import (
    GEOMETRIC_INSTEAD,
    NOT_COMPARED,
    NOT_MULTIPLIED,
    NOT_YET_RUN,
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


class FakeResult:
    """What the comparisons read of RayCrafter's MTF."""

    def __init__(self, **values):
        self.__dict__.update(values)


class FakeBench:
    """A RayCrafter whose MTF falls linearly to 0 at 10 cycles/mm. ``too_aberrated``: its MTF
    is then its geometric one even when the diffraction MTF is asked for (raycrafter #551)."""

    def __init__(self, too_aberrated: bool = False):
        self.too_aberrated = too_aberrated

    def mtf(self, index, geometric=False):
        frequency = np.linspace(0.0, 10.0, 11)
        values = 1.0 - frequency / 10.0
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


def test_raycrafters_geometric_mtf_is_scored_against_zemaxs_geometric_mtf(tmp_path):
    from evaluation_tools.from_zemax.compare_raycrafter import compare_geometric_mtf

    def entry(bench, settings, gave):
        return geometric_mtf_entry(bench, 1, tmp_path, settings, gave, compare_geometric_mtf)

    # No Zemax Geometric MTF: nothing where RayCrafter gave its diffraction MTF, and "not yet
    # run" where it gave its geometric one
    assert entry(FakeBench(), MULTIPLIED, False) == {}
    assert entry(FakeBench(True), MULTIPLIED, True) == {}  # Zemax made no MTF at all here
    write_curves(tmp_path, 0.0, "fft_mtf_curves.csv")
    assert entry(FakeBench(True), MULTIPLIED, True) == {NOT_COMPARED: NOT_YET_RUN}
    write_curves(tmp_path, 0.02)
    found = entry(FakeBench(), MULTIPLIED, False)
    assert found == pytest.approx({"tangential": 0.02, "sagittal": 0.02})
    # Zemax's made without "Multiply by diffraction limit" is not RayCrafter's quantity
    assert entry(FakeBench(), {"sampling": {"geometric_mtf": True}}, False) == {}
    assert entry(FakeBench(True), {"sampling": {"geometric_mtf": True}}, True) == {
        NOT_COMPARED: NOT_MULTIPLIED
    }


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
