"""A black-box design built in RayCrafter from parts (``blackbox/raycrafter_bench.py``) and the
check that RayCrafter's surrogate is the validated one, on a synthetic lens.

The synthetic box (``test_blackbox_surrogate.synthetic``) has its input plane at 0, its body
from 5 to 10 mm (RayCrafter places nothing on the first mm of the axis); it is put into
RayCrafter's catalogue by replacing the packaged black boxes for the test.
"""

from __future__ import annotations

import csv
import dataclasses
import json
from pathlib import Path

import pytest
from raycrafter.lenscatalog import vendors, whitebox
from test_blackbox_surrogate import synthetic

from evaluation_tools.blackbox import raycrafter_bench, raycrafter_comparison

BOX = "SYN-1"
LENS = "LA1509-A"  # a Thorlabs lens: only its place is checked here


@pytest.fixture
def synthetic_box(tmp_path, monkeypatch):
    """RayCrafter's catalogue with the synthetic lens as its one black box, "Test SYN-1"."""
    folder = tmp_path / "surrogates"
    folder.mkdir()
    box_after_5_mm = dataclasses.replace(synthetic(), lens_front_z_mm=5.0)
    box_after_5_mm.write(folder / f"{BOX}.json")
    monkeypatch.setitem(whitebox.KNOWN_BLACK_BOXES, BOX, ("Test", "Scan lenses", "Scan lens"))
    lenses = whitebox.package(folder)["lenses"]
    monkeypatch.setattr(whitebox, "_records", lambda: lenses)
    monkeypatch.setattr(
        raycrafter_comparison.packaged, "read_packaged_catalog", lambda name: {"lenses": lenses}
    )
    whitebox.surrogate.cache_clear()
    vendors.load_catalog.cache_clear()  # the catalogue every Bench shares is read once
    yield f"Test {BOX}"
    monkeypatch.undo()
    whitebox.surrogate.cache_clear()
    vendors.load_catalog.cache_clear()


def design_folder(
    tmp_path: Path, box_z_mm: float = 5.0, apodization: str = "Uniform", turned_round: bool = False
) -> Path:
    """A design folder as ``make_zemax_reference.py`` leaves it: the box on surface 2, a lens
    on surface 4, in air."""
    design_dir = tmp_path / "design"
    folder = design_dir / "Zemax_reference_output" / "own_fields"
    folder.mkdir(parents=True)
    types = {2: "Black Box Lens"}
    surfaces = [
        {"surface": number, "type": types.get(number, "Standard"), "is_stop": number == 1}
        for number in range(7)
    ]
    description = {
        "aperture_type": "EntrancePupilDiameter",
        "aperture_value": 4.0,
        "field_type": "Angle",
        "fields": [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 5.0}],
        "wavelengths_um": [
            {"wavelength": 0.8, "primary": True},
            {"wavelength": 0.8, "primary": False},
        ],
        "apodization": apodization,
        "apodization_factor": 4.0 if apodization == "Gaussian" else 0.0,
        "surfaces": surfaces,
    }
    (folder / "system.json").write_text(json.dumps(description), encoding="utf-8")
    positions = {1: 0.0, 2: box_z_mm, 3: 10.0, 4: 40.0, 5: 44.0, 6: 100.0}
    with (folder / "surfaces.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, ["field", "surface", "global_x_mm", "global_y_mm", "global_z_mm"]
        )
        writer.writeheader()
        for number, z in positions.items():
            writer.writerow(
                {
                    "field": 1,
                    "surface": number,
                    "global_x_mm": 0,
                    "global_y_mm": 0,
                    "global_z_mm": z,
                }
            )
    design = {
        "name": BOX,
        "raycrafter_lenses": [
            {"part_number": LENS, "first_surface": 4, "turned_round": turned_round}
        ],
    }
    (design_dir / "design.json").write_text(json.dumps(design), encoding="utf-8")
    return design_dir


def test_the_design_is_built_with_the_box_where_zemax_puts_it(tmp_path, synthetic_box):
    bench, notes = raycrafter_bench.build(design_folder(tmp_path))

    box, lens = bench.elements
    assert (box.part_number, box.vendor) == (synthetic_box, "Whitebox")
    assert (box.front_z_mm, box.back_z_mm) == (5.0, 10.0)
    assert lens.front_z_mm == 40.0
    assert bench.source_z_mm == 0.0 and bench.image_z_mm == 100.0
    assert len(notes) == 3


def test_the_beam_fields_and_wavelengths_are_zemaxs(tmp_path, synthetic_box):
    bench, _ = raycrafter_bench.build(design_folder(tmp_path))

    # Each angle at the primary wavelength; the other wavelength as an on-axis beam
    assert [(field.angle_deg, field.wavelength_nm) for field in bench.fields] == [
        (0.0, 800.0),
        (5.0, 800.0),
        (0.0, 800.0),
    ]
    assert {field.diameter_mm for field in bench.fields} == {4.0}
    assert bench.selected_field_index == 0  # the summary is of the primary wavelength
    assert bench.beam_profile == "uniform"


def test_zemaxs_gaussian_amplitude_is_a_fill_factor_of_one_over_root_g(tmp_path, synthetic_box):
    bench, _ = raycrafter_bench.build(design_folder(tmp_path, apodization="Gaussian"))

    assert bench.beam_profile == "gaussian"
    assert bench.gaussian_fill_factor == pytest.approx(0.5)  # G = 4


def test_a_lens_is_turned_round_only_when_asked(tmp_path, synthetic_box):
    plain, _ = raycrafter_bench.build(design_folder(tmp_path))
    turned, notes = raycrafter_bench.build(design_folder(tmp_path / "again", turned_round=True))

    assert [element.flipped for element in plain.elements] == [False, False]
    assert [element.flipped for element in turned.elements] == [False, True]
    assert turned.elements[1].front_z_mm == 40.0
    assert "turned round" in notes[1]


def test_a_box_whose_input_plane_is_not_zemaxs_surface_1_is_refused(tmp_path, synthetic_box):
    # The fit's lens front is 5 mm after its input plane; Zemax has the box 8 mm after surface 1
    with pytest.raises(ValueError, match="input plane"):
        raycrafter_bench.build(design_folder(tmp_path, box_z_mm=8.0))


def test_a_part_that_is_not_in_the_catalogue_is_an_error_not_a_workaround(tmp_path, synthetic_box):
    design_dir = design_folder(tmp_path)
    design = json.loads((design_dir / "design.json").read_text(encoding="utf-8"))
    design["black_box"] = "NOT-A-BOX"
    (design_dir / "design.json").write_text(json.dumps(design), encoding="utf-8")

    with pytest.raises(KeyError, match="NOT-A-BOX"):
        raycrafter_bench.build(design_dir)


def test_a_lens_that_does_not_go_where_asked_is_refused(tmp_path, synthetic_box):
    design_dir = design_folder(tmp_path)
    design = json.loads((design_dir / "design.json").read_text(encoding="utf-8"))
    design["raycrafter_lenses"][0]["first_surface"] = 2  # the box's own place: no room there
    (design_dir / "design.json").write_text(json.dumps(design), encoding="utf-8")

    with pytest.raises(ValueError, match="asked for z"):
        raycrafter_bench.build(design_dir)


def test_the_surrogate_check_passes_for_the_same_fit_and_stops_for_another(
    tmp_path, synthetic_box, monkeypatch
):
    design_dir = design_folder(tmp_path)
    surrogates = tmp_path / "validated"
    surrogates.mkdir()
    dataclasses.replace(synthetic(), lens_front_z_mm=5.0).write(surrogates / f"{BOX}.json")
    monkeypatch.setattr(
        raycrafter_comparison.surrogate_system,
        "surrogate_path",
        lambda design, folder=surrogates: folder / f"{BOX}.json",
    )

    check = raycrafter_comparison.surrogate_check(design_dir, synthetic_box, None)

    assert check["same"] and check["packaged_sha256"] == check["validated_sha256"]

    # Another fit under the same name: RayCrafter's packaged one is no longer the validated one
    data = json.loads((surrogates / f"{BOX}.json").read_text(encoding="utf-8"))
    data["geometry"]["image_z_mm"] += 1.0
    (surrogates / f"{BOX}.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SystemExit, match="not the one validated"):
        raycrafter_comparison.surrogate_check(design_dir, synthetic_box, None)


def test_without_the_validated_file_an_earlier_check_of_the_same_fit_stands(
    tmp_path, synthetic_box, monkeypatch
):
    design_dir = design_folder(tmp_path)

    def missing(design: Path, folder: Path = tmp_path) -> Path:
        raise SystemExit("not here")

    monkeypatch.setattr(raycrafter_comparison.surrogate_system, "surrogate_path", missing)
    with pytest.raises(SystemExit, match="cannot show"):
        raycrafter_comparison.surrogate_check(design_dir, synthetic_box, None)

    packaged = raycrafter_comparison.canonical_sha256(whitebox._record(synthetic_box)["surrogate"])
    earlier = {"packaged_sha256": packaged, "same": True, "part_number": synthetic_box}
    check = raycrafter_comparison.surrogate_check(design_dir, synthetic_box, earlier)
    assert check["kept_from_earlier_run"] and check["same"]

    stale = earlier | {"packaged_sha256": "0" * 64}  # an earlier check of another fit does not
    with pytest.raises(SystemExit):
        raycrafter_comparison.surrogate_check(design_dir, synthetic_box, stale)


def test_the_canonical_hash_does_not_depend_on_key_order():
    assert raycrafter_comparison.canonical_sha256(
        {"a": 1, "b": [1.5, 2]}
    ) == raycrafter_comparison.canonical_sha256({"b": [1.5, 2], "a": 1})


def test_the_layout_is_drawn_to_zemaxs_width_and_scale(tmp_path, synthetic_box, monkeypatch):
    bench, _ = raycrafter_bench.build(design_folder(tmp_path))
    captured = {}

    def keep(figure, folder, name):
        captured["figure"] = figure
        return f"figs/{name}.png"

    monkeypatch.setattr(raycrafter_comparison.comparison, "save", keep)
    raycrafter_comparison.layout_figure(bench, tmp_path)

    figure = captured["figure"]
    axes = figure.axes[0]
    width_inches, height_inches = figure.get_size_inches()
    left, bottom, width, height = axes.get_position().bounds
    assert width_inches == raycrafter_comparison.LAYOUT_WIDTH_INCHES
    assert (left, left + width) == pytest.approx(
        (raycrafter_comparison.LAYOUT_LEFT, raycrafter_comparison.LAYOUT_RIGHT)
    )
    assert axes.get_xlim() == (0.0, bench.image_z_mm)
    # One scale in z and in y: mm per inch along each axis are the same
    z_scale = bench.image_z_mm / (width * width_inches)
    y_low, y_high = axes.get_ylim()
    assert (y_high - y_low) / (height * height_inches) == pytest.approx(z_scale)


def test_the_rms_wavefront_of_zemaxs_rays_is_weighted_by_the_beams_amplitude():
    import numpy as np

    px = np.array([0.0, 0.5, -0.5, 1.0, -1.0])
    traced = {"px": px, "py": np.zeros(5), "opd": np.array([0.0, 1.0, -1.0, 2.0, -2.0])}
    everything = np.ones(5, dtype=bool)

    even = raycrafter_comparison.rays_rms_wavefront(traced, everything, {"apodization": "Uniform"})
    gaussian = raycrafter_comparison.rays_rms_wavefront(
        traced, everything, {"apodization": "Gaussian", "apodization_factor": 1.0}
    )
    without_the_rim = raycrafter_comparison.rays_rms_wavefront(
        traced, np.array([1, 1, 1, 0, 0], dtype=bool), {"apodization": "Uniform"}
    )

    assert gaussian < even  # the bright centre, where the path is flat, counts for more
    assert without_the_rim < even  # a stopped ray is left out
