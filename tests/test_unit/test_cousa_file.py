"""What Pacific Optica's Cousa file has that the Thorlabs boxes did not: Float By Stop Size, a
circular aperture on the stop, a model glass for the water, and a loose lens file as the vendor's
file as authored."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from test_blackbox_surrogate import synthetic
from test_blackbox_system import (
    image_points,
    passed,
    with_lens_behind_the_box,
    zemax_folder,
)

from evaluation_tools.blackbox import compare_zemax, pupil, surrogate_system
from evaluation_tools.from_zemax import save_zemax_layouts


def edit_system(folder: Path, change) -> Path:
    """Change a system folder's ``system.json`` in place."""
    path = folder / "system.json"
    description = json.loads(path.read_text(encoding="utf-8"))
    change(description)
    path.write_text(json.dumps(description), encoding="utf-8")
    return folder


def as_float_by_stop_size(description: dict, semi_diameter_mm: float = 2.0) -> None:
    """Zemax's record of a file with Float By Stop Size: the value is the stop's semi-diameter."""
    description["aperture_type"] = "FloatByStopSize"
    description["aperture_value"] = semi_diameter_mm
    description["surfaces"][1]["semi_diameter_mm"] = semi_diameter_mm


def test_float_by_stop_size_is_an_entrance_pupil_the_size_of_the_stop(tmp_path):
    folder = zemax_folder(tmp_path)
    plain = surrogate_system.build_like_zemax(synthetic(), folder)  # an EPD of 4 mm
    edit_system(folder, as_float_by_stop_size)
    floating = surrogate_system.build_like_zemax(synthetic(), folder)

    angle = np.linspace(0, 2 * np.pi, 7)
    px, py = 0.9 * np.cos(angle), 0.9 * np.sin(angle)
    np.testing.assert_allclose(
        image_points(floating, 1.0, px, py), image_points(plain, 1.0, px, py), atol=1e-12
    )

    with pytest.raises(ValueError, match="stop on surface 1 of that size"):
        edit_system(
            folder, lambda description: description["surfaces"][1].update(semi_diameter_mm=3.0)
        )
        surrogate_system.build_like_zemax(synthetic(), folder)


def test_the_stops_circular_aperture_is_the_pupil_and_another_one_blocks(tmp_path):
    folder = zemax_folder(tmp_path)

    def stop_and_a_window(description: dict) -> None:
        as_float_by_stop_size(description)
        stop, window = description["surfaces"][1], description["surfaces"][4]
        stop.update(aperture_type="CircularAperture", aperture_min_radius_mm=0.0)
        stop["aperture_max_radius_mm"] = 2.0
        window.update(aperture_type="CircularAperture", aperture_min_radius_mm=0.0)
        window.update(aperture_max_radius_mm=1.0, semi_diameter_mm=1.0)

    edit_system(folder, stop_and_a_window)
    optic = surrogate_system.build_like_zemax(synthetic(), folder)
    assert optic.surfaces[1].aperture is None  # the pupil itself: not repeated, rim rays stay
    assert optic.surfaces[4].aperture is not None
    radius = np.linspace(0, 1, 21)
    reached = passed(optic, 0.0, radius, np.zeros_like(radius))
    assert 0 < reached.sum() < len(radius)

    with pytest.raises(ValueError, match="CircularAperture, which is not rebuilt"):
        edit_system(folder, lambda d: d["surfaces"][4].update(aperture_min_radius_mm=0.5))
        surrogate_system.build_like_zemax(synthetic(), folder)


def test_a_model_glass_is_built_with_the_index_zemax_has(tmp_path):
    folder = with_lens_behind_the_box(zemax_folder(tmp_path))

    def water(description: dict) -> None:
        row = description["surfaces"][5]
        row.update(material="", material_solve="MaterialModel", index=1.3267)

    edit_system(folder, water)
    optic = surrogate_system.build_like_zemax(synthetic(), folder, lenses_inserted=True)
    assert float(np.ravel(optic.surfaces[5].material_post.n(0.92))[0]) == pytest.approx(1.3267)


def test_a_loose_lens_file_is_the_file_as_authored_that_optiland_refuses(tmp_path):
    design = tmp_path / "Loose"
    (design / "vendor").mkdir(parents=True)
    (design / "zemax_analyses.json").write_text(
        json.dumps({"zmx": "vendor/Loose.zmx", "zbb": "vendor/Loose.ZBB"}), encoding="utf-8"
    )
    (design / "vendor" / "Loose.zmx").write_bytes(b"")

    (record,) = compare_zemax.vendor_records(design, [], [])
    assert record["is_the_design_file"] and not record["in_archive"] and "not_checked" in record
    assert "vendor/Loose.zmx" in record["not_checked"]
    assert compare_zemax.has_design_file(record)
    refused = {"file": "Loose.zmx", "in_archive": False, "is_the_design_file": True}
    assert compare_zemax.vendor_records(design, [refused], []) == [refused]
    extra = {"file": "other.zmx", "in_archive": False}
    assert not compare_zemax.has_design_file(extra)
    assert compare_zemax.vendor_records(design, [extra], [refused])[0]["kept_from_earlier_run"]


def test_the_design_file_of_a_loose_download_is_not_called_a_loose_download():
    from evaluation_tools.pages import zemax_run_cases

    record = {"file": "Loose.zmx", "in_archive": False, "is_the_design_file": True, "refused": "x"}
    (row,) = zemax_run_cases.vendor_file_rows({"vendor_files": [record]})
    assert row["label"] == "Import of the vendor's file as authored"


def test_a_loose_black_box_gets_zemax_s_2d_layout():
    assert save_zemax_layouts.box_attempts({"zbb": "vendor/x.ZBB"})[0].name == "cross_section"


def test_the_pupil_of_a_file_as_authored():
    surfaces = [{}, {"is_stop": True, "semi_diameter": 10.0}]
    epd = {"aperture_type": "EntrancePupilDiameter", "aperture_value": 4.0}
    assert pupil.entrance_pupil_radius_mm(epd, surfaces) == 2.0
    floating = {"aperture_type": "FloatByStopSize", "aperture_value": 10.0}
    assert pupil.entrance_pupil_radius_mm(floating, surfaces) == 10.0

    with pytest.raises(ValueError, match="aperture value"):
        pupil.entrance_pupil_radius_mm(floating | {"aperture_value": 20.0}, surfaces)
    with pytest.raises(ValueError, match="stop on surface 1"):
        pupil.entrance_pupil_radius_mm(floating, [{}, {"is_stop": False}])
    with pytest.raises(ValueError, match="expected an entrance pupil"):
        pupil.entrance_pupil_radius_mm({"aperture_type": "ObjectSpaceNA", "aperture_value": 1}, [])
