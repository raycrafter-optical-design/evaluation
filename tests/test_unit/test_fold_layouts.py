"""Mirror outlines against Zemax's layouts file, stale pictures, and a mirror's thickness."""

import json

from evaluation_tools.from_raycrafter import folds
from evaluation_tools.from_raycrafter.export_record import fingerprint
from evaluation_tools.pages.raycrafter_rows import mirror_rows
from evaluation_tools.pages.raycrafter_sections import straight_layout_html, zemax_layouts_html
from tests.test_unit.test_folds import PROJECT, folded_system

FIGS = {"figs": {"layout_3d": "x.png"}}


def two_mirror_project():
    mirror = {
        "type": folds.MIRROR_TYPE,
        "front_z_mm": 70.0,
        "shape": "round",
        "diameter_mm": 20.0,
        "turn_deg": 90.0,
    }
    return {**PROJECT, "elements": [PROJECT["elements"][0], mirror]}


def write_layouts(folder, record):
    (folder / folds.LAYOUTS_FOLDER).mkdir()
    (folder / folds.LAYOUTS_FOLDER / "layouts.json").write_text(
        json.dumps(record), encoding="utf-8"
    )


def test_a_layouts_file_without_mirrors_is_not_compared_rather_than_a_crash() -> None:
    result = folds.compare_mirrors(two_mirror_project(), folded_system(), {"zmx": "a.zmx"})

    assert "mirror apertures" in result["outline_not_compared"]
    assert "outline_worst_difference_mm" not in result
    assert "Not compared" in mirror_rows(result)[-1]["note"]


def test_a_missing_layouts_file_says_why_it_was_not_used() -> None:
    result = folds.compare_mirrors(two_mirror_project(), folded_system(), None, "it is stale")

    assert result["outline_not_compared"] == "it is stale"


def test_a_mirror_without_an_aperture_is_not_compared_and_is_named() -> None:
    layouts = {"mirrors": [{"surface": 5, "semi_diameter_mm": 10.0, "aperture_type": "None"}]}

    result = folds.compare_mirrors(two_mirror_project(), folded_system(), layouts)

    assert result["outline_no_aperture"] == [5]
    assert "outline_worst_difference_mm" not in result
    assert "[5]" in mirror_rows(result)[-1]["note"]


def test_a_mirror_whose_surface_number_is_not_in_the_layouts_is_a_failing_row() -> None:
    layouts = {"mirrors": [{"surface": 9, "MaximumRadius": 10.0}]}

    result = folds.compare_mirrors(two_mirror_project(), folded_system(), layouts)

    assert result["outline_missing_surfaces"] == [5]
    assert mirror_rows(result)[-1]["result"] == "fail"


def test_a_round_aperture_is_compared() -> None:
    layouts = {"mirrors": [{"surface": 5, "MaximumRadius": 11.0}]}

    result = folds.compare_mirrors(two_mirror_project(), folded_system(), layouts)

    assert result["outline_worst_difference_mm"] == 1.0


def test_layouts_of_another_export_are_not_used(tmp_path) -> None:
    zmx = tmp_path / "a.zmx"
    zmx.write_bytes(b"one\r\ntwo\r\n")  # Windows line endings are not a change
    write_layouts(tmp_path, {"zmx": "a.zmx", "zmx_sha256": fingerprint(zmx), "mirrors": []})

    assert folds.layouts_problem(tmp_path) == ""
    assert folds.zemax_layouts(tmp_path) is not None

    zmx.write_bytes(b"one\ntwo\nthree\n")

    assert "another export" in folds.layouts_problem(tmp_path)
    assert folds.zemax_layouts(tmp_path) is None


def test_a_stale_layout_gives_a_note_not_a_crash_or_a_picture(tmp_path) -> None:
    (tmp_path / "a.zmx").write_text("changed\n", encoding="utf-8")
    write_layouts(tmp_path, {"zmx": "a.zmx", "zmx_sha256": "0" * 64, "mirrors": []})

    html_text = zemax_layouts_html(tmp_path, FIGS)

    assert "pictures not shown" in html_text
    assert ".png" not in html_text


def test_only_the_saved_views_are_shown(tmp_path) -> None:
    zmx = tmp_path / "a.zmx"
    zmx.write_text("same\n", encoding="utf-8")
    record = {"zmx": "a.zmx", "zmx_sha256": fingerprint(zmx), "views_saved": ["view_x0_y0"]}
    write_layouts(tmp_path, record)
    folder = tmp_path / folds.LAYOUTS_FOLDER
    (folder / "view_x0_y0.png").write_bytes(b"png")
    (folder / "view_oblique.png").write_bytes(b"png from an earlier run")

    html_text = zemax_layouts_html(tmp_path, FIGS)

    # The side view is at the top of the page, so it is not shown a second time here.
    assert "view_x0_y0.png" not in html_text
    assert "view_oblique.png" not in html_text
    assert "views not saved" in html_text
    assert "view_x0_y0" not in html_text.split("views not saved")[1]


def test_a_straight_design_shows_the_oblique_view_and_not_the_side_view_again(tmp_path) -> None:
    zmx = tmp_path / "a.zmx"
    zmx.write_text("same\n", encoding="utf-8")
    views = ["view_x0_y0", "view_x0_y90", "view_x90_y0", "view_oblique"]
    write_layouts(tmp_path, {"zmx": "a.zmx", "zmx_sha256": fingerprint(zmx), "views_saved": views})
    for name in views:
        (tmp_path / folds.LAYOUTS_FOLDER / f"{name}.png").write_bytes(b"png")

    html_text = straight_layout_html(tmp_path)

    assert "view_oblique.png" in html_text and "view_x0_y0.png" not in html_text
    assert "view_x0_y90.png" not in html_text and "view_x90_y0.png" not in html_text
    assert zemax_layouts_html(tmp_path, {"figs": {}}) == ""  # not the folded section as well


def test_a_straight_design_without_pictures_has_no_section(tmp_path) -> None:
    assert straight_layout_html(tmp_path) == ""


def test_a_gap_the_exporter_put_on_the_mirror_goes_to_the_surface_in_front() -> None:
    system = folded_system()
    system["surfaces"][3]["thickness_mm"] = 0.0  # the gap to the mirror, moved ...
    system["surfaces"][5]["thickness_mm"] = -160.0  # ... onto the mirror
    system["surfaces"][6]["thickness_mm"] = 0.0

    surfaces, _, _ = folds.straight_path(system, PROJECT)

    assert surfaces[1]["thickness_mm"] == 160.0


def test_mirrors_are_measured_from_the_black_box_not_the_plane_in_front_of_it() -> None:
    # The export writes the box's back aperture plane (37.8 mm in front of a Thorlabs SL50-2P2,
    # between a scanner's two mirrors) as a flat surface before the box; RayCrafter's black
    # box starts behind it (the scan_system_SL50_TL200_Cousa bench: the mirrors were 37.84 mm off).
    plane = {"type": "Standard", "z_mm": 19.8}
    box = {"type": folds.BLACK_BOX, "z_mm": 57.6}
    lens = {"type": "Standard", "z_mm": 5.0}

    assert folds.first_surface_z_mm([plane, box, plane]) == 57.6
    assert folds.first_surface_z_mm([box, plane]) == 57.6
    assert folds.first_surface_z_mm([lens, plane]) == 5.0
    assert folds.first_surface_z_mm([lens]) == 5.0
