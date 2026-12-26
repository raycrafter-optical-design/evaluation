"""Beam splitter cubes that turn the light (raycrafter #592): the comparison knows them, and its
checks fail on a file with a fault in it. ``zmx_light_trace`` stands in for Zemax."""

import math
import re

import numpy as np
import pytest
from zmx_light_trace import blocks_of, layouts_of, light_at_image, system_of

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter import folds
from evaluation_tools.from_raycrafter.compare_zemax import (
    compare_prescription,
    element_faces,
    glass_surface_positions,
    project_surfaces,
)
from evaluation_tools.from_raycrafter.cube_pass_check import (
    DESIGNS,
    FROM_RAYCRAFTER,
    geometry_checks,
    pairs_met_twice,
    raycrafter_places,
    surfaces_of_elements,
)
from evaluation_tools.from_raycrafter.return_pass_check import (
    CHIEF_RAY_TOLERANCE_MM,
    frames_of_zmx,
    raycrafter_chief_rays_mm,
)

TURNS, RETURNS = DESIGNS
# RayCrafter's index of each glass at the designs' 632.8 nm (its own trace's)
INDICES = {"N-BK7": 1.5150891983370924, "SF5": 1.6684568001479518, "N-SF1": 1.712472750112124}
# The entry face, the diagonal and the face the turned light leaves by; the diagonal's break angle
TURNED_CUBE = {TURNS: (5, 7, 9), RETURNS: (13, 15, 17)}
TILT = {TURNS: "PARM 3 45.0", RETURNS: "PARM 4 45.0"}
WHOLE = "the cube is whole, its turned light on the side the design says"
TWICE = "what is met twice stands where it stood"
IN_SPACE = "the cube and the image are where RayCrafter has them in space"


def exported(name: str) -> str:
    return (FROM_RAYCRAFTER / name / f"{name}.zmx").read_text(encoding="utf-8")


def project_of(name: str) -> dict:
    return load_json(FROM_RAYCRAFTER / name / f"{name}.raycrafter")


def with_surface(text: str, number: int, old: str, new: str) -> str:
    """The file with ``old`` (a regular expression) replaced once on one surface."""
    parts = re.split(r"(?m)^(?=SURF )", text)
    parts[number + 1], count = re.subn(old, new, parts[number + 1], count=1)
    assert count == 1, (number, old)
    return "".join(parts)


def wrong_side(name: str) -> str:
    """The cube turned about the light by half a turn: both breaks tilted the other way."""
    text, tilt = exported(name), TILT[name]
    diagonal = TURNED_CUBE[name][1]
    for number in (diagonal - 1, diagonal + 1):
        text = with_surface(text, number, tilt, tilt.replace("45", "-45"))
    return text


def wrong_way(name: str) -> str:
    """The distance behind the diagonal with the other sign."""
    text, number = exported(name), TURNED_CUBE[name][1] + 1
    (distance,) = blocks_of(text)[number]["DISZ"]
    return with_surface(text, number, rf"DISZ {re.escape(distance)}", f"DISZ {-float(distance)}")


def without_glass(name: str) -> str:
    return with_surface(exported(name), TURNED_CUBE[name][0], r"  GLAS.*\n", "")


def with_diagonal(name: str, change) -> str:
    """The file with the diagonal's half widths (x, y) changed."""
    text, number = exported(name), TURNED_CUBE[name][1]
    x, y = blocks_of(text)[number]["SQAP"][:2]
    new = " ".join(str(each) for each in change(float(x), float(y)))
    return with_surface(text, number, rf"SQAP {re.escape(x)} {re.escape(y)}", f"SQAP {new}")


def swapped(x: float, y: float) -> tuple[float, float]:
    return y, x


def full_as_half(x: float, y: float) -> tuple[float, float]:
    return 2 * x, 2 * y


# ----------------------------------------------------------------- the project's side ---
def cube(**settings) -> dict:
    return {
        "type": folds.CUBE_TYPE,
        "front_z_mm": 20.0,
        "size_mm": 10.0,
        "material": "N-BK7",
        "turn_deg": 90.0,
        "turns": True,
    } | settings


def test_a_cube_is_a_square_plate_as_long_as_it_is_wide_whether_it_turns_the_light_or_not():
    for turns in (True, False):
        front, back = element_faces(cube(turns=turns))
        assert (front["thickness_after_mm"], front["material_after"]) == (10.0, "N-BK7")
        assert (front["radius_mm"], back["radius_mm"], back["material_after"]) == (
            None,
            None,
            "air",
        )
        project = {"image_z_mm": 50.0, "elements": [cube(turns=turns)]}
        rows = project_surfaces(project)
        assert [row["thickness_mm"] for row in rows] == [10.0, 20.0]
        assert [row["rectangle_half_mm"] for row in rows] == [[5.0, 5.0]] * 2
        assert glass_surface_positions(project) == [0]


def test_the_diagonal_of_a_cube_that_turns_the_light_is_one_of_the_mirrors():
    mirror = {"type": folds.MIRROR_TYPE, "front_z_mm": 60.0}
    straight, turned = cube(turns=False), cube(front_z_mm=80.0)
    (first, diagonal) = folds.project_mirrors({"elements": [straight, mirror, turned]})
    assert first is mirror and diagonal["front_z_mm"] == 85.0
    along = 10.0 / math.sqrt(2.0)
    assert folds.half_sizes_mm(diagonal) == pytest.approx((5.0, along))  # turned to y
    sideways = folds.cube_diagonal(cube(turn_deg=180.0))
    assert folds.half_sizes_mm(sideways) == pytest.approx((along, 5.0))


# -------------------------------------------------- the export against the comparison ---
@pytest.mark.parametrize("name", DESIGNS)
def test_the_exported_prescription_and_diagonal_are_the_projects(name):
    project, system = project_of(name), system_of(exported(name), INDICES)
    found = compare_prescription(project, system)
    assert found["glasses_agree"]
    for key in ("curvature_worst_difference_per_mm", "thickness_worst_difference_mm"):
        assert found[key] < 1e-9
    assert found["semi_diameter_worst_difference_mm"] < 1e-9
    mirrors = folds.compare_mirrors(project, system, layouts_of(system))
    assert mirrors["count"] == (1 if name == TURNS else 2)
    assert mirrors["position_worst_difference_mm"] < 1e-9
    assert mirrors["outline_worst_difference_mm"] < 1e-9


@pytest.mark.parametrize("name", DESIGNS)
def test_lost_glass_and_a_wrong_diagonal_show_in_the_prescription(name):
    project = project_of(name)
    lost = system_of(without_glass(name), INDICES)
    assert not compare_prescription(project, lost)["glasses_agree"]
    for change in (swapped, full_as_half):
        system = system_of(with_diagonal(name, change), INDICES)
        mirrors = folds.compare_mirrors(project, system, layouts_of(system))
        assert mirrors["outline_worst_difference_mm"] > 1.0


# ------------------------------------------------------------- the light, by the trace ---
@pytest.mark.parametrize("name", DESIGNS)
def test_a_trace_of_the_file_lands_the_light_where_raycrafter_does(name):
    fields_deg = [field["angle_deg"] for field in project_of(name)["fields"]]
    for field_deg, ours in zip(fields_deg, raycrafter_chief_rays_mm(name), strict=True):
        found = light_at_image(exported(name), INDICES, field_deg, rings=10)
        assert math.dist(ours, found.chief_mm) < CHIEF_RAY_TOLERANCE_MM


@pytest.mark.parametrize("name", DESIGNS)
def test_the_numbers_asked_of_zemax_tell_each_fault_apart(name):
    field_deg = project_of(name)["fields"][-1]["angle_deg"]

    def light(text, **settings):
        return light_at_image(text, INDICES, field_deg, **settings)

    right = light(exported(name))
    assert 0.97 < right.share_through < 1.0  # the cube cuts a little of the light
    # The spot: glass lost in the cube, or behind its diagonal only
    assert abs(light(without_glass(name)).rms_spot_um - right.rms_spot_um) > 2.0
    behind = light(exported(name), mirror_keeps_glass=False)
    assert abs(behind.rms_spot_um - right.rms_spot_um) > 2.0
    # The light through: the diagonal's half widths swapped, or read as full widths
    assert light(with_diagonal(name, swapped)).share_through < right.share_through - 0.3
    halved = with_diagonal(name, lambda x, y: (x / 2, y / 2))
    assert light(halved).share_through < right.share_through - 0.7
    # A cube on the wrong side changes neither: only its place in space tells (below)
    mirrored = light(wrong_side(name))
    assert mirrored.rms_spot_um == pytest.approx(right.rms_spot_um)
    assert mirrored.share_through == right.share_through


# ----------------------------------------------------------------- the places in space ---
def checks_of(name: str, given: str) -> dict:
    """The geometry checks if Zemax were given the text ``given`` in place of the export."""
    checks = geometry_checks(given, project_of(name), frames_of_zmx(given), raycrafter_places(name))
    return {check.what: check for check in checks}


@pytest.mark.parametrize("name", DESIGNS)
def test_the_cube_and_the_image_are_in_place_as_exported(name):
    checks = checks_of(name, exported(name))
    assert set(checks) >= {WHOLE, IN_SPACE} and (TWICE in checks) == (name == RETURNS)
    assert all(check.passed for check in checks.values()), checks


@pytest.mark.parametrize("name", DESIGNS)
@pytest.mark.parametrize("fault", [wrong_side, wrong_way])
def test_a_cube_on_the_wrong_side_or_a_distance_reversed_fails(name, fault):
    checks = checks_of(name, fault(name))
    for what in (WHOLE, IN_SPACE):
        assert checks[what].place_mm > 5.0, what


def test_a_cube_met_again_in_another_place_fails():
    # The way back 1 mm short: the cube is whole, but no longer where the light first met it
    short = with_surface(exported(RETURNS), 12, r"DISZ -30\.0", "DISZ -29.0")
    checks = checks_of(RETURNS, short)
    assert checks[WHOLE].passed
    assert checks[TWICE].place_mm == pytest.approx(1.0)
    assert not checks[IN_SPACE].passed


def test_zemax_reading_the_file_otherwise_fails_the_first_check():
    text = exported(RETURNS)
    ignored = frames_of_zmx(text, honour_order=False)
    first = geometry_checks(text, project_of(RETURNS), ignored, raycrafter_places(RETURNS))[0]
    assert first.what == "every surface is where the file puts it" and not first.passed


def test_the_file_is_read_element_by_element():
    placed = surfaces_of_elements(exported(RETURNS), project_of(RETURNS))
    lens, back, last = [4, 5, 6], [10, 11, 12], [18, 19, 20]
    assert placed == [[2, 3], lens, [8], back, [13, 15, 17], last]
    assert pairs_met_twice(project_of(RETURNS), placed) == [(3, 13), (4, 12), (5, 11), (6, 10)]
    with pytest.raises(ValueError, match="are not a beam_splitter_cube"):
        surfaces_of_elements(exported(RETURNS), project_of(TURNS) | {"elements": [cube()]})


def test_the_stand_in_reads_a_mirror_as_a_mirror():
    # A 45 degree mirror between two breaks turns the axis to +y: the light lands on it
    text = exported(TURNS)
    image = frames_of_zmx(text)[10]
    assert np.allclose(image.vertex, [0.0, 46.017, 81.5])
    on_axis = light_at_image(text, INDICES, 0.0, rings=5)
    assert on_axis.share_through == 1.0 and np.allclose(on_axis.chief_mm, 0.0, atol=1e-9)
