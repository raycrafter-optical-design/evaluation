"""The two designs that send the light back (raycrafter #588): the exported breaks, and the check
that Zemax puts the axis back. No Zemax."""

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.return_pass_check import (
    AXES_TOLERANCE,
    FROM_RAYCRAFTER,
    OUTPUT,
    PLACE_TOLERANCE_MM,
    STRAIGHT,
    TILTED,
    apart,
    frames_of_zmx,
    geometry_checks,
    return_faces,
    rotation,
    zemax_frames,
    zmx_surfaces,
)


def exported(name: str) -> str:
    return (FROM_RAYCRAFTER / name / f"{name}.zmx").read_text(encoding="utf-8")


def test_the_second_break_has_the_negated_angles_and_the_order_flag():
    surfaces = zmx_surfaces(exported(TILTED))
    mirrors = [number for number, each in enumerate(surfaces) if each["glass"] == "MIRROR"]
    assert len(mirrors) == 3
    first, second = (surfaces[mirrors[1] + step]["parm"] for step in (-1, 1))
    assert first[6] == 0.0 and second[6] == 1.0
    assert first[3] == -second[3] != 0.0 and first[4] == -second[4] != 0.0
    assert sum(each["type"] == "COORDBRK" for each in surfaces) == 6
    straight = zmx_surfaces(exported(STRAIGHT))
    assert sum(each["type"] == "COORDBRK" for each in straight) == 4


def test_the_mirror_is_tilted_by_two_degrees_towards_thirty():
    """From the axes alone: the mirror's normal in the bench's x and y, 2 degrees off the axis."""
    surfaces = zmx_surfaces(exported(TILTED))
    mirror = [number for number, each in enumerate(surfaces) if each["glass"] == "MIRROR"][1]
    parm = surfaces[mirror - 1]["parm"]
    normal = (rotation(0, parm[3]) @ rotation(1, parm[4]))[:, 2]
    assert np.degrees(np.arccos(normal[2])) == pytest.approx(2.0, abs=1e-9)
    assert np.degrees(np.arctan2(normal[1], normal[0])) == pytest.approx(30.0, abs=1e-6)


def test_the_check_passes_as_exported_and_fails_if_zemax_ignored_the_order_flag():
    text = exported(TILTED)
    straight = frames_of_zmx(exported(STRAIGHT))
    assert return_faces(text)[0] == (1, 21) and len(return_faces(text)) == 6
    for _, place_mm, axes in geometry_checks(text, frames_of_zmx(text), straight):
        assert place_mm <= PLACE_TOLERANCE_MM and axes <= AXES_TOLERANCE
    ignored = frames_of_zmx(text, honour_order=False)
    for _, place_mm, _ in geometry_checks(text, ignored, straight):
        assert place_mm > 0.05


def test_the_frames_worked_out_are_zemaxs_own_on_a_folded_design_it_has_run():
    name = "fold_out_of_plane"
    worked_out = frames_of_zmx(exported(name))
    from_zemax = zemax_frames(FROM_RAYCRAFTER / name / OUTPUT / "surfaces.csv")
    assert set(from_zemax) == set(worked_out)
    for number, frame in worked_out.items():
        place_mm, axes = apart(frame, from_zemax[number])
        assert place_mm <= PLACE_TOLERANCE_MM and axes <= AXES_TOLERANCE
