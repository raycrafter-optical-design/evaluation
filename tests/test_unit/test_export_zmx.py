"""Tests that a ``.zmx`` cannot drift from the ``.raycrafter`` it was exported from."""

import json
import math
import shutil

import pytest

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter import export_record, export_zmx

FOLDERS = export_record.design_folders_made_in_raycrafter()
by_design = pytest.mark.parametrize("design_dir", FOLDERS, ids=lambda folder: folder.name)


@pytest.fixture
def design(tmp_path):
    """A copy of one design, with its export and record only."""
    folder = tmp_path / FOLDERS[0].name
    folder.mkdir()
    for path in FOLDERS[0].iterdir():
        if path.suffix in (".raycrafter", ".zmx") or path.name == export_record.RECORD_FILE:
            shutil.copy(path, folder)
    return folder


def pretend_zemax_was_run(folder):
    output = folder / export_record.ZEMAX_OUTPUT_FOLDER
    output.mkdir()
    record = load_json(folder / export_record.RECORD_FILE)
    (output / "run.json").write_text(json.dumps({"zmx_export": record}), encoding="utf-8")


def change_the_design(folder, key, value):
    project = next(folder.glob("*.raycrafter"))
    content = load_json(project)
    content[key] = value
    project.write_text(json.dumps(content), encoding="utf-8")


@by_design
def test_every_export_is_what_the_pinned_raycrafter_writes(design_dir):
    assert export_zmx.export_problems(design_dir) == []
    assert not export_record.zemax_output_is_stale(design_dir)


def stop_semi_diameters_mm(zmx: str) -> list[float]:
    """The STOP surface's semi-diameter (``DIAM``) and clear aperture radius (``CLAP``), if it
    has one: the flat stop written in front of an off-axis parabola blocks nothing, its mirror's
    aperture does (raycrafter #406)."""
    surfaces = zmx.split("\nSURF ")[1:]
    (stop,) = [surface for surface in surfaces if "\n  STOP" in surface]
    words = {line.split()[0]: line.split()[1:] for line in stop.splitlines()[1:] if line.split()}
    clap = [float(words["CLAP"][1])] if "CLAP" in words else []
    return [float(words["DIAM"][0]), *clap]


def test_the_stop_size_is_read_from_the_stop_surface():
    zmx = "\n".join(
        [
            "MODE SEQ",
            "FLOA",
            "SURF 0",
            "  DIAM 9.0 1",
            "SURF 1",
            "  STOP",
            '  DIAM 5.5 1 0 0 1 ""',
            "  CLAP 0.0 5.5",
            "SURF 2",
            "  DIAM 12.7 1",
        ]
    )
    assert stop_semi_diameters_mm(zmx) == [5.5, 5.5]


@by_design
def test_the_zemax_settings_say_what_the_export_says(design_dir):
    settings = load_json(design_dir / "zemax_analyses.json")
    expected = settings["as_exported"]
    zmx = (design_dir / settings["zmx"]).read_text(encoding="utf-8")
    lines = {line.split()[0]: line.split()[1:] for line in zmx.splitlines() if line.split()}

    assert [float(value) for value in lines["YFLN"]] == expected["fields_y"]
    assert (lines["FTYP"][6] == "1") == expected["afocal_image_space"]
    assert expected["field_type"] == {"0": "Angle", "1": "ObjectHeight"}[lines["FTYP"][0]]
    if expected["aperture_type"] == "FloatByStopSize":  # the value is the stop's semi-diameter
        assert "FLOA" in lines
        semi_diameter_mm, *clear_aperture_mm = stop_semi_diameters_mm(zmx)
        assert semi_diameter_mm == expected["aperture_value"]
        # Equal, or wider where the fields fill only part of the stop (raycrafter #564).
        assert all(radius_mm >= semi_diameter_mm for radius_mm in clear_aperture_mm)
    else:
        keyword = {"EntrancePupilDiameter": "ENPD", "ObjectSpaceNA": "OBNA"}
        assert float(lines[keyword[expected["aperture_type"]]][0]) == expected["aperture_value"]
    apodization = expected.get("apodization")
    if apodization:  # GFAC: factor, then type (0 uniform, 1 Gaussian)
        factor, kind = (float(value) for value in lines.get("GFAC", ["0", "0"]))
        assert (kind == 1) == (apodization["type"] == "Gaussian")
        assert factor == apodization.get("factor", 0)
    wavelengths = [line.split()[2] for line in zmx.splitlines() if line.startswith("WAVM")]
    assert len(wavelengths) == len(expected["wavelengths_um"])
    for found, wanted in zip(wavelengths, expected["wavelengths_um"]):
        assert math.isclose(float(found), wanted, rel_tol=1e-12)
    delta = settings["sampling"]["huygens_image_delta_um"]
    assert not isinstance(delta, list) or len(delta) == len(expected["fields_y"])


def test_a_changed_design_or_zmx_is_noticed(design):
    assert export_record.record_problems(design) == []
    zmx = next(design.glob("*.zmx"))
    zmx.write_text(zmx.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert "is not the file that was exported" in export_record.record_problems(design)[0]

    change_the_design(design, "rays_per_field", 9)
    assert "has changed since the export" in export_record.record_problems(design)[0]


def test_a_second_zemax_file_or_a_missing_record_is_noticed(design):
    (design / "another.ZMX").write_text("", encoding="utf-8")
    assert "other Zemax files" in export_record.record_problems(design)[0]
    (design / export_record.RECORD_FILE).unlink()
    assert "no zmx_export.json" in export_record.record_problems(design)[0]


def test_windows_line_endings_are_not_a_change(design):
    for path in (*design.glob("*.zmx"), *design.glob("*.raycrafter")):
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert export_record.record_problems(design) == []


def test_rounding_is_not_a_different_export_but_a_change_is():
    assert export_zmx.same_export("DISZ 1.0\nGLAS BK7", "DISZ 1.00000000000001\nGLAS BK7")
    assert not export_zmx.same_export("DISZ 1.0\nGLAS BK7", "DISZ 1.000001\nGLAS BK7")
    assert not export_zmx.same_export("DISZ 1.0\nGLAS BK7", "DISZ 1.0\nGLAS N-BK7")


def test_a_new_export_sets_the_old_one_and_its_zemax_output_aside(design, monkeypatch):
    in_use = load_json(design / export_record.RECORD_FILE)["versions"]
    monkeypatch.setattr(export_zmx, "pinned_versions", lambda: in_use)
    pretend_zemax_was_run(design)
    old_zmx = next(design.glob("*.zmx")).read_bytes()
    image_z_mm = load_json(next(design.glob("*.raycrafter")))["image_z_mm"]
    change_the_design(design, "image_z_mm", image_z_mm + 1.0)

    assert "the old export is in" in export_zmx.export_design(design)

    assert export_zmx.export_problems(design) == []
    assert next(design.glob("*.zmx")).read_bytes() != old_zmx
    assert not (design / export_record.ZEMAX_OUTPUT_FOLDER).exists()
    (aside,) = (design / export_zmx.SUPERSEDED_FOLDER).iterdir()
    assert next(aside.glob("*.zmx")).read_bytes() == old_zmx
    assert (aside / export_record.ZEMAX_OUTPUT_FOLDER / "run.json").exists()


def test_the_zemax_layouts_are_set_aside_with_their_export(design, monkeypatch):
    in_use = load_json(design / export_record.RECORD_FILE)["versions"]
    monkeypatch.setattr(export_zmx, "pinned_versions", lambda: in_use)
    pretend_zemax_was_run(design)
    layouts = design / "Zemax_layouts"
    layouts.mkdir()
    (layouts / "layouts.json").write_text("{}", encoding="utf-8")
    image_z_mm = load_json(next(design.glob("*.raycrafter")))["image_z_mm"]
    change_the_design(design, "image_z_mm", image_z_mm + 1.0)

    export_zmx.export_design(design)

    assert not layouts.exists()
    (aside,) = (design / export_zmx.SUPERSEDED_FOLDER).iterdir()
    assert (aside / "Zemax_layouts" / "layouts.json").exists()


def test_a_change_that_is_not_exported_keeps_the_file_zemax_was_run_on(design, monkeypatch):
    in_use = load_json(design / export_record.RECORD_FILE)["versions"]
    monkeypatch.setattr(export_zmx, "pinned_versions", lambda: in_use)
    pretend_zemax_was_run(design)
    change_the_design(design, "rays_per_field", 9)  # only how many rays are drawn

    assert "the export is the same" in export_zmx.export_design(design)
    assert not export_record.zemax_output_is_stale(design)
    assert export_zmx.export_problems(design) == []


def test_zemax_output_of_another_export_is_noticed(design):
    pretend_zemax_was_run(design)
    assert not export_record.zemax_output_is_stale(design)
    run_file = design / export_record.ZEMAX_OUTPUT_FOLDER / "run.json"
    run_file.write_text(json.dumps({"zmx_export": {"zmx_sha256": "other"}}), encoding="utf-8")
    assert export_record.zemax_output_is_stale(design)


def test_an_unpinned_raycrafter_is_refused(monkeypatch):
    monkeypatch.setattr(
        export_zmx,
        "versions",
        lambda: {"raycrafter_commit": "a" * 40 + " with uncommitted changes"},
    )
    with pytest.raises(SystemExit, match="not at a pinned commit"):
        export_zmx.pinned_versions()
