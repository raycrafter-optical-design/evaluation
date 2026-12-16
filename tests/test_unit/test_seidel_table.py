"""Zemax's Seidel table read surface by surface from a run's ``seidel.txt``, and the comparison
with RayCrafter's ``Bench.seidel`` (raycrafter #381)."""

import json
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools.from_zemax.zemax_seidel import parse_seidel_text, rounding_of
from evaluation_tools.pages import seidel_section

REPO = Path(__file__).resolve().parents[2]
SPHERE = REPO / "designs/from_raycrafter/curved_mirror_sphere_f5"
SPHERE_TEXT = SPHERE / "Zemax_reference_output/as_exported/seidel.txt"
# A text whose distortion in waves passes 1000, which Zemax prints to three figures.
LARGE_TEXT = REPO / "designs/from_zemax/US005899585_Example01P/Zemax_reference_output/own_fields"


def test_the_sphere_s_terms_come_from_the_waves_table_finely():
    rows = parse_seidel_text(SPHERE_TEXT.read_text(encoding="utf-8"), 0.55)
    assert [row["label"] for row in rows] == ["STO", "IMA", "TOT"]
    mirror = rows[0]
    assert mirror["comment"] == "Spherical mirror"
    # W040 = 5.681818 waves at 0.55 um: S1 = 8 x 0.00055 x 5.681818 mm
    assert mirror["S1_mm"] == pytest.approx(0.0249999992, abs=1e-12)
    assert mirror["S2_mm"] == pytest.approx(-0.0043634338, abs=1e-12)
    assert mirror["S1_printed_mm"] == 0.025
    assert mirror["S1_rounding_mm"] == pytest.approx(8 * 0.00055 * 5e-7)


def test_a_term_printed_to_three_figures_in_waves_is_taken_from_the_mm_table():
    system = json.loads((LARGE_TEXT / "system.json").read_text(encoding="utf-8"))
    wavelength = next(w["wavelength"] for w in system["wavelengths_um"] if w["primary"])
    rows = parse_seidel_text((LARGE_TEXT / "seidel.txt").read_text(encoding="utf-8"), wavelength)
    second = next(row for row in rows if row["label"] == "2")
    assert second["S5_mm"] == second["S5_printed_mm"] == -1.232747  # W311 printed -1.05E+03
    assert second["S5_rounding_mm"] == 5e-7


def test_rounding_of_a_printed_number():
    assert rounding_of("0.025000") == pytest.approx(5e-7)
    assert rounding_of("-1.05E+03") == pytest.approx(5.0)
    assert rounding_of("12") == pytest.approx(0.5)


def test_tables_that_disagree_are_refused():
    text = SPHERE_TEXT.read_text(encoding="utf-8").replace("5.681818", "5.781818", 1)
    with pytest.raises(ValueError, match="S1 of surface STO"):
        parse_seidel_text(text, 0.55)


def entry(difference_mm: float = 8e-10, signs: list[str] | None = None) -> dict:
    terms = [0.025, -0.0043634, 0.00076158, -0.00076158, 0.0]
    shifted = [terms[0] + difference_mm, *terms[1:]]
    return {
        "source": "as_exported/seidel.txt",
        "paired": True,
        "surfaces": [
            {
                "raycrafter_label": "Spherical mirror",
                "zemax_surface": "STO",
                "raycrafter_mm": terms,
                "zemax_mm": shifted,
            }
        ],
        "totals": {"raycrafter_mm": terms, "zemax_mm": shifted},
        "worst_surface_difference_mm": difference_mm,
        "worst_total_difference_mm": difference_mm,
        "opposite_signs": signs or [],
    }


def test_seidel_rows_match_within_a_micrometre_and_fail_beyond_ten():
    assert [row["result"] for row in seidel_section.seidel_rows(entry())] == ["match", "match"]
    assert [row["result"] for row in seidel_section.seidel_rows(entry(2e-6))] == ["partial"] * 2
    assert [row["result"] for row in seidel_section.seidel_rows(entry(2e-5))] == ["fail"] * 2


def test_a_sign_slip_is_named_in_the_rows():
    rows = seidel_section.seidel_rows(entry(0.05, ["S1 of Spherical mirror"]))
    assert "S1 of Spherical mirror" in rows[0]["note"]


def test_seidel_rows_before_a_run_and_when_raycrafter_declines():
    (waiting,) = seidel_section.seidel_rows({"not_run": "no Zemax Seidel table"})
    assert waiting["result"] is None
    (declined,) = seidel_section.seidel_rows({"declined": "no lens"})
    assert declined["result"] == "fail" and "no lens" in declined["note"]
    assert seidel_section.seidel_rows(None) == []


def test_the_sphere_matches_zemax_s_table_from_its_earlier_run():
    from raycrafter import Bench

    from evaluation_tools.from_raycrafter.seidel_comparison import compare_seidel

    bench = Bench(empty=True)
    bench.load_project(SPHERE / "curved_mirror_sphere_f5.raycrafter")
    result = compare_seidel(SPHERE, bench)
    assert result["source"] == "as_exported/seidel.txt" and result["paired"]
    assert result["worst_total_difference_mm"] < 1e-8
    assert np.allclose(
        result["totals"]["zemax_mm"], [0.025, -0.0043634, 0.00076158, -0.00076158, 0], atol=1e-6
    )
    assert result["opposite_signs"] == []


def test_only_designs_that_ask_are_compared_and_a_new_one_waits_for_zemax():
    from raycrafter import Bench

    from evaluation_tools.from_raycrafter.seidel_comparison import compare_seidel, opposite_signs

    variant = REPO / "designs/from_raycrafter/curved_mirror_sphere_f5_stop_at_centre"
    bench = Bench(empty=True)
    bench.load_project(variant / "curved_mirror_sphere_f5_stop_at_centre.raycrafter")
    # Zemax's run of 2026-12-16: coma, astigmatism and distortion vanish with the stop at the centre.
    found = compare_seidel(variant, bench)
    assert found["worst_total_difference_mm"] < 1e-8
    assert np.allclose(found["totals"]["zemax_mm"], [0.025, 0, 0, -0.000762, 0], atol=1e-6)
    assert compare_seidel(REPO / "designs/from_raycrafter/fold_periscope", bench) is None
    turned = np.array([-0.025, 0, 0, 0, 0])
    assert opposite_signs("M", turned, -turned, 1e-6) == ["S1 of M"]
