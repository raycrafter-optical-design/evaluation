"""Beam splitter cubes that turn the light (raycrafter #592): the comparison knows them, and its
checks fail on a file with a fault in it. ``zmx_light_trace`` stands in for Zemax."""

import math
import re

import numpy as np
import pytest
from zmx_light_trace import blocks_of, layouts_of, light_at_image, system_of, trace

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
from evaluation_tools.from_raycrafter.footprint_comparison import compare_surface
from evaluation_tools.from_raycrafter.return_pass_check import (
    CHIEF_RAY_TOLERANCE_MM,
    frames_of_zmx,
    raycrafter_chief_rays_mm,
)
from evaluation_tools.from_zemax.zemax_footprint import rim_pupil
from evaluation_tools.pages.footprint_section import footprint_rows
from evaluation_tools.pages.raycrafter_rows import mirror_rows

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


# --------------------------------- the footprints at the cube, against RayCrafter's own ---
def footprint_rows_of(name: str, given: str, tmp_path) -> dict[str, dict]:
    """The footprint rows of a design if Zemax were given the file ``given``: its rim rays by the
    trace, compared with RayCrafter's footprint diagram of the project."""
    from raycrafter import Bench

    folder = tmp_path / name
    output = folder / "Zemax_reference_output" / "as_exported"
    output.mkdir(parents=True)
    entries = load_json(FROM_RAYCRAFTER / name / "zemax_analyses.json")["footprint"]
    px, py = (np.array(each) for each in rim_pupil())
    for entry in entries:
        number, lines = entry["surface"], ["field,px,py,X,Y,ErrorCode,vignetteCode"]
        for field, light in enumerate(project_of(name)["fields"], start=1):
            landed, stopped_at = trace(given, INDICES, light["angle_deg"], px, py)
            for ray in range(px.size):
                x, y = landed[number][ray]
                code = stopped_at[ray] if stopped_at[ray] <= number else 0
                lines.append(f"{field},{px[ray]!r},{py[ray]!r},{x!r},{y!r},0,{code}")
        text = "\n".join(lines).replace("np.float64(", "").replace(")", "")
        (output / f"footprint_rim_rays_surface_{number}.csv").write_text(text + "\n")
    bench = Bench.from_project(FROM_RAYCRAFTER / name / f"{name}.raycrafter")
    rows = footprint_rows([compare_surface(folder, bench, entry) for entry in entries])
    return {row["label"].split(" (")[0] + ": " + row["label"].split(": ")[-1]: row for row in rows}


def with_face(name: str, position: int, half_width_mm: float) -> str:
    """The file with another half width on one face of the turned cube (0: entry, 2: side)."""
    text, number = exported(name), TURNED_CUBE[name][position]
    x, y = blocks_of(text)[number]["SQAP"][:2]
    new = f"SQAP {half_width_mm} {half_width_mm}"
    return with_surface(text, number, rf"SQAP {re.escape(x)} {re.escape(y)}", new)


@pytest.mark.parametrize("name", DESIGNS)
def test_the_footprints_match_though_the_cube_stops_light(name, tmp_path):
    rows = footprint_rows_of(name, exported(name), tmp_path)
    assert len(rows) == 6 and {row["result"] for row in rows.values()} == {"match"}, rows


@pytest.mark.parametrize("name", DESIGNS)
@pytest.mark.parametrize("position", [0, 2])
@pytest.mark.parametrize("share", [0.97, 1.03])
def test_a_face_of_another_size_fails_the_footprints(name, position, share, tmp_path):
    half_mm = project_of(name)["elements"][-1 if name == TURNS else -2]["size_mm"] / 2
    changed = with_face(name, position, share * half_mm)
    in_file = compare_prescription(project_of(name), system_of(changed, INDICES))
    assert in_file["semi_diameter_worst_difference_mm"] > 0.1  # the file's own numbers, always
    rows = footprint_rows_of(name, changed, tmp_path)
    failed = [label for label, row in rows.items() if row["result"] == "fail"]
    if position == 2 and share > 1:
        assert not failed  # no light changes: the diagonal still stops the same rays
        return
    surface = TURNED_CUBE[name][position]
    assert f"Footprint at surface {surface}: rim rays, one by one" in failed


@pytest.mark.parametrize("name", DESIGNS)
def test_a_cube_shifted_across_the_light_fails_the_footprints(name, tmp_path):
    text, first_break = exported(name), TURNED_CUBE[name][1] - 1
    # Only what follows the entry face moves: by 0.05 mm, across the light
    shifted = with_surface(text, first_break, r"PARM 1 0\S*", "PARM 1 0.05")
    rows = footprint_rows_of(name, shifted, tmp_path)
    leaving = TURNED_CUBE[name][2]
    assert rows[f"Footprint at surface {leaving}: rim rays, one by one"]["result"] == "fail"


# ------------------------------------------------------------- faults of other kinds ---
def test_a_break_at_another_angle_or_about_another_axis_fails_in_space():
    for name in DESIGNS:
        diagonal = TURNED_CUBE[name][1]
        tilt, other = TILT[name], TILT[RETURNS if name == TURNS else TURNS]
        for number in (diagonal - 1, diagonal + 1):
            slightly = with_surface(exported(name), number, tilt, tilt.replace("45.0", "44.9"))
            assert not checks_of(name, slightly)[WHOLE].passed
            assert not checks_of(name, slightly)[IN_SPACE].passed
        about_other = with_surface(exported(name), diagonal - 1, tilt, other)
        assert not checks_of(name, about_other)[WHOLE].passed


def test_a_side_face_or_an_image_too_near_fails_in_space():
    for name in DESIGNS:
        diagonal, leaving = TURNED_CUBE[name][1:]
        for number, checks_failed in ((diagonal + 1, {WHOLE, IN_SPACE}), (leaving, {IN_SPACE})):
            text = exported(name)
            (distance,) = blocks_of(text)[number]["DISZ"]
            nearer = f"DISZ {float(distance) * 0.999}"
            changed = with_surface(text, number, rf"DISZ {re.escape(distance)}", nearer)
            checks = checks_of(name, changed)
            assert {what for what, check in checks.items() if not check.passed} == checks_failed


def test_another_glass_on_the_way_back_shows_in_the_prescription():
    text = with_surface(exported(RETURNS), TURNED_CUBE[RETURNS][0], "GLAS N-BK7", "GLAS N-SF1")
    assert not compare_prescription(project_of(RETURNS), system_of(text, INDICES))["glasses_agree"]


def test_a_face_or_a_diagonal_with_no_aperture_is_not_a_match():
    for name in DESIGNS:
        entry, diagonal, _ = TURNED_CUBE[name]
        project = project_of(name)
        bare = system_of(with_surface(exported(name), entry, r"  SQAP.*\n", ""), INDICES)
        found = compare_prescription(project, bare)["semi_diameter_worst_difference_mm"]
        assert not found < 1e-3, name  # NaN, or a real difference
        bare = system_of(with_surface(exported(name), diagonal, r"  SQAP.*\n", ""), INDICES)
        mirrors = folds.compare_mirrors(project, bare, {"mirrors": layouts_of_open(bare)})
        assert mirrors["outline_no_aperture"] == [diagonal]
        assert [row["result"] for row in mirror_rows(mirrors)].count("fail") == 1


def layouts_of_open(system: dict) -> list[dict]:
    """``layouts.json``'s mirrors where one has no aperture."""
    rows = []
    for each in system["surfaces"]:
        if each["material"] == "MIRROR":
            row = {"surface": each["surface"], "aperture_type": each["aperture_type"]}
            if "aperture_max_radius_mm" in each:
                row["MaximumRadius"] = each["aperture_max_radius_mm"]
            rows.append(row)
    return rows


def test_a_place_zemax_does_not_give_fails():
    text = exported(TURNS)
    frames = frames_of_zmx(text)
    frames[7] = frames[7]._replace(vertex=np.full(3, np.nan))
    checks = geometry_checks(text, project_of(TURNS), frames, raycrafter_places(TURNS))
    assert not any(check.passed for check in checks)
