"""Tests of the export of a bench with a vendor's black box (``black_box_export``), and of the
comparison's handling of such a bench (``compare_zemax``)."""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import pytest
from raycrafter import Bench
from raycrafter.lenscatalog import whitebox

from evaluation_tools.designs import DESIGNS_FOLDER, FROM_RAYCRAFTER, REPO_ROOT
from evaluation_tools.from_raycrafter import black_box_export, compare_zemax, export_zmx, folds
from evaluation_tools.from_zemax import black_box_splice as splice
from evaluation_tools.pages import raycrafter_page

BENCHES = ["cousa_with_achromat_scan_engine", "cousa_with_paraxial_scan_engine"]
PART = "Pacific Optica Cousa"


def project_of(name: str) -> Path:
    return REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / name / f"{name}.raycrafter"


def loaded(name: str) -> Bench:
    bench = Bench(empty=True)
    bench.load_project(project_of(name))
    return bench


@pytest.fixture(autouse=True)
def quiet():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        yield


@pytest.mark.parametrize("name", BENCHES)
def test_the_export_has_the_boxs_placeholder_where_the_boxs_planes_are(name):
    bench = loaded(name)
    box = black_box_export.black_boxes(bench)[0]
    surrogate = whitebox.surrogate(PART)
    text = export_zmx.export_text(project_of(name))
    assert splice.placeholder_parts(text) == [PART]
    blocks = splice.split_surfaces(text)[1]
    # object, stop at the source plane, the lenses; then the placeholder and the image surface
    first = next(n for n, block in enumerate(blocks) if splice.comment_of(block))
    gaps = [splice.thickness_of(block) for block in blocks]
    input_z = box.front_z_mm - surrogate.lens_front_z_mm
    assert gaps[first : first + 3] == pytest.approx(
        [
            surrogate.lens_front_z_mm,
            surrogate.output_plane_z_mm - surrogate.lens_front_z_mm,
            bench.image_z_mm - input_z - surrogate.output_plane_z_mm,
        ],
        abs=1e-9,
    )
    # the last lens's gap runs to the box's input plane
    assert bench.elements[-2].back_z_mm + gaps[first - 1] == pytest.approx(input_z, abs=1e-9)


@pytest.mark.parametrize("name", BENCHES)
def test_afocal_image_space_is_not_ticked_for_a_box_that_focuses(name):
    text = export_zmx.export_text(project_of(name))
    (ftyp,) = [line.split() for line in text.splitlines() if line.startswith("FTYP")]
    assert ftyp[7] == "0"  # the lenses alone leave the beam collimated; the box does not


def test_a_box_with_a_part_behind_it_is_not_exported():
    bench = loaded(BENCHES[1])
    box = black_box_export.black_boxes(bench)[0]
    bench.add_lens("AC254-100-A", front_z_mm=box.back_z_mm + 10.0)
    with pytest.raises(ValueError, match="elements behind it"):
        black_box_export.export_with_boxes(bench, lambda each: "")


def test_two_boxes_or_a_box_alone_are_not_exported():
    bench = Bench(empty=True)
    bench.set_field(0, wavelength_nm=920.0)
    bench.add_lens(whitebox.surrogate(PART).name, front_z_mm=10.0, vendor="Whitebox")
    with pytest.raises(ValueError, match="nothing in front"):
        black_box_export.export_with_boxes(bench, lambda each: "")


# ---- the comparison


def test_the_boxs_three_surfaces_are_the_vendors_and_the_gap_before_them_is_to_its_input_plane():
    project = json.loads(project_of(BENCHES[1]).read_text(encoding="utf-8"))
    rows = compare_zemax.project_surfaces(project)
    surrogate = whitebox.surrogate(PART)
    box = project["elements"][-1]
    input_z = box["front_z_mm"] - surrogate.lens_front_z_mm
    # the paraxial lens before the box: its gap runs to the box's input plane
    assert rows[1]["thickness_mm"] == pytest.approx(input_z - project["elements"][1]["front_z_mm"])
    assert [row["thickness_mm"] for row in rows[2:4]] == pytest.approx(
        [surrogate.lens_front_z_mm, surrogate.output_plane_z_mm - surrogate.lens_front_z_mm]
    )
    assert rows[-1]["thickness_mm"] == pytest.approx(
        project["image_z_mm"] - input_z - surrogate.output_plane_z_mm
    )
    assert all(row["semi_diameter_mm"] is None for row in rows[2:])


def test_a_gap_before_a_black_box_keeps_its_sign_and_the_boxs_own_thickness_is_not_read():
    def surface(number, kind, thickness):
        return {
            "surface": number,
            "type": kind,
            "thickness_mm": thickness,
            "material": "",
            "radius_mm": None,
        }

    system = {
        "surfaces": [
            surface(0, "Standard", None),
            surface(1, "Standard", -1.0),
            surface(2, folds.BLACK_BOX, None),
            surface(3, "Standard", 20.0),
            surface(4, "Standard", 0.0),
        ]
    }
    project = {"elements": [{"type": "black_box"}]}
    path = folds.straight_path(system, project)[0]
    assert [(each["surface"], each["thickness_mm"]) for each in path] == [
        (1, -1.0),
        (2, None),
        (3, 20.0),
    ]


def test_beams_the_export_writes_once_are_taken_off_the_bench_leaving_the_positive_one():
    bench = loaded(BENCHES[1])
    assert [field.angle_deg for field in bench.fields] == [-7.5, 0.0, 7.5]
    merged = compare_zemax.drop_fields_the_export_merges(bench)
    assert [field.angle_deg for field in bench.fields] == [0.0, 7.5]
    assert merged == [
        {
            "angle_deg": -7.5,
            "angle_x_deg": 0.0,
            "same_as_angle_deg": 7.5,
            "same_as_angle_x_deg": 0.0,
        }
    ]
    assert compare_zemax.drop_fields_the_export_merges(bench) == []


def test_only_a_black_box_leaves_out_a_value_zemax_does_not_give(monkeypatch):
    def worst_thickness_difference_mm(zemax_type: str) -> float:
        ours = {"radius_mm": None, "thickness_mm": 5.0, "conic": 0.0, "material": ""}
        ours["semi_diameter_mm"] = None
        theirs = {"surface": 1, "type": zemax_type, "is_stop": False, "index": 1.0}
        theirs |= {"radius_mm": None, "thickness_mm": None, "conic": 0.0, "material": ""}
        theirs["material_catalogue"] = ""
        monkeypatch.setattr(compare_zemax, "project_surfaces", lambda project: [ours])
        monkeypatch.setattr(folds, "straight_path", lambda system, project: ([theirs], [], None))
        result = compare_zemax.compare_prescription({"elements": []}, {})
        return result["thickness_worst_difference_mm"]

    assert worst_thickness_difference_mm(folds.BLACK_BOX) == 0.0  # Zemax's API gives none
    assert worst_thickness_difference_mm("Standard") == 5.0  # any other gap left out shows


def test_the_page_says_which_beams_zemax_has_as_another_field():
    results = {
        "fields_merged_by_the_export": [
            {
                "angle_deg": -7.5,
                "angle_x_deg": 0.0,
                "same_as_angle_deg": 7.5,
                "same_as_angle_x_deg": 0.0,
            }
        ]
    }
    sentence = raycrafter_page.merged_fields_html(results)
    assert "-7.5° is not compared" in sentence and "its 7.5° field" in sentence
    assert raycrafter_page.merged_fields_html({}) == ""


@pytest.mark.parametrize("name", BENCHES)
def test_the_page_says_zemax_was_given_the_export_with_the_vendors_box_put_in(name):
    folder = REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / name
    said = raycrafter_page.zemax_source_html(folder, f"{name}.zmx")
    assert "black box put in place of its placeholder" in said and "exactly" not in said
    plain = REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / "keplerian_telescope"
    said = raycrafter_page.zemax_source_html(plain, "keplerian_telescope.zmx")
    assert "exactly as exported" in said
