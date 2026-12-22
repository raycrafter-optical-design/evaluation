"""The comparison of a tilted plate in a converging beam with Zemax (raycrafter #425), and its rows.

Zemax's files are written here from RayCrafter's own numbers (a pretend run), so that what is
tested is the reading and the comparing, not Zemax."""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from raycrafter import Bench

from evaluation_tools.from_raycrafter import plate_tilt_comparison as comparison
from evaluation_tools.from_raycrafter.plate_tilt_designs import DESIGNS, FROM_RAYCRAFTER
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.pages import plate_tilt_section

# RayCrafter's readouts of a tilted plate make Optiland warn that its first-order values take it
# as straight (``plate_tilt_comparison.first_order_warning_ignored``).
pytestmark = pytest.mark.filterwarnings("ignore::optiland.paraxial_path.ParaxialDomainWarning")

DESIGN = DESIGNS[0]  # 45 degrees about y: the beam moves in x
RINGS = 20


def write_zemax_run(folder: Path, bench: Bench, chief_sign: float = 1.0, zernike_sign: float = 1.0):
    """A pretend run of Zemax on the design: RayCrafter's own numbers, in Zemax's files."""
    system = zemax.reference_folder(folder) / comparison.SYSTEM
    field_folder = system / "field_+0_deg"
    field_folder.mkdir(parents=True)
    chief_x_mm, chief_y_mm = bench.summary().chief_ray_image_mm[0]
    (system / "fields.csv").write_text(
        "field,field_x_deg,field_y_deg,chief_x_mm,chief_y_mm\n"
        f"1,0.0,0.0,{chief_sign * chief_x_mm},{chief_sign * chief_y_mm}\n",
        encoding="utf-8",
    )
    spot = bench.spots(rings=RINGS)[0]
    rows = ["field,field_x_deg,field_y_deg,px,py,X,Y,Z,L,M,N,opd,ErrorCode,vignetteCode"]
    for x_mm, y_mm in zip(spot.position_x[spot.drawn], spot.position_y[spot.drawn]):
        rows.append(f"1,0.0,0.0,0,0,{x_mm},{y_mm},0,0,0,1,0,0,0")
    (system / "rays_at_image.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    coefficients = comparison.raycrafter_zernike(bench)
    lines = [
        f"Z {number:3d}\t{zernike_sign * coefficients.get(number, 0.0):.8f}\t:\t  1"
        for number in range(1, 38)
    ]
    (field_folder / "zernike_standard.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    run = {"settings": {"sampling": {"ray_rings": RINGS}}}
    (zemax.reference_folder(folder) / "run.json").write_text(json.dumps(run), encoding="utf-8")


@pytest.fixture
def design(tmp_path):
    folder = tmp_path / DESIGN.name
    # The design without Zemax's real run, which each test writes (or not) for itself.
    source = FROM_RAYCRAFTER / DESIGN.name
    shutil.copytree(
        source, folder, ignore=shutil.ignore_patterns(zemax.reference_folder(source).name)
    )
    bench = Bench(empty=True)
    bench.load_project(str(folder / f"{DESIGN.name}.raycrafter"))
    return folder, bench


def test_a_design_that_does_not_ask_is_not_compared(design):
    folder, bench = design
    (folder / "design.json").write_text(json.dumps({"name": DESIGN.name}), encoding="utf-8")
    assert comparison.compare_plate_tilt(folder, bench) is None


def test_before_a_run_only_raycrafters_numbers_are_given(design):
    folder, bench = design
    result = comparison.compare_plate_tilt(folder, bench)
    assert "not_run" in result
    # The plate's shift: d = t sin(i) (1 - cos(i) / sqrt(n^2 - sin^2(i))), 0.670 mm for 2 mm of
    # N-BK7 at 45 degrees (n = 1.5185 at 550 nm), in x for a turn about y.
    assert result["raycrafter"]["chief_x_mm"] == pytest.approx(0.670, abs=1e-3)
    assert result["raycrafter"]["chief_y_mm"] == pytest.approx(0.0, abs=1e-9)
    assert result["raycrafter"]["x_width_mm"] > 1.5 * result["raycrafter"]["y_width_mm"]
    assert plate_tilt_section.plate_tilt_rows(result)[0]["result"] is None


def test_a_run_that_agrees_gives_matches(design):
    folder, bench = design
    write_zemax_run(folder, bench)
    result = comparison.compare_plate_tilt(folder, bench)
    assert result["chief_ray_worst_mm"] == pytest.approx(0.0, abs=1e-12)
    assert result["x_width_percent"] < 1e-6 and result["y_width_percent"] < 1e-6
    assert result["zernike_worst_waves"] == pytest.approx(0.0, abs=1e-6)
    rows = plate_tilt_section.plate_tilt_rows(result)
    assert [each["result"] for each in rows] == ["match"] * 5


def test_a_sign_slip_is_named_as_one(design):
    folder, bench = design
    write_zemax_run(folder, bench, chief_sign=-1.0, zernike_sign=-1.0)
    result = comparison.compare_plate_tilt(folder, bench)
    assert result["chief_ray_worst_mm"] > 0.6
    assert result["chief_ray_sign_turned_worst_mm"] == pytest.approx(0.0, abs=1e-12)
    assert result["zernike_sign_turned_worst_waves"] == pytest.approx(0.0, abs=1e-6)
    rows = plate_tilt_section.plate_tilt_rows(result)
    assert rows[0]["result"] == "fail" and "sign slip" in rows[0]["note"]
    assert "sign convention" in rows[-1]["note"]


def test_the_astigmatism_is_that_of_the_plate(design):
    """Third order: the line foci of a plate are (L / n)(1 - cos^2 i / cos^2 r) apart along the
    axis (L the path in the glass), which for f/9.1 is Z6 = separation / (16 F^2 sqrt(6) lambda):
    0.30 waves, against Zemax-convention Z6 of RayCrafter's system."""
    _, bench = design
    z6 = comparison.raycrafter_zernike(bench)[6]
    assert abs(z6) == pytest.approx(0.301, abs=0.005)
    assert np.isfinite(z6)


def test_the_rows_are_built_from_the_comparison_as_saved(design):
    """The page reads zemax_comparison.json, where the Zernike term numbers have become text."""
    folder, bench = design
    write_zemax_run(folder, bench)
    saved = json.loads(json.dumps(comparison.compare_plate_tilt(folder, bench)))
    rows = plate_tilt_section.plate_tilt_rows(saved)
    assert [each["result"] for each in rows] == ["match"] * 5


def test_the_gaps_round_a_tilted_plate_are_those_the_export_writes():
    """Zemax's gaps end where the turned faces cross the axis: (t / 2)(1 / cos i - 1) shorter on
    each side than the straight plate's, 0.414 mm for 2 mm at 45 degrees (the export's 43.086 mm
    in front of plate_tilt_45deg_about_y, against the project's 43.5 mm)."""
    from evaluation_tools.from_raycrafter.compare_zemax import entry_z_mm, tilted_plate_overhang_mm

    plate = {"type": "window", "front_z_mm": 150.0, "thickness_mm": 2.0, "tilt_y_deg": 45.0}
    assert tilted_plate_overhang_mm(plate) == pytest.approx(2**0.5 - 1)
    assert entry_z_mm(plate) == pytest.approx(150.0 - (2**0.5 - 1))
    assert tilted_plate_overhang_mm({**plate, "tilt_y_deg": 0.0}) == 0.0
