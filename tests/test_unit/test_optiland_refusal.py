"""A file Optiland refuses to load is one Fail row, whatever else could have been compared
(evaluation #225)."""

import json

import pytest

from evaluation_tools.designs import FROM_ZEMAX, REPO_ROOT, design_folders
from evaluation_tools.from_zemax import analyze_zmx, load_system
from evaluation_tools.pages import generic_page, zemax_run_page
from evaluation_tools.pages.zemax_run import IMPORT_REFUSED, optiland_rows

MESSAGE = "Surface 1: glass K50 is not in the GCAT catalogs"
REFUSED_DESIGNS = [
    folder
    for folder in design_folders(FROM_ZEMAX, REPO_ROOT)
    if (folder / "optiland_analysis" / "zemax_comparison.json").exists()
    and "import_refused"
    in json.loads((folder / "optiland_analysis" / "zemax_comparison.json").read_text())
]


def test_a_refused_file_is_one_fail_even_beside_other_numbers():
    rows = optiland_rows({"import_refused": MESSAGE, "own_fields": {"fields": [{}, {}]}})

    assert [(row["label"], row["result"]) for row in rows] == [(IMPORT_REFUSED, "fail")]
    assert rows[0]["note"] == MESSAGE


def test_a_crash_of_optilands_reader_is_recorded(monkeypatch, tmp_path):
    """A conic picked up from a flat surface, as in a double-pass file (evaluation #5)."""
    from optiland.geometries import Plane
    from optiland.pickup import Pickup

    class FlatOptic:
        surfaces = [type("Surface", (), {"geometry": Plane.__new__(Plane)})()]

    pickup = Pickup.__new__(Pickup)
    pickup.source_optic, pickup.source_surface_idx, pickup.attr_type = FlatOptic, 0, "conic"
    monkeypatch.setattr(load_system, "load", lambda *_arguments: pickup._get_value())

    refusal = load_system.refusal_of(tmp_path / "lens.zmx", tmp_path)
    assert refusal.startswith("Optiland's reader crashed: AttributeError: 'Plane'")


def test_only_a_value_error_is_a_refusal(monkeypatch, tmp_path):
    def raising(error):
        def load(*_arguments):
            raise error

        return load

    monkeypatch.setattr(load_system, "load", raising(ValueError(MESSAGE)))
    assert load_system.refusal_of(tmp_path / "lens.zmx", tmp_path) == MESSAGE

    monkeypatch.setattr(load_system, "load", raising(TypeError("a fault")))
    with pytest.raises(TypeError):
        load_system.refusal_of(tmp_path / "lens.zmx", tmp_path)

    monkeypatch.setattr(load_system, "load", lambda *_arguments: object())
    assert load_system.refusal_of(tmp_path / "lens.zmx", tmp_path) == ""


def test_a_refused_files_prescription_claims_no_optiland_radius():
    surface = {
        "zemax": 1, "comment": "", "type": "STANDARD", "radius_mm": None, "thickness_mm": 1.0,
        "glass": "K50", "diam_mm": 1.5, "diam_is_automatic": True, "clear_aperture_mm": None,
        "is_stop": True,
    }  # fmt: skip
    results = analyze_zmx.refused_results("lens.zmx", [surface], MESSAGE)

    # A flat surface's radius is None, shown as infinity: a refused file must not look flat
    assert "not read" in generic_page.lens_rows_html(results)


@pytest.mark.parametrize("design_dir", REFUSED_DESIGNS, ids=lambda folder: folder.name)
def test_the_page_of_a_refused_design_has_one_optiland_fail(design_dir):
    run = zemax_run_page.build(design_dir)

    assert (run["counts"]["match"], run["counts"]["partial"], run["counts"]["fail"]) == (0, 0, 1)
    assert len(run["not_matching"]["Optiland"]) == 1
    assert "one Fail" in run["html"]
    assert "Optiland, RayCrafter" not in run["html"]  # Optiland was tested on no system


def test_a_refused_designs_layout_is_raycrafters(tmp_path):
    folder = tmp_path / "raycrafter_analysis"
    folder.mkdir()
    comparison = folder / "zemax_comparison.json"

    comparison.write_text(json.dumps({"figs": {}}))
    assert generic_page.raycrafter_layout_html(tmp_path) == ""

    comparison.write_text(json.dumps({"figs": {"layout": "figs/layout.png"}}))
    layout = generic_page.raycrafter_layout_html(tmp_path)
    assert layout.count('<section id="layout">') == 1
    assert "../raycrafter_analysis/figs/layout.png" in layout


@pytest.mark.parametrize("design_dir", REFUSED_DESIGNS, ids=lambda folder: folder.name)
def test_every_refused_design_raycrafter_loads_has_a_layout(design_dir):
    comparison = design_dir / "raycrafter_analysis" / "zemax_comparison.json"
    if "import_refused" in json.loads(comparison.read_text(encoding="utf-8")):
        pytest.skip("RayCrafter refuses the file too")
    assert generic_page.raycrafter_layout_html(design_dir)
