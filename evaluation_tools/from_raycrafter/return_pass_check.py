"""Whether Zemax puts the axis back behind a tilted return mirror, and lands the light where
RayCrafter does (raycrafter #588), for ``send_light_back_telescope`` and ``send_light_back_tilted``.

RayCrafter writes the tilted mirror between two coordinate breaks. The second has the negated
angles and the order flag (``PARM 6``) 1, so that it undoes the first exactly; with the flag
ignored the axes behind it would stay turned by about 0.03 degrees about z. This reads
``as_exported/surfaces.csv`` (Zemax's own global frame of every surface, and each field's chief ray)
and ``fields.csv`` and says pass or fail:

1. every surface stands where the exported file puts it by Zemax's documented rules
   (``frames_of_zmx``);
2. each lens met on the way back stands, face by face, where it stood on the way out;
3. behind the return mirror the tilted design's frames are those of the other design, which has
   no break there (no calculation of ours is in this one);
4. each field's chief ray lands at RayCrafter's x and y, signs included.

A return pass through a beam splitter cube has other mirrors: ``cube_pass_check``.
The rays, spot, wavefront, MTF and footprints are compared by ``compare_zemax``. Run on any
machine once Zemax has been run on both designs::

    uv run python -m evaluation_tools.from_raycrafter.return_pass_check
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
STRAIGHT, TILTED = "send_light_back_telescope", "send_light_back_tilted"
OUTPUT = Path("Zemax_reference_output") / "as_exported"
AXES_TOLERANCE = 1e-9  # of a rotation matrix's elements; the flag ignored gives 5e-4
PLACE_TOLERANCE_MM = 1e-8
CHIEF_RAY_TOLERANCE_MM = 1e-6


class Frame(NamedTuple):
    """A surface's vertex (mm) and axes (its local x, y and z as columns), in the axes of
    surface 1, Zemax's global reference."""

    vertex: np.ndarray
    axes: np.ndarray


def rotation(axis: int, angle_deg: float) -> np.ndarray:
    """The rotation about x, y or z (0, 1, 2) by the right-hand rule."""
    cosine, sine = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    first, second = (axis + 1) % 3, (axis + 2) % 3
    turned = np.eye(3)
    turned[first, first] = turned[second, second] = cosine
    turned[second, first], turned[first, second] = sine, -sine
    return turned


def zmx_surfaces(text: str) -> list[dict]:
    """Each surface of a ``.zmx``: its ``type``, thickness (``disz``), glass (None in air) and
    the parameters (``parm``) of a coordinate break."""
    surfaces: list[dict] = []
    for line in text.splitlines():
        words = line.split()
        if line.startswith("SURF "):
            surfaces.append({"type": "", "disz": 0.0, "glass": None, "parm": {}})
        elif surfaces and words and words[0] == "TYPE":
            surfaces[-1]["type"] = words[1]
        elif surfaces and words and words[0] == "DISZ":
            surfaces[-1]["disz"] = float(words[1].replace("INFINITY", "inf"))
        elif surfaces and words and words[0] == "GLAS":
            surfaces[-1]["glass"] = words[1]
        elif surfaces and words and words[0] == "PARM":
            surfaces[-1]["parm"][int(words[1])] = float(words[2])
    return surfaces


def frames_of_zmx(text: str, honour_order: bool = True) -> dict[int, Frame]:
    """The frame of every surface but the object, by Zemax's documented rules.

    A coordinate break first decentres and then tilts about its x, y and z; with its order flag
    set it tilts about z, y and x and then decentres. Each surface is at the end of the last one's
    thickness along the local z.

    Parameters
    ----------
    text
        The ``.zmx``.
    honour_order
        False works out where the surfaces would be if the order flag were ignored.
    """
    vertex, axes = np.zeros(3), np.eye(3)
    frames = {}
    for number, surface in enumerate(zmx_surfaces(text)[1:], start=1):
        if surface["type"] == "COORDBRK":
            parm = surface["parm"]
            decentre = np.array([parm.get(1, 0.0), parm.get(2, 0.0), 0.0])
            tilts = [rotation(axis, parm.get(axis + 3, 0.0)) for axis in range(3)]
            if parm.get(6, 0.0) and honour_order:
                axes = axes @ tilts[2] @ tilts[1] @ tilts[0]
                vertex = vertex + axes @ decentre
            else:
                vertex = vertex + axes @ decentre
                axes = axes @ tilts[0] @ tilts[1] @ tilts[2]
        frames[number] = Frame(vertex, axes)
        vertex = vertex + surface["disz"] * axes[:, 2]
    return frames


def zemax_frames(path: Path) -> dict[int, Frame]:
    """Zemax's own frame of every surface, from the first field's rows of ``surfaces.csv``."""
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    frames = {}
    for row in rows:
        if row["field"] != rows[0]["field"]:
            break
        axes = [[float(row[f"global_r{i}{j}"]) for j in (1, 2, 3)] for i in (1, 2, 3)]
        vertex = np.array([float(row[f"global_{axis}_mm"]) for axis in "xyz"])
        frames[int(float(row["surface"]))] = Frame(vertex, np.array(axes))
    return frames


def apart(first: Frame, second: Frame) -> tuple[float, float]:
    """How far two frames are apart: vertices (mm), and the largest difference of the axes."""
    return (
        float(np.abs(first.vertex - second.vertex).max()),
        float(np.abs(first.axes - second.axes).max()),
    )


def return_faces(text: str) -> list[tuple[int, int]]:
    """The faces of the lenses met twice: (surface on the way out, surface on the way back).

    They are the lens faces between the first surface and the return mirror (the middle one of
    the three mirrors), met in the opposite order behind it.
    """
    surfaces = zmx_surfaces(text)
    mirrors = [number for number, each in enumerate(surfaces) if each["glass"] == "MIRROR"]
    faces = [
        number
        for number, each in enumerate(surfaces)
        if 0 < number < len(surfaces) - 1
        and each["type"] != "COORDBRK"
        and each["glass"] != "MIRROR"
    ]
    out = [number for number in faces if number < mirrors[1]]
    back = [number for number in faces if number > mirrors[1]][: len(out)]
    return list(zip(out, reversed(back), strict=True))


def geometry_checks(
    tilted_text: str, tilted: dict[int, Frame], straight: dict[int, Frame]
) -> list[tuple[str, float, float]]:
    """The first three checks of the module: what, and the largest difference of the places
    (mm) and of the axes."""
    expected = frames_of_zmx(tilted_text)
    behind = zmx_surfaces(tilted_text)
    mirrors = [number for number, each in enumerate(behind) if each["glass"] == "MIRROR"]
    second_break = mirrors[1] + 1
    extra = len(tilted) - len(straight)  # the two breaks round the tilted mirror

    pairs = {
        "every surface is where the file puts it": [
            apart(tilted[number], expected[number]) for number in expected
        ],
        # A lens met from behind has its z along the first pass's -z only where the mirrors in
        # between turn it so; the vertex is what must be the same.
        "each face met again is where it was": [
            (apart(tilted[out], tilted[back])[0], 0.0) for out, back in return_faces(tilted_text)
        ],
        "behind the tilted mirror all is as without the tilt": [
            apart(tilted[number], straight[number - extra])
            for number in range(second_break + 1, len(tilted))  # the image is at its own focus
        ],
    }
    return [
        (what, max(place for place, _ in found), max(axes for _, axes in found))
        for what, found in pairs.items()
    ]


def chief_rays_mm(path: Path) -> list[tuple[float, float]]:
    """Each field's chief ray at the image (x, y in mm), from ``fields.csv``."""
    with path.open(encoding="utf-8", newline="") as stream:
        return [
            (float(row["chief_x_mm"]), float(row["chief_y_mm"])) for row in csv.DictReader(stream)
        ]


def raycrafter_chief_rays_mm(name: str) -> list[tuple[float, float]]:
    """RayCrafter's chief rays at the image, x and y in the axes Zemax has there."""
    from raycrafter import Bench

    bench = Bench.from_project(FROM_RAYCRAFTER / name / f"{name}.raycrafter")
    return [tuple(point) for point in bench.summary().chief_ray_image_mm]


def main() -> int:
    """Print each check with its numbers; return 1 if one fails or Zemax has not been run."""
    folders = {name: FROM_RAYCRAFTER / name / OUTPUT for name in (STRAIGHT, TILTED)}
    missing = [name for name, folder in folders.items() if not (folder / "surfaces.csv").exists()]
    if missing:
        print(f"Zemax has not been run on {' and '.join(missing)}.")
        return 1
    failed = False
    text = (FROM_RAYCRAFTER / TILTED / f"{TILTED}.zmx").read_text(encoding="utf-8")
    frames = {name: zemax_frames(folder / "surfaces.csv") for name, folder in folders.items()}
    for what, place_mm, axes in geometry_checks(text, frames[TILTED], frames[STRAIGHT]):
        passed = place_mm <= PLACE_TOLERANCE_MM and axes <= AXES_TOLERANCE
        failed |= not passed
        print(f"{'PASS' if passed else 'FAIL'}  {what}: {place_mm:.1e} mm, axes {axes:.1e}")
    for name, folder in folders.items():
        ours, theirs = raycrafter_chief_rays_mm(name), chief_rays_mm(folder / "fields.csv")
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
