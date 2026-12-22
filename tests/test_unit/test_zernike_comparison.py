"""RayCrafter's Zernike terms against Zemax's Zernike Standard Coefficients (raycrafter #504):
the comparison of each field, and the page's rows."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from latest_zemax_output import latest_zemax_output

from evaluation_tools.from_raycrafter.zernike_comparison import compare_zernike
from evaluation_tools.from_zemax.zemax_reference import zernike_coefficients
from evaluation_tools.pages import zernike_section

REPO = Path(__file__).resolve().parents[2]
BICONVEX = REPO / "designs/from_raycrafter/100mm_TL_biconvex_obj_at_infinity"
FOLDER = latest_zemax_output(BICONVEX) / "as_exported"


class FakeBench:
    """``Bench.zernike`` giving set terms for some fields and refusing the others."""

    def __init__(self, terms: dict[int, list[float]]) -> None:
        self.terms = terms

    def zernike(self, index: int) -> SimpleNamespace:
        if index not in self.terms:
            return SimpleNamespace(unavailable_reason="Zernike terms need the whole pupil")
        return SimpleNamespace(
            unavailable_reason="", coefficients_waves=self.terms[index], rms_waves=1.0
        )


def fake_comparison(terms: dict[int, list[float]]) -> SimpleNamespace:
    """The biconvex design's fields and Zemax folders, with a fake bench."""
    values = [0.0, 0.5, 1.0, 2.0]
    labels = ["+0", "+0p5", "+1", "+2"]
    return SimpleNamespace(
        field_values=values,
        unit="deg",
        bench=FakeBench(terms),
        details=lambda index: FOLDER / f"field_{labels[index]}_deg",
    )


def zemax_terms(label: str) -> list[float]:
    return zernike_coefficients(FOLDER / f"field_{label}_deg/zernike_standard.txt")[:21].tolist()


def test_zemaxs_own_terms_match_and_piston_is_not_scored():
    ours = zemax_terms("+0")
    ours[0] += 5.0  # piston is listed, not scored
    ours[10] += 0.002  # Z11
    entries = compare_zernike(fake_comparison({0: ours}))
    assert len(entries) == 4
    first = entries[0]
    assert first["field"] == "0 deg"
    assert first["source"] == "as_exported/field_+0_deg/zernike_standard.txt"
    assert first["zemax_waves"][3] == pytest.approx(-22.14878508)
    assert first["zemax_rms_waves"] == pytest.approx(24.05, abs=0.01)
    assert first["worst_term"] == 11
    assert first["worst_difference_waves"] == pytest.approx(0.002)
    assert all("declined" in entry for entry in entries[1:])


def test_the_rows_score_the_worst_term_and_list_refused_fields_uncounted():
    entries = compare_zernike(fake_comparison({0: zemax_terms("+0"), 3: zemax_terms("+2")}))
    rows = zernike_section.zernike_rows(entries)
    assert [entry["label"] for entry in rows] == [zernike_section.TERMS, zernike_section.REFUSED]
    assert rows[0]["result"] == "match"
    assert rows[1]["result"] is None  # not compared, not counted
    assert "2 of 4 fields" in rows[1]["note"]
    assert zernike_section.zernike_rows([]) == []


def test_a_difference_beyond_one_percent_of_the_largest_term_fails():
    ours = zemax_terms("+2")
    ours[6] += 0.5  # Z7, coma; the largest term (Z4) is about 22 waves, so 1 % is 0.22
    rows = zernike_section.zernike_rows(compare_zernike(fake_comparison({3: ours})))
    assert rows[0]["result"] == "fail"
    assert "Z7 at 2 deg" in rows[0]["note"]


def test_a_large_wavefront_fails_only_beyond_one_percent_of_its_largest_term():
    ours = zemax_terms("+0")  # Z4 is -22.1 waves: 1 % is 0.22
    ours[3] += 0.1
    rows = zernike_section.zernike_rows(compare_zernike(fake_comparison({0: ours})))
    assert rows[0]["result"] == "partial"
    assert "within 1 % of the field's largest Zemax term" in rows[0]["note"]
    ours[3] += 0.2
    rows = zernike_section.zernike_rows(compare_zernike(fake_comparison({0: ours})))
    assert rows[0]["result"] == "fail"
