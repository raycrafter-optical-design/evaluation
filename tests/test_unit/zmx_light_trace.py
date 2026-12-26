"""A ``.zmx`` with mirrors inside glass read in plain numpy by Zemax's documented rules, in place of
a Zemax run (raycrafter #592): what Zemax's ``system.json`` would hold, and rays through the file,
stopped by its round and rectangular apertures. Neither RayCrafter nor Optiland traces here, and
only flat and spherical surfaces are read. Not a Zemax result: a rule of Zemax's read wrongly here
would be wrong in both.
"""

from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

from evaluation_tools.from_raycrafter.return_pass_check import frames_of_zmx


def blocks_of(text: str) -> list[dict[str, list[str]]]:
    """Each surface's lines by their first word (the first line of each), as lists of words."""
    blocks: list[dict[str, list[str]]] = []
    for line in text.splitlines():
        words = line.split()
        if line.startswith("SURF "):
            blocks.append({})
        elif blocks and words:
            blocks[-1].setdefault(words[0], words[1:])
    return blocks


def _aperture(block: dict[str, list[str]]) -> dict:
    """The surface's aperture as ``system.json`` and the saved file (``saved_shapes``) name it."""
    if "SQAP" in block:
        half = [float(each) for each in block["SQAP"][:2]]
        return {"aperture_type": "RectangularAperture", "rectangle_half_mm": half}
    if "CLAP" in block:
        radius = float(block["CLAP"][1])
        return {"aperture_type": "CircularAperture", "aperture_max_radius_mm": radius}
    return {"aperture_type": "None"}


def system_of(text: str, indices: dict[str, float]) -> dict:
    """``system.json``'s surfaces for a file, with the ``indices`` of its glasses by name."""
    surfaces = []
    for number, block in enumerate(blocks_of(text)):
        is_break = block["TYPE"][0] == "COORDBRK"
        curvature = float(block["CURV"][0])
        material = "-" if is_break else block.get("GLAS", [""])[0]
        thickness = float(block["DISZ"][0].replace("INFINITY", "inf"))
        surfaces.append(
            {
                "surface": number,
                "type": "Coordinate Break" if is_break else "Standard",
                "comment": " ".join(block.get("COMM", [])),
                "radius_mm": 1 / curvature if curvature else None,
                "thickness_mm": thickness if math.isfinite(thickness) else None,
                "conic": None if is_break else 0.0,
                "material": material,
                "material_catalogue": "",
                "material_solve": "Fixed",
                "semi_diameter_mm": float(block["DIAM"][0]) if "DIAM" in block else None,
                "is_stop": "STOP" in block,
                "index": indices.get(material, 1.0),
                **_aperture(block),
            }
        )
    return {"surfaces": surfaces}


def layouts_of(system: dict) -> dict:
    """``Zemax_layouts/layouts.json``'s mirrors: the aperture Zemax holds for each."""
    rows = []
    for surface in system["surfaces"]:
        if surface["material"] != "MIRROR":
            continue
        row = {"surface": surface["surface"], "aperture_type": surface["aperture_type"]}
        if "rectangle_half_mm" in surface:
            row["XHalfWidth"], row["YHalfWidth"] = surface["rectangle_half_mm"]
        else:
            row["MaximumRadius"] = surface["aperture_max_radius_mm"]
        rows.append(row)
    return {"mirrors": rows}


class Light(NamedTuple):
    """One beam at the image, in the image's own axes (mm)."""

    chief_mm: np.ndarray
    rms_spot_um: float
    share_through: float
    stopped_by: dict[int, int]  # how many rays each surface stops


def pupil(rings: int) -> tuple[np.ndarray, np.ndarray]:
    """Points of the unit disc, each of the same area: rings of 6, 12, 18 ... points, the
    centre first."""
    x, y = [0.0], [0.0]
    for ring in range(1, rings + 1):
        angle = 2 * np.pi * (np.arange(6 * ring) + 0.5) / (6 * ring)
        radius = math.sqrt((ring * (ring + 1) - ring + 0.5) / (rings * (rings + 1) + 0.5))
        x += list(radius * np.cos(angle))
        y += list(radius * np.sin(angle))
    return np.array(x), np.array(y)


def trace(
    text: str,
    indices: dict[str, float],
    field_y_deg: float,
    px: np.ndarray,
    py: np.ndarray,
    mirror_keeps_glass: bool = True,
) -> tuple[dict[int, np.ndarray], np.ndarray]:
    """A collimated beam at a y field angle through the file, from points of the pupil on surface 1.

    ``mirror_keeps_glass`` False is a program that takes what is behind a mirror for air, whatever
    is in front of it: the fault a cube's diagonal could show.

    Returns where each ray meets each surface (x, y in the surface's own axes, mm, stopped rays
    too), and the number of the surface that stops it (0: none), Zemax's ``vignetteCode``."""
    blocks, frames = blocks_of(text), frames_of_zmx(text)
    line = next(each for each in text.splitlines() if each.startswith("ENPD "))
    radius_mm = 0.5 * float(line.split()[1])
    point = np.column_stack([radius_mm * px, radius_mm * py, np.zeros_like(px)])
    slope = math.tan(math.radians(field_y_deg))
    direction = np.tile(np.array([0.0, slope, 1.0]) / math.hypot(1.0, slope), (px.size, 1))
    stopped_at, index, landed = np.zeros(px.size, dtype=int), 1.0, {}

    for number, frame in frames.items():
        block = blocks[number]
        if block["TYPE"][0] == "COORDBRK":
            continue
        local, along = (point - frame.vertex) @ frame.axes, direction @ frame.axes
        curvature = float(block["CURV"][0])
        # The crossing nearer to the vertex of c (x^2 + y^2 + z^2) - 2 z = 0
        half_b = curvature * np.sum(local * along, axis=1) - along[:, 2]
        c = curvature * np.sum(local**2, axis=1) - 2 * local[:, 2]
        root = np.sqrt(half_b**2 - curvature * c)
        local = local + (c / (-half_b + np.copysign(root, -half_b)))[:, None] * along
        aperture = _aperture(block)
        inside = np.ones(px.size, dtype=bool)
        if "rectangle_half_mm" in aperture:
            inside = np.all(np.abs(local[:, :2]) <= aperture["rectangle_half_mm"], axis=1)
        elif "aperture_max_radius_mm" in aperture:
            inside = np.hypot(local[:, 0], local[:, 1]) <= aperture["aperture_max_radius_mm"]
        stopped_at[(stopped_at == 0) & ~inside] = number
        landed[number] = local[:, :2]

        normal = np.column_stack(
            [-curvature * local[:, 0], -curvature * local[:, 1], 1 - curvature * local[:, 2]]
        )
        normal *= np.sign(np.sum(normal * along, axis=1))[:, None]
        cosine = np.sum(normal * along, axis=1)[:, None]
        glass = block.get("GLAS", [""])[0]
        if glass == "MIRROR":  # the light stays in the medium in front
            along = along - 2 * cosine * normal
            index = index if mirror_keeps_glass else 1.0
        else:
            behind = indices.get(glass, 1.0)
            ratio = index / behind
            along = (
                ratio * along + (np.sqrt(1 - ratio**2 * (1 - cosine**2)) - ratio * cosine) * normal
            )
            index = behind
        point, direction = local @ frame.axes.T + frame.vertex, along @ frame.axes.T

    return landed, stopped_at


def light_at_image(
    text: str,
    indices: dict[str, float],
    field_y_deg: float,
    rings: int = 60,
    mirror_keeps_glass: bool = True,
) -> Light:
    """The beam of ``trace`` at the image, from a pupil filled evenly."""
    landed, stopped_at = trace(
        text, indices, field_y_deg, *pupil(rings), mirror_keeps_glass=mirror_keeps_glass
    )
    alive, at_image = stopped_at == 0, landed[max(landed)]
    stopped_by = {int(each): int(np.sum(stopped_at == each)) for each in set(stopped_at) - {0}}
    kept = at_image[alive]
    spread = float(np.sqrt(np.mean(np.sum((kept - kept.mean(axis=0)) ** 2, axis=1))))
    return Light(at_image[0], 1000 * spread, float(alive.mean()), stopped_by)
