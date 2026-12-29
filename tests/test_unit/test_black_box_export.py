"""Tests of the export of a bench with a vendor's black box (``black_box_export``), and of the
comparison's handling of such a bench (``compare_zemax``)."""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from types import SimpleNamespace

import pytest
from raycrafter import Bench
from raycrafter.lenscatalog import whitebox

from evaluation_tools.blackbox import turned_round_check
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
    first = splice.placeholder_at(blocks, PART)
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


def test_a_box_alone_is_not_exported():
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


# ---- three boxes behind a scanner, the second turned round (scan_system_SL50_TL200_Cousa)

SCAN_SYSTEM = "scan_system_SL50_TL200_Cousa"
TURNED_PART = "Thorlabs TL200-2P2" + splice.TURNED_ROUND_SUFFIX


def test_the_scan_systems_export_has_each_boxs_placeholder_in_order_with_the_benchs_gaps():
    bench = loaded(SCAN_SYSTEM)
    scan_lens, tube_lens, objective = black_box_export.black_boxes(bench)
    assert tube_lens.flipped and not scan_lens.flipped and not objective.flipped
    mirror = bench.elements[1]
    text = export_zmx.export_text(project_of(SCAN_SYSTEM))
    assert splice.placeholder_parts(text) == [
        "Thorlabs SL50-2P2",
        TURNED_PART,
        "Pacific Optica Cousa",
    ]
    blocks = splice.split_surfaces(text)[1]
    first = splice.placeholder_at(blocks, "Thorlabs SL50-2P2")
    gaps = [splice.thickness_of(block) for block in blocks]
    sl50, tl200, cousa = (
        whitebox.surrogate(box.part_number) for box in (scan_lens, tube_lens, objective)
    )
    sl50_in = scan_lens.front_z_mm - sl50.lens_front_z_mm
    # The scan lens's back aperture plane is behind the first mirror and in front of the second's
    # place: the gap from the second mirror is negative, and the plane is where the box says.
    assert sl50_in < mirror.back_z_mm
    assert mirror.back_z_mm + gaps[first - 1] == pytest.approx(sl50_in, abs=1e-9)
    assert gaps[first : first + 3] == pytest.approx(
        [
            sl50.lens_front_z_mm,
            sl50.output_plane_z_mm - sl50.lens_front_z_mm,
            tube_lens.front_z_mm - (sl50_in + sl50.output_plane_z_mm),
        ],
        abs=1e-9,
    )
    # The tube lens turned round: its box is where its front is, no gap before it, the same
    # length as the surrogate's body, and the gap behind it runs to the objective's plane.
    body = tl200.output_plane_z_mm - tl200.lens_front_z_mm
    cousa_in = objective.front_z_mm - cousa.lens_front_z_mm
    assert gaps[first + 3 : first + 6] == pytest.approx(
        [0.0, body, cousa_in - (tube_lens.front_z_mm + body)], abs=1e-9
    )
    assert gaps[first + 6 : first + 9] == pytest.approx(
        [
            cousa.lens_front_z_mm,
            cousa.output_plane_z_mm - cousa.lens_front_z_mm,
            bench.image_z_mm - cousa_in - cousa.output_plane_z_mm,
        ],
        abs=1e-9,
    )


def test_a_single_box_with_room_before_it_is_exported_as_before():
    # The input plane is far enough behind the lens: the export's own gap is kept (no correction).
    for name in BENCHES:
        text = export_zmx.export_text(project_of(name))
        bench = loaded(name)
        box = black_box_export.black_boxes(bench)[0]
        blocks = splice.split_surfaces(text)[1]
        first = splice.placeholder_at(blocks, PART)
        gap = splice.thickness_of(blocks[first - 1])
        assert gap == pytest.approx(
            black_box_export.input_plane_z_mm(box) - bench.elements[-2].back_z_mm, abs=1e-9
        )
        assert gap > black_box_export.NEAREST_IMAGE_MM


def test_a_part_behind_one_of_several_boxes_is_not_exported():
    bench = loaded(SCAN_SYSTEM)
    bench.add_lens("AC254-100-A", front_z_mm=bench.elements[-1].back_z_mm + 10.0)
    with pytest.raises(ValueError, match="elements behind it"):
        black_box_export.export_with_boxes(bench, lambda each: "")


def test_a_box_that_starts_in_front_of_the_end_of_the_box_before_it_is_not_exported():
    bench = loaded(SCAN_SYSTEM)
    scan_lens, tube_lens, objective = black_box_export.black_boxes(bench)
    # The tube lens inside the scan lens's body.
    tube_lens = SimpleNamespace(
        index=tube_lens.index,
        is_black_box=True,
        flipped=True,
        part_number=tube_lens.part_number,
        front_z_mm=scan_lens.front_z_mm + 20.0,
    )
    stand_in = SimpleNamespace(
        elements=[bench.elements[0], scan_lens, tube_lens, objective],
        evaluation_plane=None,
        image_z_mm=bench.image_z_mm,
    )
    with pytest.raises(ValueError, match="starts in front of the end"):
        black_box_export.check_exportable(stand_in)


def test_the_gap_before_the_boxes_is_corrected_only_if_the_export_has_the_gap_expected():
    bench = loaded(SCAN_SYSTEM)
    with pytest.raises(ValueError, match="gap before the boxes cannot be set"):
        black_box_export.export_with_boxes(
            bench,
            lambda each: (
                export_zmx.export_text(project_of(SCAN_SYSTEM))
                .replace("DISZ -4.34916590949674", "DISZ 2.0")
                .replace("BLACK BOX PLACEHOLDER", "x")
            ),
        )


# ---- the comparison's prescription of the scan system against a file with the boxes in


def system_of(text: str) -> dict:
    """``system.json``'s surfaces as far as the comparison reads them, from the text of a ``.zmx``
    (a black box's own thickness is not given by Zemax). A placeholder's middle surface is read
    as the black box it stands for."""
    surfaces = []
    for number, block in enumerate(splice.split_surfaces(text)[1]):
        kind = {"COORDBRK": "Coordinate Break", "BLACKBOX": "Black Box Lens"}.get(
            splice.value_of(block, "TYPE"), "Standard"
        )
        if splice.comment_of(block).startswith(splice.PLACEHOLDER) and (
            splice.comment_of(block).endswith(": " + splice.ROLES[1])
        ):
            kind = "Black Box Lens"
        curvature = float((splice.value_of(block, "CURV") or "0").split()[0])
        diameter = splice.value_of(block, "DIAM")
        thickness = splice.value_of(block, "DISZ")
        surfaces.append(
            {
                "surface": number,
                "type": kind,
                "comment": splice.comment_of(block),
                "radius_mm": None if curvature == 0 else 1 / curvature,
                "thickness_mm": None
                if kind == "Black Box Lens" or thickness.strip().upper() == "INFINITY"
                else float(thickness),
                "conic": 0.0,
                "material": "MIRROR"
                if (splice.value_of(block, "GLAS") or "").startswith("MIRROR")
                else "",
                "material_catalogue": "",
                "coating": "",
                "semi_diameter_mm": float(diameter.split()[0]) if diameter else 0.0,
                "is_stop": any(line.strip() == "STOP" for line in block),
                "aperture_type": "None",
                "index": 1.0,
                "material_solve": "Fixed",
            }
        )
    return {"surfaces": surfaces}


def test_the_prescription_of_the_scan_system_is_the_files_gap_for_gap():
    project = json.loads(project_of(SCAN_SYSTEM).read_text(encoding="utf-8"))
    system = system_of(export_zmx.export_text(project_of(SCAN_SYSTEM)))
    result = compare_zemax.compare_prescription(project, system)
    assert result["thickness_worst_difference_mm"] == pytest.approx(0.0, abs=1e-9)
    assert result["semi_diameter_worst_difference_mm"] == pytest.approx(0.0, abs=1e-9)
    boxes = [row for row in result["surfaces"] if row["type"] == folds.BLACK_BOX]
    assert len(boxes) == 3  # and the gap in front of the first is the file's negative one
    assert min(row["thickness_mm"] for row in result["surfaces"]) < 0


def test_a_box_turned_round_enters_where_its_front_is_and_leaves_one_body_behind_it():
    project = json.loads(project_of(SCAN_SYSTEM).read_text(encoding="utf-8"))
    box = project["elements"][3]
    assert box["flipped"]
    surrogate = whitebox.surrogate(box["part_number"])
    body = surrogate.output_plane_z_mm - surrogate.lens_front_z_mm
    assert compare_zemax.entry_z_mm(box) == box["front_z_mm"]
    rows = compare_zemax.black_box_rows(box, next_z_mm=box["front_z_mm"] + body + 50.0)
    assert [row["thickness_mm"] for row in rows] == pytest.approx([0.0, body, 50.0])


VENDOR_FILES = {
    "Thorlabs SL50-2P2": (
        "blackbox/SL50-2P2/vendor/SL50-2P2-Zemax-ZAR---Forward-Direction.zar",
        "SL50-2P2_BB.ZMX",
    ),
    TURNED_PART: (
        "blackbox/TL200-2P2/vendor/TL200-2P2-Zemax-ZAR---Forward-Black-Box.zar",
        "TL200-2P2_BB.ZMX",
    ),
}
COUSA_FILE = "blackbox/Cousa/vendor/Cousa_BlackBox.zmx"


@pytest.mark.skipif(
    not all(
        (REPO_ROOT / DESIGNS_FOLDER / path).is_file()
        for path in [COUSA_FILE, *(archive for archive, _ in VENDOR_FILES.values())]
    ),
    reason="the vendors' files are not in git (each black-box design's vendor/ folder)",
)
def test_the_vendors_own_files_splice_into_the_scan_systems_export_and_match_its_prescription():
    """No Zemax: the real SL50-2P2 and TL200-2P2 (Forward) archives and the Cousa lens file give
    the geometry RayCrafter's boxes have, and the file with them in has the project's gaps."""
    from evaluation_tools.from_zemax import zar_file

    text = splice.read_zmx_text(project_of(SCAN_SYSTEM).with_suffix(".zmx"))
    for part, (archive, name) in VENDOR_FILES.items():
        files = zar_file.read_archive(REPO_ROOT / DESIGNS_FOLDER / archive)
        text = splice.spliced(text, zmx_text_of(files[name]), part)
    cousa = splice.read_zmx_text(REPO_ROOT / DESIGNS_FOLDER / COUSA_FILE)
    text = splice.spliced(text, cousa, "Pacific Optica Cousa")
    assert not splice.has_placeholder(text)
    assert text.count("TYPE BLACKBOX") == 3
    project = json.loads(project_of(SCAN_SYSTEM).read_text(encoding="utf-8"))
    result = compare_zemax.compare_prescription(project, system_of(text))
    assert result["thickness_worst_difference_mm"] == pytest.approx(0.0, abs=1e-9)


# ---- one lens twice, the second turned round (two_LSM54_850_back_to_back)

LENS_PAIR = "two_LSM54_850_back_to_back"
SCAN_LENS = "Thorlabs LSM54-850"
PAIR_FILES = {
    SCAN_LENS: ("LSM54-850-Zemax-ZAR---Forward-Black-Box.zar", "STN012326-S02.zmx"),
    SCAN_LENS + splice.TURNED_ROUND_SUFFIX: (
        "LSM54-850-Zemax-ZAR---Reverse-Black-Box.zar",
        "STN012326-S04.ZMX",
    ),
}
SCAN_LENS_VENDOR = REPO_ROOT / DESIGNS_FOLDER / "blackbox/LSM54-850/vendor"


def test_one_lens_twice_has_a_placeholder_for_each_way_round_with_the_vendors_planes():
    """The vendor's plane beside the lens on its scanner's side is the mount's thread, 4.7 mm from it, in
    both of its files: in front of the first lens, behind the second."""
    bench = loaded(LENS_PAIR)
    first, second = black_box_export.black_boxes(bench)
    text = export_zmx.export_text(project_of(LENS_PAIR))
    assert splice.placeholder_parts(text) == list(PAIR_FILES)

    gaps = [splice.thickness_of(block) for block in splice.split_surfaces(text)[1]]
    assert gaps[1:8] == pytest.approx(
        [
            first.front_z_mm - bench.elements[0].back_z_mm - 4.7,
            4.7,
            48.3,
            second.front_z_mm - first.back_z_mm,
            0.0,
            48.3 + 4.7,
            bench.image_z_mm - second.back_z_mm - 4.7,
        ],
        abs=1e-9,
    )


def test_the_lens_pairs_beams_turn_about_the_first_mirror_in_the_file():
    """The stop is the opening at the mirror's place. With the source plane in front of it the file would have
    the beams turn about that plane, and miss the opening."""
    text = export_zmx.export_text(project_of(LENS_PAIR))
    stop = splice.split_surfaces(text)[1][1]
    assert any(line.strip() == "STOP" for line in stop)
    assert splice.value_of(stop, "CLAP").split()[1].startswith("5.0")
    angles = next(line for line in text.split("\n") if line.startswith("YFLN")).split()[1:]
    assert [float(angle) for angle in angles] == [0.0, 6.5, 13.0]
    assert next(line for line in text.split("\n") if line.startswith("FTYP")).split()[7] == "1"


@pytest.mark.skipif(
    not all((SCAN_LENS_VENDOR / archive).is_file() for archive, _ in PAIR_FILES.values()),
    reason="the vendor's files are not in git",
)
def test_the_vendors_two_files_of_the_scan_lens_splice_into_the_pairs_export():
    from evaluation_tools.from_zemax import zar_file

    text = splice.read_zmx_text(project_of(LENS_PAIR).with_suffix(".zmx"))
    for part, (archive, name) in PAIR_FILES.items():
        files = zar_file.read_archive(SCAN_LENS_VENDOR / archive)
        text = splice.spliced(text, zmx_text_of(files[name]), part)
    assert not splice.has_placeholder(text)
    boxes = [
        splice.comment_of(block)
        for block in splice.split_surfaces(text)[1]
        if splice.value_of(block, "TYPE") == splice.BOX_TYPE
    ]
    assert boxes == ["LSM54-850.ZBB", "LSM54-850 reversed.ZBB"]
    project = json.loads(project_of(LENS_PAIR).read_text(encoding="utf-8"))
    result = compare_zemax.compare_prescription(project, system_of(text))
    assert result["thickness_worst_difference_mm"] == pytest.approx(0.0, abs=1e-9)


@pytest.mark.skipif(not turned_round_check.PROBE.is_file(), reason="Zemax's probe is not in git")
def test_zemaxs_rays_through_the_turned_round_file_are_the_surrogates_inverse():
    found = turned_round_check.largest_differences(turned_round_check.PROBE, 4.7)
    assert found["position_mm"] < 1e-9 and found["slope"] < 1e-11 and found["path_waves"] < 1e-6
    misplaced = turned_round_check.largest_differences(turned_round_check.PROBE, 0.0)
    assert misplaced["position_mm"] > 1.0


def zmx_text_of(data: bytes) -> str:
    """The text of a vendor's lens file as unpacked from its archive."""
    from evaluation_tools.from_zemax.zemax_glass import zmx_text

    return zmx_text(data).replace("\r\n", "\n")
