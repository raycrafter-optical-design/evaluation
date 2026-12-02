"""What fold mirrors change in the comparison with Zemax.

RayCrafter keeps a folded design straight: z is the distance along the light, and a mirror
changes nothing but where that path goes in space. Zemax's file holds coordinate breaks and
mirror surfaces, and after an odd number of mirrors its z points against the light, so that
thicknesses, radii, focus shifts and ray slopes there have the other sign. This module takes
Zemax's surfaces back to a straight path, and compares the mirrors themselves.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
from raycrafter import Bench
from raycrafter.core import scene

from evaluation_tools.designs import load_json
from evaluation_tools.differences import largest

MIRROR_TYPE = "fold_mirror"  # of an element in a project file
LAYOUTS_FOLDER = "Zemax_layouts"


def project_mirrors(project: dict) -> list[dict]:
    """The fold mirrors of a project file, in the order of the light."""
    return [element for element in project["elements"] if element["type"] == MIRROR_TYPE]


def without_mirrors(project: dict) -> dict:
    """The project with its mirrors taken out: the straight system."""
    elements = [element for element in project["elements"] if element["type"] != MIRROR_TYPE]
    return {**project, "elements": elements}


def parity(system: dict) -> int:
    """+1 if Zemax's z at the image points along the light, -1 after an odd number of mirrors."""
    mirrors = sum(surface["material"] == "MIRROR" for surface in system["surfaces"])
    return -1 if mirrors % 2 else 1


def is_source_stop(surface: dict, project: dict) -> bool:
    """Whether Zemax's first surface only marks where the beam starts: a flat stop in air as far
    in front of the first element as the project's source is."""
    if "source_z_mm" not in project:
        return False
    first = next(e for e in project["elements"] if e["type"] != MIRROR_TYPE)
    gap_mm = first["front_z_mm"] - project["source_z_mm"]
    return (
        surface["is_stop"]
        and surface["radius_mm"] is None
        and not surface["material"]
        and first["type"] in ("lens", "paraxial")
        and abs(surface["thickness_mm"] - gap_mm) < 1e-6
    )


def straight_path(system: dict, project: dict) -> tuple[list[dict], list[dict], float | None]:
    """Zemax's surfaces along a straight path.

    Parameters
    ----------
    system : dict
        A ``system.json``.
    project : dict
        The ``.raycrafter`` project. If its first element is a mirror, the file has a flat dummy
        surface in front of it; a stop at the source is a surface of its own too. Neither is
        an element of the design.

    Returns
    -------
    surfaces : list of dict
        Neither object, image, coordinate breaks, mirrors nor dummy; radii and thicknesses with
        the sign they have along the light, and ``z_mm``, the distance along the path.
    mirrors : list of dict
        Each mirror's ``surface`` number and ``z_mm``.
    image_radius_mm : float or None
        The image surface's radius along the light; None if flat.
    """
    surfaces: list[dict] = []
    mirrors: list[dict] = []
    sign, z = 1, 0.0
    dummy = project["elements"][0]["type"] == MIRROR_TYPE
    between = system["surfaces"][1:-1]
    if is_source_stop(between[0], project):
        z, between = between[0]["thickness_mm"], between[1:]
    for surface in between:
        thickness = abs(surface["thickness_mm"])
        if surface["material"] == "MIRROR":
            mirrors.append({"surface": surface["surface"], "z_mm": z})
            sign, dummy = -sign, False
        elif surface["type"] != "Coordinate Break" and not dummy:
            radius = surface["radius_mm"]
            surfaces.append(
                {
                    **surface,
                    "radius_mm": None if radius is None else sign * radius,
                    "thickness_mm": thickness,
                    "z_mm": z,
                }
            )
        elif surfaces:  # a break: its distance belongs to the surface in front
            surfaces[-1]["thickness_mm"] += thickness
        z += thickness
    image = system["surfaces"][-1]["radius_mm"]
    return surfaces, mirrors, None if image is None else sign * image


def half_sizes_mm(mirror: dict) -> tuple[float, float]:
    """The half widths (x, y) a project's mirror should have in Zemax: across its tilt and
    along it, swapped where the light turns sideways (a tilt about y)."""
    if mirror["shape"] == "rectangle":
        across, along = mirror["width_mm"] / 2, mirror["length_mm"] / 2
    elif mirror["shape"] == "round":
        across = along = mirror["diameter_mm"] / 2
    else:  # RayCrafter's ellipse is sqrt(2) times longer along the tilt, at any incidence
        across = mirror["diameter_mm"] / 2
        along = across * math.sqrt(2)
    sideways = round(mirror["turn_deg"]) % 180 == 0
    return (along, across) if sideways else (across, along)


def compare_mirrors(project: dict, system: dict, layouts: dict | None) -> dict[str, Any]:
    """Where the mirrors are along the path, and the outline Zemax holds for each.

    Distances are from the first lens surface. ``layouts`` is ``Zemax_layouts/layouts.json``,
    which holds the half widths of each aperture; without it the outlines are not compared.
    """
    ours = project_mirrors(project)
    surfaces, theirs, _ = straight_path(system, project)
    if len(ours) != len(theirs):
        raise ValueError(f"{len(ours)} mirrors in the project and {len(theirs)} in Zemax")
    first_lens = next(e for e in project["elements"] if e["type"] != MIRROR_TYPE)
    positions = [
        abs((mine["front_z_mm"] - first_lens["front_z_mm"]) - (their["z_mm"] - surfaces[0]["z_mm"]))
        for mine, their in zip(ours, theirs)
    ]
    result: dict[str, Any] = {"count": len(ours), "position_worst_difference_mm": max(positions)}
    if layouts is None:
        return result
    held = {mirror["surface"]: mirror for mirror in layouts["mirrors"]}
    differences = []
    for mine, their in zip(ours, theirs):
        aperture = held[their["surface"]]
        expected = half_sizes_mm(mine)
        if "XHalfWidth" in aperture:
            found = (aperture["XHalfWidth"], aperture["YHalfWidth"])
        else:
            found = (aperture["MaximumRadius"],) * 2
        differences += [abs(a - b) for a, b in zip(expected, found)]
    result["outline_worst_difference_mm"] = largest(differences)
    return result


def zemax_layouts(design_dir: Path) -> dict | None:
    """``Zemax_layouts/layouts.json`` of a design, if its pictures have been saved."""
    path = design_dir / LAYOUTS_FOLDER / "layouts.json"
    return load_json(path) if path.exists() else None


def layout_views(bench: Bench) -> Any:
    """The design in space, from RayCrafter's own 3D scene, seen from the three directions of
    Zemax's pictures."""
    built = scene.build_scene(bench.state())
    figure, axes = plt.subplots(1, 3, figsize=(12, 4))
    views = (
        ("side (z right, y up)", 2, 1, False),
        ("end (x left, y up)", 0, 1, True),
        ("top (y right, z down)", 1, 2, False),
    )
    for axis, (title, across, up, mirrored) in zip(axes, views):
        for item in built.objects:
            if item.kind == "plane":
                continue
            for line in item.lines:
                axis.plot(line[:, across], line[:, up], color=item.colour, linewidth=0.8)
        axis.set_title(title, fontsize=10)
        axis.set_aspect("equal", adjustable="datalim")
        if mirrored:
            axis.invert_xaxis()
        if up == 2:
            axis.invert_yaxis()
    figure.tight_layout()
    return figure
