"""The order in which Zemax turns a coordinate break's three tilts (evaluation #202).

Optiland 0.6.3's ``.zmx`` reader turns a ``COORDBRK``'s tilts as ``Rz @ Ry @ Rx``. Zemax's
documentation for order 0 says x, then the new y, then the new z, which is ``Rx @ Ry @ Rz``. The
two agree when only one tilt is not zero, which is why files with one tilt per break read right.
RayCrafter's export of a collimating off-axis parabola tilts a break about two axes, assuming the
documented order (raycrafter #407).

The design ``designs/from_zemax/coordbrk_tilt_order`` is a break tilted 30, 40 and 50 degrees
about x, y and z (order 0), a flat dummy surface 100 mm along the break's z axis and an image
plane 100 mm further on. A collimated on-axis beam, travelling along the global z axis, goes
through it. Zemax's own number for the dummy surface is its global orientation matrix, which
``make_zemax_reference.py`` writes for every surface (``own_fields/surfaces.csv``, the columns
``global_r11`` ... ``global_r33``, the matrix that turns local coordinates into global ones),
with the chief ray's local position and direction cosines there.

:func:`predictions` is what each way of turning gives; :func:`decide` says which one a Zemax run
shows. No Zemax is needed here, and ``tests/test_unit/test_coordbrk_tilt_order.py`` checks the
predictions against Optiland and the decision against made-up Zemax output.

The second design, ``designs/from_raycrafter/oap_collimating_90deg``, is RayCrafter's export of a
collimating off-axis parabola whose first break is tilted about two axes (x -90, y -90).
:func:`exit_direction` reads where its light leaves, in global axes, from Zemax's
``as_exported/surfaces.csv``: along +x if Zemax turns the break as the export assumes.

Run on a Zemax output (the second design's with ``--oap``)::

    uv run python -m evaluation_tools.from_zemax.coordbrk_tilt_order
    uv run python -m evaluation_tools.from_zemax.coordbrk_tilt_order --oap
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.designs import REPO_ROOT

DESIGN_FOLDER = REPO_ROOT / "designs" / "from_zemax" / "coordbrk_tilt_order"
SURFACES_FILE = "Zemax_reference_output/own_fields/surfaces.csv"
OAP_FOLDER = REPO_ROOT / "designs" / "from_raycrafter" / "oap_collimating_90deg"
OAP_SURFACES_FILE = "Zemax_reference_output/as_exported/surfaces.csv"
TILTS_DEG = (30.0, 40.0, 50.0)  # about x, y and z, as the file's PARM 3, 4 and 5
GAP_MM = 100.0  # along the break's z axis to the dummy surface, and from it to the image
DUMMY_SURFACE, IMAGE_SURFACE = 3, 4  # numbers in the file
# A matrix element within this of a prediction (and no other prediction within MARGIN of the
# measurement) counts as a match. Zemax writes these numbers to about 1e-9.
MATCH_TOLERANCE = 1e-5
MARGIN = 0.05


def rotation_x(angle_deg: float) -> np.ndarray:
    """Right-handed turn about x (y towards z), as a matrix on column vectors."""
    c, s = np.cos(np.radians(angle_deg)), np.sin(np.radians(angle_deg))
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def rotation_y(angle_deg: float) -> np.ndarray:
    """Right-handed turn about y (z towards x)."""
    c, s = np.cos(np.radians(angle_deg)), np.sin(np.radians(angle_deg))
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def rotation_z(angle_deg: float) -> np.ndarray:
    """Right-handed turn about z (x towards y)."""
    c, s = np.cos(np.radians(angle_deg)), np.sin(np.radians(angle_deg))
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def orientation(order: str, sign: float = 1.0) -> np.ndarray:
    """The matrix from the break's axes to the axes before it, for the file's tilts.

    Parameters
    ----------
    order : str
        ``"xyz"``: about x, then the new y, then the new z (``Rx @ Ry @ Rz``; Zemax's
        documentation for order 0). ``"zyx"``: ``Rz @ Ry @ Rx``, as Optiland 0.6.3 reads it.
    sign : float
        ``1`` for right-handed tilts, ``-1`` if Zemax's positive tilt were left-handed (the
        tilts negated). Included so that a run that turns the other way is told from a run that
        turns in the other order.
    """
    rx, ry, rz = (angle * sign for angle in TILTS_DEG)
    if order == "xyz":
        return rotation_x(rx) @ rotation_y(ry) @ rotation_z(rz)
    if order == "zyx":
        return rotation_z(rz) @ rotation_y(ry) @ rotation_x(rx)
    raise ValueError(f"order must be 'xyz' or 'zyx', not {order!r}")


# Name: (order, sign, what it is)
CONVENTIONS = {
    "xyz": ("xyz", 1.0, "Rx.Ry.Rz, right-handed: Zemax's documented order 0"),
    "zyx": ("zyx", 1.0, "Rz.Ry.Rx, right-handed: Optiland 0.6.3's reader"),
    "xyz_left": ("xyz", -1.0, "Rx.Ry.Rz with every tilt negated (left-handed tilts)"),
    "zyx_left": ("zyx", -1.0, "Rz.Ry.Rx with every tilt negated (left-handed tilts)"),
}


def predictions(name: str) -> dict[str, Any]:
    """What a convention gives at the dummy surface and at the image, for a beam along global z.

    Returns
    -------
    dict
        ``matrix`` (3 x 3, local to global), ``vertex_mm`` (of the dummy surface, global, from
        the stop), ``direction`` (the chief ray's local direction cosines L, M, N),
        ``dummy_xy_mm`` and ``image_xy_mm`` (the chief ray's local x and y on those surfaces).
    """
    order, sign, _ = CONVENTIONS[name]
    matrix = orientation(order, sign)
    vertex = matrix @ np.array([0.0, 0.0, GAP_MM])
    direction = matrix.T @ np.array([0.0, 0.0, 1.0])  # the global z axis, in local axes
    # The ray starts at the stop's origin and meets the plane whose normal is the local z axis,
    # GAP_MM along it: the path length s has local z of s * direction[2] = GAP_MM.
    path_mm = GAP_MM / direction[2]
    dummy_xy = path_mm * direction[:2]
    image_xy = dummy_xy + GAP_MM * direction[:2] / direction[2]
    return {
        "matrix": matrix,
        "vertex_mm": vertex,
        "direction": direction,
        "dummy_xy_mm": dummy_xy,
        "image_xy_mm": image_xy,
    }


def measured(path: Path) -> dict[str, Any]:
    """What Zemax gives at the dummy surface: the same entries as :func:`predictions`.

    Raises
    ------
    ValueError
        If the file has no row for the dummy surface, or its numbers are missing.
    """
    with path.open(encoding="utf-8", newline="") as stream:
        rows = {int(float(row["surface"])): row for row in csv.DictReader(stream)}
    if DUMMY_SURFACE not in rows or IMAGE_SURFACE not in rows:
        raise ValueError(f"{path} has no row for surface {DUMMY_SURFACE} or {IMAGE_SURFACE}")
    dummy, image = rows[DUMMY_SURFACE], rows[IMAGE_SURFACE]
    try:
        matrix = np.array([[float(dummy[f"global_r{i}{j}"]) for j in (1, 2, 3)] for i in (1, 2, 3)])
        return {
            "matrix": matrix,
            "vertex_mm": np.array([float(dummy[f"global_{axis}_mm"]) for axis in "xyz"]),
            "direction": np.array([float(dummy[f"chief_{axis}"]) for axis in "LMN"]),
            "dummy_xy_mm": np.array([float(dummy[f"chief_{axis}"]) for axis in "XY"]),
            "image_xy_mm": np.array([float(image[f"chief_{axis}"]) for axis in "XY"]),
        }
    except ValueError as error:  # an empty cell: the step failed
        raise ValueError(f"{path}: a number is missing ({error})") from error


def decide(found: dict[str, Any]) -> dict[str, Any]:
    """Which convention a run shows: the one whose matrix is within ``MATCH_TOLERANCE`` of the
    measured one (largest element difference), provided the others are all further than
    ``MARGIN`` away.

    Returns
    -------
    dict
        ``verdict`` (a key of ``CONVENTIONS``, or ``"none"``), ``differences`` (largest element
        difference of the matrix from each convention) and ``agrees`` (the vertex, chief
        direction and positions also agree with that convention to 1e-4 of their size).
    """
    differences = {
        name: float(np.abs(found["matrix"] - predictions(name)["matrix"]).max())
        for name in CONVENTIONS
    }
    best = min(differences, key=differences.get)
    others = [value for name, value in differences.items() if name != best]
    decided = differences[best] <= MATCH_TOLERANCE and min(others) > MARGIN
    verdict = best if decided else "none"
    agrees = False
    if decided:
        expected = predictions(best)
        agrees = all(
            np.allclose(found[key], expected[key], rtol=1e-4, atol=1e-4)
            for key in ("vertex_mm", "direction", "dummy_xy_mm", "image_xy_mm")
        )
    return {"verdict": verdict, "differences": differences, "agrees": agrees}


def report(path: Path) -> str:
    """The decision for a Zemax output, as text."""
    found = measured(path)
    result = decide(found)
    lines = [f"Zemax's global orientation matrix of surface {DUMMY_SURFACE}:"]
    lines += ["  " + "  ".join(f"{value:+.6f}" for value in row) for row in found["matrix"]]
    lines.append("Largest element difference from each convention:")
    lines += [
        f"  {name:9s} {result['differences'][name]:.3e}  ({CONVENTIONS[name][2]})"
        for name in CONVENTIONS
    ]
    verdict = result["verdict"]
    if verdict == "none":
        lines.append("VERDICT: none of the four. Read the matrix above.")
    else:
        lines.append(f"VERDICT: {verdict}: {CONVENTIONS[verdict][2]}")
        lines.append(
            "  vertex, chief ray direction and positions also agree: "
            + ("yes" if result["agrees"] else "NO, read them")
        )
    return "\n".join(lines)


def mirrors_in_front_of_image(system_path: Path) -> int:
    """How many mirror surfaces (glass ``MIRROR``) a Zemax run's ``system.json`` holds in front
    of its image surface."""
    system = json.loads(system_path.read_text(encoding="utf-8"))
    return sum(surface["material"] == "MIRROR" for surface in system["surfaces"][:-1])


def exit_direction(path: Path) -> dict[str, Any]:
    """Where the collimated beam of ``oap_collimating_90deg`` leaves, from Zemax's output.

    The chief ray's local direction cosines at the image surface, turned by that surface's
    global orientation matrix. The image is the last surface of the file. The number of mirrors
    in front of it is read from ``system.json`` beside ``path``.

    After an odd number of mirrors the direction cosines that Zemax's batch ray trace gives are
    the negative of the light's direction in the surface's own axes (whose z then points against
    the light, as its negative thicknesses say), so they are negated here. Zemax's own positions
    show it: in this design's run the chief ray goes from P, the global origin, to (160, 0, 0) mm
    on the image, while its cosines turned by the image's matrix point along -x; the same holds
    on every surface after one mirror of the fold designs (fold_periscope, fold_one_away,
    fold_SMOD45, obstruction_decentred_after_fold), and not after two (newtonian_200mm_f5).

    Returns
    -------
    dict
        ``direction`` (global L, M, N), ``position_mm`` (the image surface's global vertex plus
        the chief ray's local x and y, turned the same way), ``mirrors`` (in front of the image)
        and ``off_axis_deg`` (the angle between ``direction`` and +x).
    """
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    image = max(rows, key=lambda row: int(float(row["surface"])))
    matrix = np.array([[float(image[f"global_r{i}{j}"]) for j in (1, 2, 3)] for i in (1, 2, 3)])
    local = np.array([float(image[f"chief_{axis}"]) for axis in "LMN"])
    vertex = np.array([float(image[f"global_{axis}_mm"]) for axis in "xyz"])
    on_surface = np.array([float(image["chief_X"]), float(image["chief_Y"]), 0.0])
    mirrors = mirrors_in_front_of_image(path.with_name("system.json"))
    direction = (-1.0 if mirrors % 2 else 1.0) * (matrix @ local)
    cosine = np.clip(direction @ np.array([1.0, 0.0, 0.0]) / np.linalg.norm(direction), -1, 1)
    return {
        "direction": direction,
        "position_mm": vertex + matrix @ on_surface,
        "mirrors": mirrors,
        "off_axis_deg": float(np.degrees(np.arccos(cosine))),
    }


def main() -> int:
    """Print the decision for the design's Zemax output (or a ``surfaces.csv`` given)."""
    arguments = sys.argv[1:]
    oap = "--oap" in arguments
    arguments = [argument for argument in arguments if argument != "--oap"]
    default = OAP_FOLDER / OAP_SURFACES_FILE if oap else DESIGN_FOLDER / SURFACES_FILE
    path = Path(arguments[0]) if arguments else default
    if not path.exists():
        print(f"{path} does not exist: Zemax has not been run on the design.")
        return 1
    if oap:
        found = exit_direction(path)
        print(f"Mirrors in front of the image: {found['mirrors']}")
        print("Chief ray leaves along (global L, M, N):", np.round(found["direction"], 9))
        print("and meets the image at (global mm):", np.round(found["position_mm"], 6))
        print(f"Angle from +x: {found['off_axis_deg']:.6f} deg (pass: under 0.001)")
    else:
        print(report(path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
