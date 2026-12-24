"""The prescription and glasses of the source-plane designs of raycrafter #552, from their Zemax
run of 2026-12-24: the export's surfaces at the source plane are no element of the design, and a
cage cube is the openings Save ZMX writes."""

import json

import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter import compare_zemax, folds

DESIGNS = (
    "aperture_in_front_of_source_tilted_beams",
    "cube_source_on_entry_face_in_water",
    "cube_source_on_entry_face_in_water_filled_stop",
)


def project_and_system(design: str) -> tuple[dict, dict]:
    """The design's ``.raycrafter`` project and Zemax's ``system.json`` of its export."""
    folder = REPO_ROOT / "designs" / "from_raycrafter" / design
    project = json.loads((folder / f"{design}.raycrafter").read_text(encoding="utf-8"))
    system_path = folder / "Zemax_reference_output" / "as_exported" / "system.json"
    return project, json.loads(system_path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("design", DESIGNS)
def test_every_surface_of_the_project_is_one_of_zemaxs(design: str) -> None:
    # They raised before: 4 surfaces against 5 (the stop behind the aperture in front), a cube
    # with no diameter, and 10 against 11 (the stop on the cube's entry face, raycrafter #549).
    project, system = project_and_system(design)

    compared = compare_zemax.compare_prescription(compare_zemax.with_cube_openings(project), system)

    assert compared["glasses_agree"]
    assert compared["thickness_worst_difference_mm"] < 1e-9
    assert compared["curvature_worst_difference_per_mm"] == 0.0
    assert compared["semi_diameter_worst_difference_mm"] < 1e-9


def test_the_stop_behind_an_aperture_in_front_of_the_source_plane_joins_its_gaps() -> None:
    # The 3 mm aperture 8 mm in front of the source plane, the stop there 20 mm from the lens:
    # one gap of 28 mm, as in the project.
    project, system = project_and_system(DESIGNS[0])

    surfaces, _, _ = folds.straight_path(system, project)

    assert [(each["surface"], each["thickness_mm"]) for each in surfaces][:2] == [
        (1, 28.0),
        (3, 4.0),
    ]


def test_the_stop_on_a_cubes_entry_face_is_the_source_stop() -> None:
    project, system = project_and_system(DESIGNS[1])
    project = compare_zemax.with_cube_openings(project)  # the cube as the openings Zemax has

    assert project["elements"][0]["type"] == "aperture"
    assert folds.is_source_stop(system["surfaces"][1], project)
    assert not folds.is_source_stop(system["surfaces"][2], project)  # the entry face itself
