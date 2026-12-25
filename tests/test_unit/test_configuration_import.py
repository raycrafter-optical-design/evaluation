"""The Zemax check of raycrafter #524 (one configuration of a multi-configuration file): its two
files, and its three checks on made-up Zemax output. No Zemax is run; a person runs it."""

import csv
import json
import re
from types import SimpleNamespace

import pytest
from raycrafter.core.zmx_configurations import read_configurations, with_configuration
from raycrafter.core.zmx_errors import read_zmx_text

from evaluation_tools.from_zemax import configuration_import
from evaluation_tools.from_zemax.configuration_import import (
    DOUBLE_PASS,
    FROM_ZEMAX,
    OUTPUT,
    ZERO_BASED_IN_ZOS_API,
    applied_value,
    check_design,
    pickups_of,
    raycrafter_numbers,
    report,
    saved_copy_check,
)

# The two probes written to use every operand (configuration_designs.py)
DESIGNS = ("configurations_two_lenses", "configurations_tilted_model_glass_plate")
# Every operand RayCrafter's import writes (raycrafter.core.zmx_configurations).
OPERANDS = {"THIC", "CRVT", "CONN", "GLSS", "MIND", "MABB", "SDIA", "PRAM", "APER"}
OPERANDS |= {"XFIE", "YFIE", "WAVE"}


def design_text(design: str) -> str:
    """A design's committed file."""
    return read_zmx_text(FROM_ZEMAX / design / f"{design}.zmx")


def test_the_two_files_use_every_operand_the_import_writes_and_can_be_chosen():
    used = set()
    for design in DESIGNS:
        configurations = read_configurations(design_text(design))
        assert configurations.count == 3 and configurations.active == 1
        assert configurations.can_choose  # not a scan: a configuration can be imported
        used |= {row.operand for row in configurations.rows}
    assert used == OPERANDS


def test_every_row_has_a_value_of_its_own_in_each_configuration():
    for design in DESIGNS:
        configurations = read_configurations(design_text(design))
        for target in {row.target for row in configurations.rows}:
            values = {configurations.values_of(k)[target].value_text for k in (1, 2, 3)}
            assert len(values) == 3, target


# ------------------------------------------------------------- made-up Zemax output ---
def surface_blocks(text: str) -> list[str]:
    """The ``SURF`` blocks of a file's text, in order."""
    return re.split(r"(?m)^(?=SURF \d+\n)", text.split("\nMNUM")[0])[1:]


def words_of(block: str, keyword: str) -> list[list[str]]:
    """The words after ``keyword`` of each of a block's lines that start with it."""
    return [line.split()[1:] for line in block.splitlines() if line.split()[:1] == [keyword]]


def system_from_text(text: str) -> dict:
    """``system.json`` as Zemax would write it for the file's text as it is (a Zemax that applies
    every row as RayCrafter's import writes it into the text)."""
    header = text.split("\nSURF 0")[0]
    surfaces, breaks = [], {}
    for number, block in enumerate(surface_blocks(text)):
        curvature = float(words_of(block, "CURV")[0][0])
        thickness = words_of(block, "DISZ")[0][0]
        glass = (words_of(block, "GLAS") or [[""]])[0]
        surface = {
            "surface": number,
            "type": "Coordinate Break" if "TYPE COORDBRK" in block else "Standard",
            "radius_mm": None if curvature == 0.0 else 1.0 / curvature,
            "thickness_mm": None if thickness == "INFINITY" else float(thickness),
            "conic": float((words_of(block, "CONI") or [["0"]])[0][0]),
            "material": "" if glass[0] == "___BLANK" else glass[0],
            "semi_diameter_mm": float(words_of(block, "DIAM")[0][0])
            if words_of(block, "DIAM")
            else None,
        }
        if glass[0] == "___BLANK":
            surface["model_nd"], surface["model_vd"] = float(glass[3]), float(glass[4])
        if surface["type"] == "Coordinate Break":
            parameters = {int(w[0]): float(w[1]) for w in words_of(block, "PARM")}
            breaks[str(number)] = [parameters.get(p, 0.0) for p in range(1, 7)]
        surfaces.append(surface)
    xs = [float(value) for value in words_of(header, "XFLN")[0]]
    ys = [float(value) for value in words_of(header, "YFLN")[0]]
    return {
        "aperture_value": float(words_of(header, "ENPD")[0][0]),
        "fields": [{"x": x, "y": y} for x, y in zip(xs, ys, strict=True)],
        "wavelengths_um": [
            {"wavelength": float(w[1]), "primary": True} for w in words_of(header, "WAVM")
        ],
        "surfaces": surfaces,
        "coordinate_break_parameters": breaks,
    }


def editor_as_reported(text: str) -> list[dict]:
    """``system.json``'s ``configurations``: each operand and its cell in each configuration,
    as Zemax reports them (text, nine significant figures): a field's or wavelength's number
    from 0, as the ZOS-API gives it (Zemax run of 2026-12-24)."""
    configurations = read_configurations(text)
    found = {}
    for row in configurations.rows:
        second = row.second_number if row.operand == "PRAM" else 0
        first = row.first_number - (row.operand in ZERO_BASED_IN_ZOS_API)
        entry = found.setdefault(
            row.target,
            {"operand": row.operand, "parameters": [first, second], "values": []},
        )
        cell = row.value_text if row.operand == "GLSS" else f"{row.value:.8E}"
        entry["values"].append(cell)
    return list(found.values())


def fake_run(design: str, folder, applied=None) -> None:
    """A run of ``own_fields_configurations`` in ``folder``: each configuration's system as
    RayCrafter's import writes it (changed by ``applied(configuration, system)`` if given), and
    RayCrafter's own numbers as Zemax's."""
    text = design_text(design)
    folder.mkdir(parents=True)
    rows = []
    for configuration in (1, 2, 3):
        system = system_from_text(with_configuration(text, configuration)[0])
        if applied:
            applied(configuration, system)
        (folder / f"configuration_{configuration}").mkdir()
        (folder / f"configuration_{configuration}" / "system.json").write_text(json.dumps(system))
        zmx = FROM_ZEMAX / design / f"{design}.zmx"
        for field, ours in enumerate(raycrafter_numbers(zmx, configuration), start=1):
            rows.append(
                {
                    "configuration": configuration,
                    "field": field,
                    "field_x_deg": ours["field_x_deg"],
                    "field_y_deg": ours["field_y_deg"],
                    "wavelength_um": ours["wavelength_um"],
                    "entrance_pupil_diameter_mm": ours["entrance_pupil_diameter_mm"],
                    "effective_focal_length_mm": ours["effective_focal_length_mm"],
                    "chief_x_mm": ours["chief_x_mm"],
                    "chief_y_mm": ours["chief_y_mm"],
                    "rms_spot_centroid_mm": ours["rms_spot_mm"],
                }
            )
    with (folder / "configurations.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (folder / "system.json").write_text(json.dumps({"configurations": editor_as_reported(text)}))
    (folder / "saved_by_zemax.zmx").write_text(text)


@pytest.fixture
def designs_in(tmp_path, monkeypatch):
    """The designs' files copied to a folder of made-up runs."""
    for design in DESIGNS:
        (tmp_path / design).mkdir()
        source = FROM_ZEMAX / design / f"{design}.zmx"
        (tmp_path / design / source.name).write_text(source.read_text())
    monkeypatch.setattr(configuration_import, "FROM_ZEMAX", tmp_path)
    return tmp_path


@pytest.mark.parametrize("design", DESIGNS)
def test_a_zemax_that_reads_every_row_as_raycrafter_passes(designs_in, design):
    fake_run(design, designs_in / design / OUTPUT)
    result = check_design(design)
    assert result["pass"] == {"rows_as_applied": True, "numbers": True, "saved_copy": True}
    # Every row of every configuration, and a pickup in each, was checked.
    rows = len(read_configurations(design_text(design)).rows)
    assert len(result["rows_as_applied"]) == rows + 3
    assert "FAIL" not in report(result)


def test_a_row_zemax_puts_on_another_surface_fails(designs_in):
    design = "configurations_two_lenses"

    def bend_the_front(configuration, system):
        """A Zemax that takes CRVT 6 for the singlet's front, not its back."""
        back = system["surfaces"][6]
        system["surfaces"][5]["radius_mm"], back["radius_mm"] = back["radius_mm"], None

    fake_run(design, designs_in / design / OUTPUT, applied=bend_the_front)
    result = check_design(design)
    assert not result["pass"]["rows_as_applied"]
    assert "FAIL configuration 2 CRVT 6" in report(result)


def test_a_pickup_zemax_does_not_follow_fails(designs_in):
    design = "configurations_tilted_model_glass_plate"

    def keep_the_return_tilt(configuration, system):
        """A Zemax that leaves the return break's tilt as saved (-10 degrees)."""
        system["coordinate_break_parameters"]["7"][2] = -10.0

    fake_run(design, designs_in / design / OUTPUT, applied=keep_the_return_tilt)
    applied = check_design(design)["rows_as_applied"]
    failed = [each for each in applied if not each["pass"]]
    assert [each["configuration"] for each in failed] == [2, 3]
    assert all(each["row"].startswith("PPAR") for each in failed)


def test_numbers_far_from_zemaxs_fail(designs_in):
    design = "configurations_two_lenses"
    folder = designs_in / design / OUTPUT
    fake_run(design, folder)
    path = folder / "configurations.csv"
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    rows[4]["chief_y_mm"] = str(float(rows[4]["chief_y_mm"]) + 0.002)  # configuration 2, field 2
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    result = check_design(design)
    failed = [each for each in result["numbers"] if not each["pass"]]
    assert [(each["configuration"], each["field"]) for each in failed] == [(2, 2)]
    assert failed[0]["checks"]["chief_ray"] is False


def test_a_saved_copy_whose_rows_raycrafter_misreads_fails(designs_in):
    design = "configurations_tilted_model_glass_plate"
    folder = designs_in / design / OUTPUT
    fake_run(design, folder)
    text = (folder / "saved_by_zemax.zmx").read_text()
    # Zemax writing the parameter number in another word: RayCrafter would not find the rows.
    (folder / "saved_by_zemax.zmx").write_text(text.replace(" 0 3 0 1 1 ", " 0 0 3 1 1 "))
    checked = saved_copy_check(designs_in / design / f"{design}.zmx", folder)
    assert not checked["pass"]
    assert {row["operand"] for row in checked["rows"] if not row["pass"]} == {"PRAM"}


@pytest.mark.parametrize("design", DESIGNS)
def test_zemaxs_own_saved_copy_is_read_as_zemax_reports_it(design):
    """Check 3 on the real run, once there is one: RayCrafter's parser reads Zemax's own rows."""
    output = FROM_ZEMAX / design / OUTPUT
    if not (output / "saved_by_zemax.zmx").exists():
        pytest.skip("Zemax has not been run on this design")
    assert saved_copy_check(FROM_ZEMAX / design / f"{design}.zmx", output)["pass"]


def test_an_object_at_infinity_is_the_editors_1e10():
    """Zemax's lens data have it at infinity (null in the run) where the editor's row says 1e10.
    A null at any other surface is a value Zemax's output does not say, and still fails."""
    surfaces = [{"thickness_mm": None}, {"thickness_mm": None}]
    row = SimpleNamespace(operand="THIC", first_number=0)
    assert applied_value(row, {"surfaces": surfaces}) == 1e10
    row.first_number = 1
    assert applied_value(row, {"surfaces": surfaces}) is None
    surfaces[0]["thickness_mm"] = 250.0
    row.first_number = 0
    assert applied_value(row, {"surfaces": surfaces}) == 250.0


def test_a_return_lens_that_does_not_follow_fails_the_double_pass():
    """Surface 27 has surface 22's curvature in Zemax if RayCrafter reads the pickup rightly."""
    surfaces = [{"radius_mm": None} for _ in range(33)]
    for number, radius_mm in ((22, 230.7), (17, -230.7), (27, 230.7), (32, 230.7)):
        surfaces[number] = {"radius_mm": radius_mm}
    rows = {
        name: (wanted, held)
        for name, wanted, held in pickups_of(DOUBLE_PASS, {"surfaces": surfaces})
    }

    assert len(rows) == 6
    wanted, held = rows["CURV: surface 27's curvature is surface 22's"]
    assert wanted == held
    wanted, held = rows["CURV: surface 32's curvature is surface 17's"]
    assert wanted == -held
