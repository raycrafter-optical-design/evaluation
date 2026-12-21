"""Where RayCrafter's evaluation plane is in the exported Zemax file (raycrafter #245).

RayCrafter gives the plane as a z along the unfolded axis. The Zemax step
(``from_zemax/zemax_evaluation_plane.py``) puts a dummy surface into a gap of the exported file,
so it needs the surface that gap is behind and how far into it the plane is. Both follow from the
project alone (``project_surfaces``), and ``plane_problems`` checks that a design's settings say
so, so that the two cannot drift apart.

Usage (from the repository root, to write the numbers of a plane into ``zemax_analyses.json``)::

    uv run python -m evaluation_tools.from_raycrafter.evaluation_plane_placement <design> <z_mm>
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter import folds
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE
from evaluation_tools.from_zemax.zemax_settings import DESIGNS, SETTINGS_FILE, find_design

TOLERANCE_MM = 1e-6


def zmx_surfaces(zmx_text: str) -> list[dict[str, Any]]:
    """Each surface of a ``.zmx`` (from surface 0): ``type``, ``thickness_mm``, ``in_glass`` (the
    medium behind it is not air) and ``is_stop``. Enough for a design along a straight path."""
    surfaces: list[dict[str, Any]] = []
    for line in zmx_text.splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == "SURF":
            surfaces.append(
                {"type": "STANDARD", "thickness_mm": 0.0, "in_glass": False, "is_stop": False}
            )
        elif surfaces and words[0] == "TYPE":
            surfaces[-1]["type"] = words[1]
        elif surfaces and words[0] == "DISZ":
            surfaces[-1]["thickness_mm"] = math.inf if words[1] == "INFINITY" else float(words[1])
        elif surfaces and words[0] == "GLAS":
            surfaces[-1]["in_glass"] = True
            surfaces[-1]["is_mirror"] = words[1:2] == ["MIRROR"]
        elif surfaces and words[0] == "STOP":
            surfaces[-1]["is_stop"] = True
    return surfaces


def surface_z_mm(project: dict, zmx_text: str) -> list[float]:
    """RayCrafter's z (mm) of each Zemax surface from 1 (index 0), in the order of the light.

    The thicknesses are the file's own. Surface 1 is the project's first element, unless the
    design has no stop and the export starts with one at the source plane (``folds.
    is_source_stop``): that sits at ``source_z_mm``. A virtual stop (``folds.
    virtual_stop_pivot_z``) sits where the beams pivot, and its thickness leads back to the
    source plane.

    Raises
    ------
    ValueError
        If the file is not along a straight path (a fold or curved mirror, or any coordinate
        break).
    """
    surfaces = zmx_surfaces(zmx_text)
    # A curved mirror is a STANDARD surface with no coordinate break, but the thicknesses after
    # it run backwards, so it is refused as a folded design is (raycrafter #373).
    if any(each["type"] != "STANDARD" or each.get("is_mirror") for each in surfaces):
        raise ValueError("a folded design: z along the unfolded axis is not the sum of the gaps")
    first = folds.first_element(project)
    start = float(first["front_z_mm"])
    one = surfaces[1]
    pivot_z = folds.virtual_stop_pivot_z(
        {
            "is_stop": one["is_stop"],
            "radius_mm": None,
            "material": "glass" if one["in_glass"] else "",
            "thickness_mm": one["thickness_mm"],
        },
        project,
    )
    if pivot_z is not None:
        start = float(pivot_z)
    elif (
        "source_z_mm" in project
        and one["is_stop"]
        and folds.in_source_medium(one["in_glass"], project)
    ):
        gap_mm = first["front_z_mm"] - project["source_z_mm"]
        if first["type"] in ("lens", "paraxial") and abs(one["thickness_mm"] - gap_mm) < 1e-6:
            start = float(project["source_z_mm"])
    positions = [start]
    for each in surfaces[1:-2]:  # the surface before the image's own thickness is not needed
        positions.append(positions[-1] + each["thickness_mm"])
    return positions


def placement(project: dict, zmx_text: str, z_mm: float) -> dict[str, Any]:
    """The surface a plane at ``z_mm`` is behind, and how far behind it, in the gap of the export.

    Returns
    -------
    dict
        ``z_mm``, ``after_surface`` and ``distance_mm``.

    Raises
    ------
    ValueError
        If ``z_mm`` is not inside a gap in air (in glass, or in front of the first surface or
        behind the last).
    """
    surfaces = zmx_surfaces(zmx_text)
    positions = surface_z_mm(project, zmx_text)
    for number, position in enumerate(positions, start=1):
        gap = surfaces[number]
        if position < z_mm < position + gap["thickness_mm"]:
            if gap["in_glass"]:
                raise ValueError(f"z = {z_mm} mm is in glass, not in air")
            return {"z_mm": z_mm, "after_surface": number, "distance_mm": z_mm - position}
    raise ValueError(f"z = {z_mm} mm is not inside a gap of the design")


def plane_problems(design_dir: Path) -> list[str]:
    """What is wrong with a design's ``evaluation_plane`` settings: empty if it has none, or if
    they put the plane where its ``z_mm`` is in the project."""
    plane = load_json(design_dir / SETTINGS_FILE).get("evaluation_plane")
    if not plane:
        return []
    record = load_json(design_dir / RECORD_FILE)
    zmx_text = (design_dir / record["zmx"]).read_text(encoding="utf-8")
    try:
        wanted = placement(load_json(design_dir / record["raycrafter"]), zmx_text, plane["z_mm"])
    except ValueError as error:
        return [f"evaluation_plane: {error}"]
    problems = []
    if plane["after_surface"] != wanted["after_surface"]:
        problems.append(
            f"evaluation_plane: after_surface is {plane['after_surface']}, the project says "
            f"{wanted['after_surface']}"
        )
    if not math.isclose(plane["distance_mm"], wanted["distance_mm"], abs_tol=TOLERANCE_MM):
        problems.append(
            f"evaluation_plane: distance_mm is {plane['distance_mm']}, the project says "
            f"{wanted['distance_mm']}"
        )
    return problems


def designs_with_a_plane() -> list[Path]:
    """The designs whose settings have an ``evaluation_plane``."""
    return sorted(
        path.parent
        for parent in DESIGNS
        for path in parent.glob(f"*/{SETTINGS_FILE}")
        if "evaluation_plane" in load_json(path)
    )


def main() -> None:
    """Print the settings entry of a plane at ``z_mm`` in a design."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("design")
    parser.add_argument("z_mm", type=float)
    options = parser.parse_args()
    design_dir = find_design(options.design)
    record = load_json(design_dir / RECORD_FILE)
    zmx_text = (design_dir / record["zmx"]).read_text(encoding="utf-8")
    found = placement(load_json(design_dir / record["raycrafter"]), zmx_text, options.z_mm)
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main()
