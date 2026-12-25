"""The comparison of RayCrafter's Seidel coefficients of designs with an ideal lens against
Zemax's Seidel Coefficients window (raycrafter #232, part 3), and its rows.

Zemax's text is written here in the format of the earlier runs' ``seidel.txt`` from numbers
chosen for the test (a pretend run), and RayCrafter's result is a stand-in with the attributes
the comparison reads, so that what is tested is the reading and the comparing, not either
program. The pretend text follows the real ones in every earlier run (checked against
``designs/from_raycrafter/curved_mirror_sphere_f5``); whether Zemax's text for a design with a
Paraxial surface reads the same is not yet known (no run of the new designs)."""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter import seidel_ideal_comparison as comparison
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_seidel import WAVE_FACTORS, parse_seidel_text
from evaluation_tools.pages import seidel_ideal_section, tolerances

WAVELENGTH_UM = 0.5876
# LA1509-A's two surfaces (S1 to S5, CL, CT; mm) and an ideal lens after them: the numbers that
# RayCrafter's branch with ideal-lens Seidel terms gives for seidel_singlet_then_ideal.
FRONT = [2.130079e-3, 9.58367e-4, 4.311892e-4, 6.540272e-4, 4.882614e-4, 0.0, 0.0]
BACK = [7.22388e-4, -6.289055e-4, 5.475203e-4, 0.0, -4.76667e-4, 0.0, 0.0]
IDEAL = [0.0] * 7
LABELS = ["LA1509-A front", "LA1509-A back", "Paraxial f=+150 mm"]
DESIGNS = [
    "seidel_singlet_then_ideal",
    "seidel_ideal_stop_then_singlet",
    "seidel_ideal_into_water",
]


def printed(value: float) -> str:
    """A number as Zemax prints it: six decimals."""
    return f"{value:.6f}"


def zemax_text(rows: list[tuple[str, list[float], str]]) -> str:
    """A Seidel Coefficients text of the format Zemax writes (tabs), from (label, S1 to S5 and
    CL and CT in mm, comment) rows, the totals added; the waves table follows from the mm one."""
    total = np.sum([terms for _, terms, _ in rows], axis=0)
    rows = [*rows, ("IMA", [0.0] * 7, ""), ("TOT", list(total), "")]
    millimetres, waves = [], []
    for label, terms, comment in rows:
        millimetres.append(
            f"{label}\t" + "\t".join(f"{printed(value):>12}" for value in terms) + f"\t{comment}"
        )
        in_waves = [
            value / (factor * WAVELENGTH_UM * 1e-3) for value, factor in zip(terms, WAVE_FACTORS)
        ]
        in_waves += [0.0, 0.0]  # W020 and W111 are not read
        waves.append(
            f"{label}\t" + "\t".join(f"{printed(value):>12}" for value in in_waves) + f"\t{comment}"
        )
    header = "Surf\t SPHA  S1\t COMA  S2\t ASTI  S3\t FCUR  S4\t DIST  S5\t CLA (CL)\t CTR (CT)"
    waves_header = "Surf\t W040\t W131\t W222\t W220P\t W311\t W020\t W111"
    return (
        "Listing of Aberration Coefficient Data\n\nFile : x.zmx\n\n"
        "Surface 3 is an unsupported type and may invalidate the results.\n"
        "Seidel Aberration Coefficients:\n\n"
        + header
        + "\n"
        + "\n".join(millimetres)
        + "\n\nSeidel Aberration Coefficients in Waves:\n\n"
        + waves_header
        + "\n"
        + "\n".join(waves)
        + "\n"
    )


def write_run(design_dir: Path, rows: list[tuple[str, list[float], str]]) -> None:
    """Write a design folder with the design.json that asks and a pretend Zemax run."""
    (design_dir).mkdir(parents=True, exist_ok=True)
    (design_dir / "design.json").write_text(json.dumps({"compare_seidel_ideal": True}))
    system = zemax.reference_folder(design_dir) / "as_exported"
    system.mkdir(parents=True)
    (system / "system.json").write_text(
        json.dumps({"wavelengths_um": [{"wavelength": WAVELENGTH_UM, "primary": True}]})
    )
    (system / "seidel.txt").write_text(zemax_text(rows), encoding="utf-8")


def raycrafter_result(rows: list[list[float]], labels: list[str] = LABELS) -> SimpleNamespace:
    """What ``Bench.seidel`` gives that the comparison reads."""
    return SimpleNamespace(
        unavailable_reason="",
        surface_labels=labels,
        terms=np.array(rows),
        wavelength_nm=WAVELENGTH_UM * 1e3,
    )


def bench_giving(result: SimpleNamespace) -> SimpleNamespace:
    """A stand-in for a Bench whose ``seidel`` gives ``result``."""
    return SimpleNamespace(seidel=lambda field_index: result)


def zemax_rows_of(front=FRONT, back=BACK, ideal=IDEAL) -> list[tuple[str, list[float], str]]:
    return [
        ("STO", list(front), "LA1509-A"),
        ("2", list(back), ""),
        ("3", list(ideal), "paraxial"),
    ]


def test_zemax_s_colour_terms_are_read_from_the_mm_table():
    rows = parse_seidel_text(
        zemax_text([("STO", [0.001] * 5 + [-0.001121, 0.000042], "")]), WAVELENGTH_UM
    )
    assert rows[0]["CL_mm"] == pytest.approx(-0.001121)
    assert rows[0]["CT_mm"] == pytest.approx(0.000042)
    assert rows[0]["CL_rounding_mm"] == pytest.approx(5e-7)


def test_a_run_that_agrees_matches_and_the_paraxial_row_is_reported_apart(tmp_path):
    write_run(tmp_path, zemax_rows_of())
    result = comparison.compare_seidel_ideal(
        tmp_path, bench_giving(raycrafter_result([FRONT, BACK, IDEAL]))
    )
    assert result["paired"] and result["sign_slips"] == []
    assert result["worst_surface_in_allowances"] <= 1.0
    assert result["sums_real"]["difference_in_allowances"] <= 1.0
    assert result["sums_all"]["difference_in_allowances"] <= 1.0
    assert [entry["raycrafter_label"] for entry in result["paraxial"]] == ["Paraxial f=+150 mm"]
    assert len(result["surfaces"]) == 2
    assert "unsupported" in result["warning"]
    rows = seidel_ideal_section.seidel_ideal_rows(result)
    assert [row["result"] for row in rows] == ["match", "match", "match", None]
    assert "prints 0 in every term" in rows[-1]["note"]


def test_a_nonzero_paraxial_row_is_named_and_spoils_only_the_sums_as_printed(tmp_path):
    zemax_ideal = [0.0, 0.0, 0.0, 0.0, 0.0, 0.00112, 0.0]
    write_run(tmp_path, zemax_rows_of(ideal=zemax_ideal))
    result = comparison.compare_seidel_ideal(
        tmp_path, bench_giving(raycrafter_result([FRONT, BACK, IDEAL]))
    )
    assert result["sums_real"]["difference_in_allowances"] <= 1.0
    assert result["sums_all"]["difference_in_allowances"] > 10.0
    rows = seidel_ideal_section.seidel_ideal_rows(result)
    assert [row["result"] for row in rows] == ["match", "match", "fail", None]
    assert "is not zero" in rows[-1]["note"] and "not a failure" in rows[-1]["note"]


def test_colour_that_zemax_leaves_out_of_a_paraxial_row_is_not_scored(tmp_path):
    # seidel_ideal_into_water: RayCrafter's ideal lens has the colour of the water behind it;
    # Zemax prints 0 for the Paraxial surface, an unsupported type (raycrafter #232).
    ours_ideal = [0.0, 0.0, 0.0, 0.0, 0.0, 0.00112, 0.0]
    write_run(tmp_path, zemax_rows_of())
    result = comparison.compare_seidel_ideal(
        tmp_path, bench_giving(raycrafter_result([FRONT, BACK, ours_ideal]))
    )
    assert result["sums_all"]["difference_in_allowances"] > 10.0
    rows = seidel_ideal_section.seidel_ideal_rows(result)
    assert [row["result"] for row in rows] == ["match", "match", None, None]
    assert "Not scored" in rows[2]["note"]
    assert "leaves out" in rows[-1]["note"]


def test_a_real_surface_off_by_2_percent_fails_the_one_percent_limit(tmp_path):
    off = [FRONT[0] * 1.02, *FRONT[1:]]
    write_run(tmp_path, zemax_rows_of(front=off))
    result = comparison.compare_seidel_ideal(
        tmp_path, bench_giving(raycrafter_result([FRONT, BACK, IDEAL]))
    )
    assert 1.0 < result["worst_surface_in_allowances"] < 10.0
    assert tolerances.SEIDEL_IDEAL.match == 1.0


def test_a_tiny_term_is_allowed_one_micrometre_whatever_its_size():
    ours = np.array([2e-7, 0, 0, 0, 0, 0, 0])
    theirs = np.array([-6e-7, 0, 0, 0, 0, 0, 0])  # 8e-7 apart: within 1e-6
    assert comparison.difference_in_allowances(ours, theirs) < 1.0


def test_a_term_with_zemax_s_sign_turned_over_is_a_sign_slip_not_a_match(tmp_path):
    flipped = [FRONT[0], -FRONT[1], *FRONT[2:]]
    write_run(tmp_path, zemax_rows_of(front=flipped))
    result = comparison.compare_seidel_ideal(
        tmp_path, bench_giving(raycrafter_result([FRONT, BACK, IDEAL]))
    )
    assert "S2 of LA1509-A front" in result["sign_slips"]
    rows = seidel_ideal_section.seidel_ideal_rows(result)
    assert rows[0]["result"] == "fail"


def test_a_colour_term_with_the_opposite_sign_is_named(tmp_path):
    ideal_ours = [0.0] * 5 + [-0.00112, 0.0]
    ideal_zemax = [0.0] * 5 + [0.00112, 0.0]
    write_run(tmp_path, zemax_rows_of(ideal=ideal_zemax))
    result = comparison.compare_seidel_ideal(
        tmp_path, bench_giving(raycrafter_result([FRONT, BACK, ideal_ours]))
    )
    assert "CL of the sums as printed" in result["sign_slips"]


def test_rows_that_cannot_be_paired_compare_only_the_sums(tmp_path):
    write_run(tmp_path, zemax_rows_of()[:2])
    result = comparison.compare_seidel_ideal(
        tmp_path, bench_giving(raycrafter_result([FRONT, BACK, IDEAL]))
    )
    assert not result["paired"] and "only the sums" in result["pairing"]
    rows = seidel_ideal_section.seidel_ideal_rows(result)
    assert rows[0]["result"] == "fail" and rows[1]["label"] == seidel_ideal_section.SUMS_ALL


def test_before_a_run_and_when_raycrafter_declines(tmp_path):
    tmp_path.joinpath("design.json").write_text(json.dumps({"compare_seidel_ideal": True}))
    bench = bench_giving(raycrafter_result([FRONT, BACK, IDEAL]))
    waiting = comparison.compare_seidel_ideal(tmp_path, bench)
    assert [row["result"] for row in seidel_ideal_section.seidel_ideal_rows(waiting)] == [None]
    refused = SimpleNamespace(unavailable_reason="an ideal lens")
    declined = comparison.compare_seidel_ideal(tmp_path, bench_giving(refused))
    (row,) = seidel_ideal_section.seidel_ideal_rows(declined)
    assert row["result"] == "fail" and "an ideal lens" in row["note"]
    assert seidel_ideal_section.seidel_ideal_rows(None) == []


def test_only_designs_that_ask_are_compared(tmp_path):
    assert comparison.compare_seidel_ideal(tmp_path, bench_giving(raycrafter_result([]))) is None


@pytest.mark.parametrize("name", DESIGNS)
def test_the_designs_ask_and_their_exports_write_the_ideal_lens_as_paraxial_with_the_stop_on_it(
    name,
):
    folder = REPO_ROOT / "designs" / "from_raycrafter" / name
    assert comparison.asks_for_ideal_seidel(folder)
    blocks = (folder / f"{name}.zmx").read_text(encoding="utf-8").split("SURF ")[1:]
    types = [block.split("TYPE ")[1].split()[0] for block in blocks]
    stop_surfaces = [int(block.split()[0]) for block in blocks if "  STOP" in block]
    assert "PARAXIAL" in types
    # The stop is surface 1: the singlet's front, or the ideal lens itself where it is first.
    assert stop_surfaces == [1]
    assert (types[1] == "PARAXIAL") == (name != "seidel_singlet_then_ideal")


def write_stop_in_air_run(design_dir: Path, stop_terms: list[float]) -> None:
    """A run of a beam in front of a singlet: the flat stop at the source plane (surface 1, air on
    both sides), the singlet (2 and 3) and the image, as the vergent-beam designs export."""
    rows = [("STO", stop_terms, ""), ("2", list(FRONT), "LA1509-A"), ("3", list(BACK), "")]
    write_run(design_dir, rows)

    def surface(number: int, radius: float | None, material: str = "", stop: bool = False):
        return {
            "surface": number,
            "type": "Standard",
            "radius_mm": radius,
            "material": material,
            "index": 1.5168 if material else 1.0,
            "is_stop": stop,
        }

    surfaces = [surface(0, None), surface(1, None, stop=True), surface(2, 51.51, "N-BK7")]
    surfaces += [surface(3, None), surface(4, None)]
    path = zemax.reference_folder(design_dir) / "as_exported" / "system.json"
    description = json.loads(path.read_text()) | {"surfaces": surfaces}
    path.write_text(json.dumps(description))


def singlet_rows(design_dir: Path, ours: list[list[float]]) -> list[dict]:
    result = comparison.compare_seidel_ideal(
        design_dir, bench_giving(raycrafter_result(ours, LABELS[:2]))
    )
    return seidel_ideal_section.seidel_ideal_rows(result)


def test_a_flat_stop_in_air_is_left_out_and_the_lens_surfaces_are_paired(tmp_path):
    write_stop_in_air_run(tmp_path, [0.0] * 7)
    result = comparison.compare_seidel_ideal(
        tmp_path, bench_giving(raycrafter_result([FRONT, BACK], LABELS[:2]))
    )
    assert result["left_out"] == ["STO"] and result["paired"] and not result["ideal_lens"]
    assert [entry["zemax_surface"] for entry in result["surfaces"]] == ["2", "3"]
    rows = seidel_ideal_section.seidel_ideal_rows(result)
    # No ideal lens: no rows of Paraxial surfaces, and nothing called an ideal-lens design.
    assert [(row["label"], row["result"]) for row in rows] == [
        (seidel_ideal_section.LENS_SURFACES, "match"),
        (seidel_ideal_section.LENS_SUMS, "match"),
    ]
    assert "STO" in rows[0]["note"]


@pytest.mark.parametrize("term", range(7))
def test_one_surface_s_term_changed_still_fails_with_the_stop_left_out(tmp_path, term):
    write_stop_in_air_run(tmp_path, [0.0] * 7)
    # The back surface's term off, and the front's by as much the other way: the sums agree.
    front, back = list(FRONT), list(BACK)
    front[term] += 1e-4
    back[term] -= 1e-4
    surfaces_row, sums_row = singlet_rows(tmp_path, [front, back])
    assert surfaces_row["result"] == "fail" and "the worst term" in surfaces_row["note"]
    assert sums_row["result"] == "match"


def test_two_surfaces_swapped_fail_though_the_sums_agree(tmp_path):
    write_stop_in_air_run(tmp_path, [0.0] * 7)
    surfaces_row, sums_row = singlet_rows(tmp_path, [BACK, FRONT])
    assert surfaces_row["result"] == "fail" and sums_row["result"] == "match"


def test_a_flat_stop_with_a_term_that_is_not_zero_is_not_left_out(tmp_path):
    write_stop_in_air_run(tmp_path, [1e-4] + [0.0] * 6)
    surfaces_row, sums_row = singlet_rows(tmp_path, [FRONT, BACK])
    assert surfaces_row["result"] == "fail" and "only the sums" in surfaces_row["note"]
    assert sums_row["result"] != "match"


def test_only_flat_standard_surfaces_in_air_are_left_out():
    def surface(number, kind="Standard", radius=None, material="", index=1.0):
        return {
            "surface": number,
            "type": kind,
            "radius_mm": radius,
            "material": material,
            "index": index,
            "is_stop": False,
        }

    surfaces = [
        surface(0),
        surface(1, kind="Paraxial"),  # RayCrafter has a row for an ideal lens
        surface(2, radius=50.0),  # curved
        surface(3, material="N-BK7", index=1.52),  # a lens's flat front
        surface(4),  # its flat back
        surface(5, material="MIRROR"),
        surface(6),  # behind the mirror's row
        surface(7),  # flat, in air
        surface(8),  # the image
    ]
    assert comparison.flat_surfaces_in_air({"surfaces": surfaces}) == {"7", "8"}
