"""Rows scored against the exact MTF of Zemax's own rays (evaluation #265): the reference where
there is one, whatever Zemax's own curves say, and Zemax's curve elsewhere."""

from __future__ import annotations

import math

import pytest
from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.exact_mtf_comparison import against_exact
from evaluation_tools.pages import linear_mapping, zemax_spread
from evaluation_tools.pages.diffraction_rows import mtf_row_by_field, mtf_rows_by_field
from evaluation_tools.pages.mtf_reference import exact_numbers
from evaluation_tools.pages.raycrafter_image_rows import mtf_rows
from evaluation_tools.pages.rows import summary_of

EXACT = {
    "tangential": 0.0014,
    "sagittal": 0.0012,
    "zemax_fft": 0.0100,
    "zemax_huygens": 0.0063,
    "converged_to": 1e-5,
    "every_ray_the_same": 0.002,
}
REFUSED = {"not_computed": "the image surface is not flat", "refused_by": "curved image"}


def field(name: str = "0 deg", exact: dict | None = None, **changed) -> dict:
    """One field of a row: RayCrafter 0.0083 from the Huygens MTF, a Partial."""
    entry = {"field": name, "difference": 0.012, "residual": 0.0, "huygens_difference": 0.0083}
    return entry | {"fft_vs_huygens": 0.004} | exact_numbers(exact) | changed


def test_the_exact_mtf_decides_and_zemax_s_figures_are_shown() -> None:
    row = mtf_row_by_field("MTF", [field(exact=EXACT)])
    assert row["result"] == "match" and row["delta"] == 0.0014
    shown = summary_of(row["note"])
    assert "1 field against the exact MTF of Zemax's rays" in shown
    assert "its Huygens MTF 0.0063 off" in shown
    assert "FFT MTF 0.0100" in row["note"]
    assert "0.0083" in row["note"]  # RayCrafter's difference from Zemax's own MTF


def test_a_difference_from_the_exact_mtf_is_never_excused() -> None:
    """Zemax's two methods far apart, an uneven pupil: rules for a reference in doubt."""
    exact = EXACT | {"tangential": 0.045}
    doubtful = {"fft_vs_huygens": 0.2, "density_spread": 9.0, "outside_range": 0.0, "residual": 0.3}
    rows = mtf_rows_by_field("MTF", [field(exact=exact, **doubtful)])
    assert [row["result"] for row in rows] == ["fail"]
    assert rows[0]["exact_unmatched"]


def test_it_is_used_where_zemax_s_own_curve_matches_too() -> None:
    row = mtf_row_by_field(
        "MTF", [field(exact=EXACT | {"sagittal": 0.006}, huygens_difference=0.001)]
    )
    assert row["result"] == "partial"


def test_a_curve_with_a_hole_fails() -> None:
    row = mtf_row_by_field(
        "MTF", [field(exact=EXACT | {"tangential": math.nan, "sagittal": math.nan})]
    )
    assert row["result"] == "fail"


def test_a_refused_field_keeps_zemax_s_curve_and_says_why() -> None:
    row = mtf_row_by_field("MTF", [field(exact=EXACT), field("5 deg", REFUSED)])
    assert row["result"] == "partial" and row["delta"] == 0.0083
    assert "1 against Zemax's own (curved image)" in summary_of(row["note"])
    assert "No exact MTF at 5 deg: the image surface is not flat" in row["note"]


def test_zemax_s_fft_shortcut_does_not_excuse_a_difference_from_its_rays() -> None:
    """Route (c) of evaluation #160 is for a difference from Zemax's FFT MTF."""
    design = "fold_one_up"
    entry = {"tangential": 0.0099, "sagittal": 0.001, "frequencies_compared": 100}
    results = {
        "field_unit": "deg",
        "fields": [
            {
                "field": 2.0,
                "mtf": entry,
                "all_wavelengths_mtf": entry,
                "pupil_mapping_residual": 0.01,
            }
        ],
    }
    against_fft = mtf_rows(results["fields"], afocal=False)
    assert linear_mapping.annotate_rows(against_fft, design, results)[0]["result"] == "match"
    entry["exact"] = EXACT | {"tangential": 0.0099}
    against_exact = mtf_rows(results["fields"], afocal=False)
    assert linear_mapping.annotate_rows(against_exact, design, results)[0]["result"] == "partial"


def test_zemax_s_two_curves_do_not_disagree_where_the_exact_one_is_the_reference() -> None:
    azimuths = {"tangential": 0.05, "sagittal": 0.05}
    mtf = azimuths | {"huygens": azimuths, "zemax_fft_vs_huygens": {"a": 0.09}}
    mtf |= {"zemax_two_methods": {"tangential": {"gap": 0.09}}}
    results = {"field_unit": "deg", "fields": [{"field": 0.0, "mtf": mtf}]}
    assert zemax_spread.fields_of(results)[0]["mtf"]
    mtf["exact"] = EXACT
    assert zemax_spread.fields_of(results)[0]["mtf"] is None


@pytest.mark.parametrize(("moved_mm", "matches"), [(0.0, True), (0.001, False)])
def test_a_fault_put_into_raycrafter_shows(moved_mm: float, matches: bool) -> None:
    """RayCrafter's image plane 1 um out, on an f/2 asphere: about a sixteenth of a wave."""
    design = REPO_ROOT / "designs/from_raycrafter/asphere_AL2550G"
    details = design / "Zemax_reference_output/as_exported/field_+1_deg"
    bench = Bench()
    bench.load_project(design / f"{design.name}.raycrafter")
    if moved_mm:
        bench.set_image_z(bench.image_z_mm + moved_mm)
    fft, _ = zemax.mtf_to_compare(details, "fft")
    found = against_exact(bench.mtf(1), details, fft)
    assert "tangential" in found, found
    row = mtf_row_by_field("MTF", [field(exact=found)])
    assert (row["result"] == "match") is matches
