"""An exported ``.zmx`` traced in every configuration by plain vector refraction and reflection.

A check of RayCrafter's export of a scanning design that needs no Zemax, and does not replace it:
this reads the file as we believe Zemax does, so a wrong belief about Zemax passes it. It sees
what tracing the bench alone cannot: a wrong break, sign, gap, glass, opening or configuration in
the file. No code is shared with RayCrafter or Optiland: the file is followed surface by surface.

What it reads: flat and spherical ``STANDARD`` surfaces, ``EVENASPH`` (a conic with terms in even
powers of the distance from the axis), ``COORDBRK`` (order 0: decentre, then tilts about x, y and
z), ``MIRROR``, the openings ``CLAP`` (round), ``SQAP`` (rectangular) and ``ELAP`` (elliptical), the
rows ``PRAM`` of the configurations, and one collimated beam along the axis as wide as ``ENPD`` (or
rays that the caller starts). Any other surface stops it.

Run from the repository root, for a design whose glasses ``diesel2p_snell_check`` has::

    uv run python -m evaluation_tools.from_raycrafter.zmx_plain_trace diesel2p
"""

from __future__ import annotations

import argparse
import dataclasses
import math
import re
from collections.abc import Callable
from typing import Any, NamedTuple

import numpy as np

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.diesel2p_snell_check import refractive_index
from evaluation_tools.from_zemax.coordbrk_tilt_order import rotation_x, rotation_y, rotation_z
from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil
from evaluation_tools.from_zemax.zemax_text import split_surfaces

RINGS = 10  # as Zemax's own ray trace of the designs
AGREE_MM = 1e-7
ALLOWED_TYPES = ("STANDARD", "EVENASPH", "COORDBRK")
EVEN_ASPHERE_TERMS = 8  # Zemax's: parameter n is the factor of r^(2n)
MODEL_GLASS = "___BLANK"  # Zemax's name for one given by its index and Abbe number
NAMED_GLASS = ["RayCrafter", "material"]  # how a surface's comment begins that names it
NEWTON_STEPS = 20  # far more than an asphere needs; the last ones change nothing


@dataclasses.dataclass
class Surface:
    """A surface of the file: lengths in mm, angles in degrees."""

    kind: str
    curvature: float
    thickness: float
    glass: str  # "" for air
    comment: str
    parameters: list[float]  # a coordinate break's six, or an even asphere's eight
    round_opening: float = math.inf  # its radius
    rectangle: tuple[float, float] | None = None  # its half-widths in x and y
    ellipse: tuple[float, float] | None = None  # its semi-axes in x and y
    conic: float = 0.0  # of an even asphere


@dataclasses.dataclass
class ExportedFile:
    """What the trace needs of a file."""

    beam_mm: float
    surfaces: list[Surface]
    tilts: dict[int, list[tuple[int, int, float]]]  # by configuration: surface, parameter, value


def read_file(text: str) -> ExportedFile:
    """Read an exported file.

    Raises
    ------
    ValueError
        If it holds something this trace does not follow.
    """
    header, blocks, _tail = split_surfaces(text)
    width = re.search(r"(?m)^ENPD (\S+)", header)
    beam_mm = float(width[1]) if width else math.nan  # none: the light starts at a point
    surfaces = [_read_surface(block) for block in blocks]
    tilts: dict[int, list[tuple[int, int, float]]] = {}
    for match in re.finditer(r"(?m)^PRAM\s+(\d+)\s+(\d+)\s+(\S+)\s+\S+\s+(\d+)", text):
        surface, configuration, value, parameter = match.groups()
        tilts.setdefault(int(configuration), []).append(
            (int(surface), int(parameter), float(value))
        )
    return ExportedFile(beam_mm, surfaces, tilts or {1: []})


def _glass_name(rows: dict[str, list[str]]) -> str:
    """The surface's glass, "" for air. A glass that Zemax would refuse at the design's wavelength is
    written as a model glass, with its name in the comment: it goes by that name here too."""
    comment = rows.get("COMM", [])
    if (
        rows.get("GLAS", [""])[0] == MODEL_GLASS
        and comment[:2] == NAMED_GLASS
        and len(comment) == 3
    ):
        return comment[2]
    return rows["GLAS"][0] if "GLAS" in rows else ""


def _read_surface(block: str) -> Surface:
    words = [line.split() for line in block.splitlines()]
    rows = {row[0]: row[1:] for row in words if row and row[0] != "PARM"}
    kind = rows["TYPE"][0]
    conic = float(rows["CONI"][0]) if "CONI" in rows else 0.0
    is_asphere = kind == "EVENASPH"
    if kind not in ALLOWED_TYPES or conic != 0.0 and not is_asphere:
        raise ValueError(f"not followed here: {block}")
    parameters = [0.0] * (EVEN_ASPHERE_TERMS if is_asphere else 6)
    for row in words:
        if row[:1] == ["PARM"]:
            parameters[int(row[1]) - 1] = float(row[2])
    if kind == "COORDBRK" and parameters[5] != 0.0:
        raise ValueError("a coordinate break of order 1 is not followed here")
    surface = Surface(
        kind,
        float(rows["CURV"][0]),
        float(rows["DISZ"][0]) if rows["DISZ"][0] != "INFINITY" else math.inf,
        _glass_name(rows),
        " ".join(rows.get("COMM", [])),
        parameters,
        conic=conic,
    )
    if "CLAP" in rows:
        surface.round_opening = float(rows["CLAP"][1])
    if "SQAP" in rows:
        surface.rectangle = (float(rows["SQAP"][0]), float(rows["SQAP"][1]))
    if "ELAP" in rows:
        surface.ellipse = (float(rows["ELAP"][0]), float(rows["ELAP"][1]))
    return surface


class TracedRays(NamedTuple):
    """Rays at the image, in the image's axes (``trace``).

    Attributes
    ----------
    points : numpy.ndarray
        ``(n, 3)``: where each ray meets the image (mm).
    through : numpy.ndarray of bool
        Which rays reach the image through every opening (a stopped ray is traced on, as if it
        were not, until it misses a surface).
    stopped_at : dict
        By surface number, which rays its opening stops.
    directions : numpy.ndarray
        ``(n, 3)``: each ray's direction cosines.
    path_mm : numpy.ndarray
        Each ray's optical path (index times length) from where it was started.
    index : float
        The refractive index of what ``directions`` are in: behind the image, or in front of it
        without ``into_image`` (``trace``).
    """

    points: np.ndarray
    through: np.ndarray
    stopped_at: dict[int, np.ndarray]
    directions: np.ndarray
    path_mm: np.ndarray
    index: float


def in_configuration(file: ExportedFile, configuration: int) -> list[Surface]:
    """The surfaces with a configuration's tilts in them."""
    surfaces = [dataclasses.replace(s, parameters=list(s.parameters)) for s in file.surfaces]
    for number, parameter, value in file.tilts[configuration]:
        surfaces[number].parameters[parameter - 1] = value
    return surfaces


def trace(
    surfaces: list[Surface],
    x_mm: np.ndarray,
    y_mm: np.ndarray,
    directions: np.ndarray | None = None,
    index: float = 1.0,
    index_of: Callable[[str], float] | None = None,
    into_image: bool = True,
) -> TracedRays:
    """Rays from these points of the plane of surface 1, to the image.

    Parameters
    ----------
    surfaces : list of Surface
        The file's, in one configuration (``in_configuration``).
    x_mm, y_mm : numpy.ndarray
        Where each ray crosses the plane of surface 1's vertex.
    directions : numpy.ndarray, optional
        ``(n, 3)``: their direction cosines there; along the axis if not given.
    index : float
        The refractive index in front of surface 1.
    index_of : callable, optional
        The index of a glass by its name in the file; ``diesel2p_snell_check``'s, at 910 nm, if
        not given.
    into_image : bool
        Whether the rays are refracted at the image into its own medium (air in an exported file),
        as Zemax gives their directions. Without, they keep those in front of the image, along
        which the light goes if the image is moved.
    """
    points = np.column_stack([x_mm, y_mm, np.zeros_like(x_mm)])
    if directions is None:
        directions = np.tile([0.0, 0.0, 1.0], (len(x_mm), 1))
    stopped_at: dict[int, np.ndarray] = {}
    path_mm = np.zeros(len(x_mm))
    for number, surface in enumerate(surfaces[1:], start=1):
        if surface.kind == "COORDBRK":
            decentre_x, decentre_y, tilt_x, tilt_y, tilt_z, _order = surface.parameters
            axes = rotation_x(tilt_x) @ rotation_y(tilt_y) @ rotation_z(tilt_z)
            points = (points - [decentre_x, decentre_y, 0.0]) @ axes
            directions = directions @ axes
            points = points - [0.0, 0.0, surface.thickness]
            continue
        started = points
        points = _met(points, directions, surface.curvature)
        if surface.kind == "EVENASPH":
            points = _met_asphere(points, directions, surface)
        path_mm = path_mm + index * np.sum((points - started) * directions, axis=1)
        across = np.hypot(points[:, 0], points[:, 1])
        stops = across > surface.round_opening
        if surface.rectangle is not None:
            stops |= (np.abs(points[:, :2]) > surface.rectangle).any(axis=1)
        if surface.ellipse is not None:
            stops |= np.sum((points[:, :2] / surface.ellipse) ** 2, axis=1) > 1.0
        if stops.any():
            stopped_at[number] = stops
        if number == len(surfaces) - 1 and not into_image:
            break
        normals = np.column_stack(
            [-surface.curvature * points[:, :2], 1.0 - surface.curvature * points[:, 2]]
        )
        if surface.kind == "EVENASPH":
            normals = _asphere_normals(points, surface)
        cos_in = np.sum(normals * directions, axis=1)
        if surface.glass == "MIRROR":
            directions = directions - 2.0 * cos_in[:, None] * normals
        else:
            following = (index_of or _index)(surface.glass) if surface.glass else 1.0
            ratio = index / following
            with np.errstate(invalid="ignore"):  # totally reflected
                cos_out = np.sign(cos_in) * np.sqrt(1.0 - ratio**2 * (1.0 - cos_in**2))
            directions = ratio * directions + (cos_out - ratio * cos_in)[:, None] * normals
            index = following
        if number < len(surfaces) - 1:
            points = points - [0.0, 0.0, surface.thickness]
    through = np.isfinite(points).all(axis=1)  # a ray that misses a surface ends there
    for stops in stopped_at.values():
        through &= ~stops
    return TracedRays(points, through, stopped_at, directions, path_mm, index)


def _met(points: np.ndarray, directions: np.ndarray, curvature: float) -> np.ndarray:
    """Where rays meet a sphere through the origin, on the side of its vertex."""
    half_b = curvature * np.sum(points * directions, axis=1) - directions[:, 2]
    constant = curvature * np.sum(points**2, axis=1) - 2.0 * points[:, 2]
    with np.errstate(invalid="ignore"):  # a ray that misses: not a number from here on
        root = np.sqrt(half_b**2 - curvature * constant)
    distance = constant / (-half_b + np.sign(directions[:, 2]) * root)
    return points + distance[:, None] * directions


def _asphere(squared: np.ndarray, surface: Surface) -> tuple[np.ndarray, np.ndarray]:
    """An even asphere's height at a squared distance from the axis, and that height's derivative
    by the squared distance."""
    curvature = surface.curvature
    with np.errstate(invalid="ignore"):  # beyond the surface: not a number from here on
        root = np.sqrt(1.0 - (1.0 + surface.conic) * curvature**2 * squared)
    terms = np.polynomial.Polynomial([0.0, *surface.parameters])
    height = curvature * squared / (1.0 + root) + terms(squared)
    return height, curvature / (2.0 * root) + terms.deriv()(squared)


def _met_asphere(points: np.ndarray, directions: np.ndarray, surface: Surface) -> np.ndarray:
    """Where rays meet an even asphere, by Newton's method from the points on its sphere."""
    for _ in range(NEWTON_STEPS):
        height, slope = _asphere(np.sum(points[:, :2] ** 2, axis=1), surface)
        above = points[:, 2] - height
        rate = directions[:, 2] - 2.0 * slope * np.sum(points[:, :2] * directions[:, :2], axis=1)
        points = points - (above / rate)[:, None] * directions
    return points


def _asphere_normals(points: np.ndarray, surface: Surface) -> np.ndarray:
    """An even asphere's unit normals, on the side a sphere's are here."""
    _, slope = _asphere(np.sum(points[:, :2] ** 2, axis=1), surface)
    normals = np.column_stack([-2.0 * slope[:, None] * points[:, :2], np.ones(len(points))])
    return normals / np.linalg.norm(normals, axis=1)[:, None]


def _index(glass: str) -> float:
    return refractive_index("sea water" if glass == "SEAWATER" else glass)


def compare_with_raycrafter(name: str) -> list[dict[str, Any]]:
    """Each configuration of a design's file against RayCrafter's bench at the same scan angles.

    Parameters
    ----------
    name : str
        A design in ``designs/from_raycrafter/``.

    Returns
    -------
    list of dict
        By configuration: ``angles_deg``, ``chief_mm`` (x, y, from the file), ``through`` (the
        file's rays that get through), ``differ`` (rays that get through in one trace only),
        ``worst_mm`` (the largest distance between the two traces' rays on the image) and
        ``stopped_at`` (by surface number, how many rays its opening stops).
    """
    from raycrafter import Bench
    from raycrafter.core import scanners
    from raycrafter.core.analysis import transmitted
    from raycrafter.core.optic_builder import build_optic
    from raycrafter.core.ray_launch import launch_rays, trace_rays

    folder = REPO_ROOT / "designs" / "from_raycrafter" / name
    file = read_file((folder / f"{name}.zmx").read_text(encoding="utf-8"))
    bench = Bench(empty=True)
    bench.load_project(folder / f"{name}.raycrafter")
    state = bench.state()
    optic = build_optic(state)
    pupil_x, pupil_y = (np.array(each) for each in hexapolar_pupil(RINGS))
    radius_mm = file.beam_mm / 2
    entries = []
    for number, angles in enumerate(scanners.scan_points(state), start=1):
        points, through, stopped_at, *_ = trace(
            in_configuration(file, number), radius_mm * pupil_x, radius_mm * pupil_y
        )
        field = next(f for f in state.fields if np.allclose(f.scan_angles_deg, angles))
        rays = trace_rays(optic, launch_rays(state, field, optic, pupil_x, pupil_y))
        theirs = np.asarray(transmitted(rays), dtype=bool)
        apart = np.hypot(points[:, 0] - np.asarray(rays.x), points[:, 1] - np.asarray(rays.y))
        entries.append(
            {
                "angles_deg": tuple(angles),
                "chief_mm": (float(points[0, 0]), float(points[0, 1])),
                "through": int(through.sum()),
                "differ": int((through != theirs).sum()),
                "worst_mm": float(apart[through & theirs].max()),
                "stopped_at": {n: int(stops.sum()) for n, stops in stopped_at.items()},
            }
        )
    return entries


def main() -> int:
    """Trace a design's file and compare every configuration with RayCrafter's bench."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("design")
    entries = compare_with_raycrafter(parser.parse_args().design)
    print(f"{1 + 3 * RINGS * (RINGS + 1)} rays a configuration")
    print(
        "config  scan (deg)          chief x, y (mm)          through  differ  worst (mm)  cut at"
    )
    for number, entry in enumerate(entries, start=1):
        (first, second), (x_mm, y_mm) = entry["angles_deg"], entry["chief_mm"]
        cuts = ", ".join(f"{surface}: {count}" for surface, count in entry["stopped_at"].items())
        print(
            f"{number:4d}  ({first:+8.4f}, {second:+8.4f})  {x_mm:+10.6f} {y_mm:+10.6f}  "
            f"{entry['through']:6d} {entry['differ']:6d}  {entry['worst_mm']:10.2g}  {cuts}"
        )
    agree = all(entry["worst_mm"] < AGREE_MM and entry["differ"] == 0 for entry in entries)
    print("AGREE" if agree else "DIFFER")
    return 0 if agree else 1


if __name__ == "__main__":
    raise SystemExit(main())
