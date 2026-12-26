"""Whether Zemax finds a beam splitter cube, and the image beyond it, where RayCrafter has them
(raycrafter #592), for ``cube_turns_focusing_light`` and ``cube_return_pass_tilted_mirror``.

RayCrafter writes a cube that turns the light as its entry face, a break, the diagonal as a mirror,
a break and the face the light leaves by, all in one block of glass. In the second design the light
goes straight through the cube, comes back from a tilted mirror and is turned out of the cube's side:
the cube is in the file twice and must be one cube in space. This reads
``as_exported/surfaces.csv`` (Zemax's own global frame of every surface) and ``fields.csv`` and says
pass or fail:

1. every surface stands where the exported file puts it by Zemax's documented rules
   (``return_pass_check.frames_of_zmx``);
2. each cube is whole: its diagonal through its middle, its faces half its size away, the turned
   light's on the side the design says, all square to each other;
3. what is met twice stands where it stood, the cube and each face of the lenses;
4. the cube's faces, its diagonal and the image are where RayCrafter's ``position_in_space`` has
   them;
5. each field's chief ray lands at RayCrafter's x and y, signs included.

A cube on the wrong side changes no spot, only 2 to 4. ``return_pass_check`` is for the designs with
three mirrors. The rays, the light that gets through, the glass and the diagonal's half widths are
compared by ``compare_zemax``. Run on any machine once Zemax has been run on both designs::

    uv run python -m evaluation_tools.from_raycrafter.cube_pass_check
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable
from typing import NamedTuple

import numpy as np

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.export_record import zemax_output_is_stale
from evaluation_tools.from_raycrafter.folds import CUBE_TYPE, MIRROR_TYPE
from evaluation_tools.from_raycrafter.return_pass_check import (
    AXES_TOLERANCE,
    CHIEF_RAY_TOLERANCE_MM,
    FROM_RAYCRAFTER,
    OUTPUT,
    PLACE_TOLERANCE_MM,
    Frame,
    apart,
    chief_rays_mm,
    frames_of_zmx,
    raycrafter_chief_rays_mm,
    zemax_frames,
    zmx_surfaces,
)

DESIGNS = ("cube_turns_focusing_light", "cube_return_pass_tilted_mirror")

PlaceOf = Callable[[float], np.ndarray]  # a z along the light (mm) -> x, y, z in space (mm)


class Check(NamedTuple):
    """One line of the result: what, and the largest difference of the places (mm) and axes."""

    what: str
    place_mm: float
    axes: float

    @property
    def passed(self) -> bool:
        return self.place_mm <= PLACE_TOLERANCE_MM and self.axes <= AXES_TOLERANCE


def surfaces_of_elements(text: str, project: dict) -> list[list[int]]:
    """The surface numbers of each element of the project in its exported file, in the order the
    light meets them: a lens's faces; a cube's two, with its diagonal between them where it turns
    the light; a flat mirror's one.

    Raises
    ------
    ValueError
        If the file has not one surface for each, with a stop at the source in front of them.
    """
    surfaces = zmx_surfaces(text)
    numbers = [
        number for number, each in enumerate(surfaces) if number and each["type"] != "COORDBRK"
    ][1:-1]  # neither the stop at the source nor the image
    found = []
    for element in project["elements"]:
        if element["type"] == CUBE_TYPE:
            count, mirror = (3, 1) if element["turns"] else (2, None)
        elif element["type"] == MIRROR_TYPE:
            count, mirror = 1, 0
        else:
            count, mirror = len(element["surfaces"]), None
        own, numbers = numbers[:count], numbers[count:]
        mirrors = [at for at, number in enumerate(own) if surfaces[number]["glass"] == "MIRROR"]
        if len(own) != count or mirrors != ([] if mirror is None else [mirror]):
            raise ValueError(f"the file's surfaces {own} are not a {element['type']}")
        found.append(own)
    if numbers:
        raise ValueError(f"surfaces {numbers} belong to no element of the project")
    return found


def off_square(first: Frame, second: Frame) -> float:
    """How far two frames' axes are from being the same but for quarter turns and signs."""
    between = np.abs(first.axes.T @ second.axes)
    return float(np.abs(between - np.round(between)).max())


def whole_cube(cube: dict, entry: Frame, diagonal: Frame, leaving: Frame) -> tuple[float, float]:
    """How far the surfaces of a cube that turns the light are from one cube with its diagonal:
    the places (mm) and the axes. The side is that of the project, in the axes of surface 1: no
    mirror in front of the cube may have turned the path's x and y."""
    half_mm, turn = 0.5 * cube["size_mm"], math.radians(cube["turn_deg"])
    side = np.array([math.cos(turn), math.sin(turn), 0.0])
    off_entry = abs(float(np.linalg.norm(entry.vertex - diagonal.vertex)) - half_mm)
    off_leaving = float(np.abs(leaving.vertex - diagonal.vertex - half_mm * side).max())
    # The entry face is square to the way in, and the diagonal's normal half way between the two
    inwards = (diagonal.vertex - entry.vertex) / half_mm
    normal = (side - inwards) / math.sqrt(2.0)
    off_normal = 1.0 - abs(float(normal @ diagonal.axes[:, 2]))
    off_axes = np.max([off_square(entry, leaving), off_normal])
    return float(np.max([off_entry, off_leaving])), float(off_axes)


def pairs_met_twice(project: dict, placed: list[list[int]]) -> list[tuple[int, int]]:
    """The surfaces that are one face in space: (on the way out, on the way back), for every
    element in front of the mirror that sends the light back. A cube turned out of has only its
    face towards that mirror in common, as the light then leaves by another."""
    elements = project["elements"]
    returning = [
        number
        for number, element in enumerate(elements)
        if element["type"] == MIRROR_TYPE and element["incidence_deg"] == 0.0
    ]
    if not returning:
        return []
    (mirror,) = returning
    pairs = []
    for number in range(mirror):
        out, back = placed[number], placed[2 * mirror - number]
        if elements[number]["type"] == CUBE_TYPE:
            pairs.append((out[-1], back[0]))
        else:
            pairs += zip(out, reversed(back), strict=True)
    return pairs


def geometry_checks(
    text: str, project: dict, frames: dict[int, Frame], place_of: PlaceOf
) -> list[Check]:
    """The first four checks of the module on ``frames``, each surface's place in space.

    Parameters
    ----------
    text
        The ``.zmx`` Zemax was given.
    project
        The ``.raycrafter`` project.
    frames
        Zemax's own frame of every surface (``return_pass_check.zemax_frames``).
    place_of
        RayCrafter's place in space of a z along the light, in the axes of surface 1.
    """
    expected, placed = frames_of_zmx(text), surfaces_of_elements(text, project)
    cubes = [
        (element, own)
        for element, own in zip(project["elements"], placed, strict=True)
        if element["type"] == CUBE_TYPE
    ]

    def largest(what: str, found: list[tuple[float, float]]) -> Check:
        # numpy's max: a NaN, a place Zemax does not give, fails and is not passed over
        places, axes = np.array(found, dtype=float).T
        return Check(what, float(places.max()), float(axes.max()))

    checks = [
        largest(
            "every surface is where the file puts it",
            [apart(frames[number], expected[number]) for number in expected],
        ),
        largest(
            "the cube is whole, its turned light on the side the design says",
            [
                whole_cube(cube, *(frames[number] for number in own))
                for cube, own in cubes
                if cube["turns"]
            ],
        ),
    ]
    twice = [
        (float(np.abs(frames[out].vertex - frames[back].vertex).max()), 0.0)
        for out, back in pairs_met_twice(project, placed)
    ]
    straight = [own for cube, own in cubes if not cube["turns"]]
    turned = [own for cube, own in cubes if cube["turns"]]
    if twice and straight and turned:  # the same cube: its middle too, and its faces square
        (entry, back_face), (again, diagonal, _) = straight[0], turned[0]
        middle = 0.5 * (frames[entry].vertex + frames[back_face].vertex)
        twice.append(
            (
                float(np.abs(middle - frames[diagonal].vertex).max()),
                off_square(frames[entry], frames[again]),
            )
        )
    if twice:
        checks.append(largest("what is met twice stands where it stood", twice))

    places = [(max(frames), project["image_z_mm"])]
    for cube, own in cubes:
        steps = (0.0, 0.5, 1.0) if cube["turns"] else (0.0, 1.0)
        places += [
            (number, cube["front_z_mm"] + step * cube["size_mm"])
            for number, step in zip(own, steps, strict=True)
        ]
    checks.append(
        largest(
            "the cube and the image are where RayCrafter has them in space",
            [
                (float(np.abs(frames[number].vertex - place_of(z_mm)).max()), 0.0)
                for number, z_mm in places
            ],
        )
    )
    return checks


def raycrafter_places(name: str) -> PlaceOf:
    """RayCrafter's place in space of a z along the light, from the source plane, where the
    file's surface 1 is."""
    from raycrafter import Bench

    bench = Bench.from_project(FROM_RAYCRAFTER / name / f"{name}.raycrafter")
    source = np.array([0.0, 0.0, bench.source_z_mm])
    return lambda z_mm: np.array(bench.position_in_space(z_mm), dtype=float) - source


def main() -> int:
    """Print each check with its numbers; return 1 if one fails or Zemax has not been run."""
    failed = False
    for name in DESIGNS:
        folder = FROM_RAYCRAFTER / name
        if not (folder / OUTPUT / "surfaces.csv").exists():
            print(f"Zemax has not been run on {name}.")
            failed = True
            continue
        if zemax_output_is_stale(folder):
            print(f"Zemax's output of {name} is of another exported file.")
            failed = True
            continue
        text = (folder / f"{name}.zmx").read_text(encoding="utf-8")
        project = load_json(folder / f"{name}.raycrafter")
        frames = zemax_frames(folder / OUTPUT / "surfaces.csv")
        for check in geometry_checks(text, project, frames, raycrafter_places(name)):
            failed |= not check.passed
            print(
                f"{'PASS' if check.passed else 'FAIL'}  {name}: {check.what}: "
                f"{check.place_mm:.1e} mm, axes {check.axes:.1e}"
            )
        ours, theirs = raycrafter_chief_rays_mm(name), chief_rays_mm(folder / OUTPUT / "fields.csv")
        for number, (mine, zemax) in enumerate(zip(ours, theirs, strict=True), start=1):
            passed = math.dist(mine, zemax) <= CHIEF_RAY_TOLERANCE_MM
            failed |= not passed
            print(
                f"{'PASS' if passed else 'FAIL'}  {name}, field {number}: chief ray at "
                f"({zemax[0]:.6f}, {zemax[1]:.6f}) mm, RayCrafter ({mine[0]:.6f}, {mine[1]:.6f})"
            )
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
