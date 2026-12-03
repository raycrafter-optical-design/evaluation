"""Rays and numbers from Zemax, for ``make_zemax_reference.py``: the pupil grid traced to a
surface, the extent of what was traced, one field's first-order, chief-ray and whole-beam
numbers, and a check that the operands and the trace follow the same chief ray.

Run, like the script, on the Windows PC that has OpticStudio; ``zospy`` is imported only where
a trace needs it, so the rest can be tested anywhere.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil
from evaluation_tools.from_zemax.zemax_windows import plain

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

RAY_COLUMNS = ["X", "Y", "Z", "L", "M", "N", "opd", "ErrorCode", "vignetteCode"]

# Numbers for one configuration or field, from Zemax's own operands: (column, operand).
FIRST_ORDER_OPERANDS = [
    ("effective_focal_length_mm", "EFFL"),
    ("image_space_f_number", "ISFN"),
    ("working_f_number", "WFNO"),
    ("entrance_pupil_diameter_mm", "EPDI"),
    ("entrance_pupil_position_mm", "ENPP"),
    ("exit_pupil_diameter_mm", "EXPD"),
    ("exit_pupil_position_mm", "EXPP"),
]
# Of the chief ray at the image surface, in its own axes and in global ones.
CHIEF_RAY_OPERANDS = [
    ("chief_x_mm", "REAX"),
    ("chief_y_mm", "REAY"),
    ("chief_z_mm", "REAZ"),
    ("chief_l", "REAA"),
    ("chief_m", "REAB"),
    ("chief_n", "REAC"),
    ("chief_global_x_mm", "RAGX"),
    ("chief_global_y_mm", "RAGY"),
    ("chief_global_z_mm", "RAGZ"),
    ("chief_optical_path_mm", "OPTH"),
]
# Whole-beam merit numbers by Gaussian quadrature (rings, wave, Hx, Hy).
BEAM_OPERANDS = [
    ("rms_spot_centroid_mm", "RSCE"),
    ("rms_spot_chief_mm", "RSCH"),
    ("rms_wavefront_centroid_waves", "RWCE"),
    ("rms_wavefront_chief_waves", "RWCH"),
]
QUADRATURE_RINGS = 6


def sagittal_fan(points: int) -> tuple[list[float], list[float]]:
    """Pupil points of a sagittal-only fan: ``px`` from -1 to 1 in ``points`` steps, ``py`` = 0.

    The first ray is the chief ray (the centre), as in ``hexapolar_pupil``; the rest follow from
    -1 upwards. ``points`` is odd, so that the centre is one of the fan's own points.
    """
    if points < 3 or points % 2 == 0:
        raise ValueError(f"a sagittal fan needs an odd number of points of 3 or more, not {points}")
    xs = [-1.0 + 2.0 * step / (points - 1) for step in range(points)]
    xs[points // 2] = 0.0  # exactly, not by rounding
    return [0.0, *xs], [0.0] * (points + 1)


def trace_pupil(
    run: Run,
    hx: float,
    hy: float,
    surface: int | str,
    wavelength: int | None = None,
    pupil: tuple[list[float], list[float]] | None = None,
) -> list[dict[str, Any]]:
    """Trace a pupil grid of one field to a surface (its own axes), at the wavelength analysed
    unless another is given. The grid is the standard hexapolar one unless ``pupil`` (``px``,
    ``py``) is given."""
    from zospy.tools.batch_raytrace import BatchRayTraceNormUnpol

    px, py = pupil or hexapolar_pupil(run.settings["sampling"]["ray_rings"])
    result = BatchRayTraceNormUnpol(
        hx=[hx] * len(px),
        hy=[hy] * len(px),
        px=px,
        py=py,
        wavelength=run.wavelength if wavelength is None else wavelength,
        surface=surface,
        opd_mode="CurrentAndChief" if surface == "Image" else "None",
    ).run(run.oss)
    table = result.data
    rows = []
    for i in range(len(px)):
        row = {"px": px[i], "py": py[i]}
        for column in RAY_COLUMNS:
            value = table[column].iloc[i]
            row[column] = plain(value.item() if hasattr(value, "item") else value)
        rows.append(row)
    return rows


def extent(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """The largest radius and the x and y limits of the rays that were traced."""
    good = [row for row in rows if row["ErrorCode"] == 0]
    if not good:
        return {"rays": 0}
    x, y = [row["X"] for row in good], [row["Y"] for row in good]
    return {
        "rays": len(good),
        "vignetted": sum(1 for row in good if row["vignetteCode"] != 0),
        "max_radius_mm": max(math.hypot(a, b) for a, b in zip(x, y)),
        "x_min_mm": min(x),
        "x_max_mm": max(x),
        "y_min_mm": min(y),
        "y_max_mm": max(y),
    }


def beam_numbers(run: Run, hx: float, hy: float, wavelength: int | None = None) -> dict[str, Any]:
    """First-order, chief-ray and whole-beam numbers of one field, as the system is now, at
    the wavelength analysed unless another is given.

    Zemax gives the spots of a system with afocal image space as angles, in the unit its
    ``spot.txt`` names, so those columns are not called ``_mm``.
    """
    afocal = bool(run.oss.SystemData.Aperture.AFocalImageSpace)
    image = run.oss.LDE.NumberOfSurfaces - 1
    wave = run.wavelength if wavelength is None else wavelength
    row: dict[str, Any] = {}
    for key, name in FIRST_ORDER_OPERANDS:
        row[key] = run.attempt(f"operand {name}", lambda name=name: run.operand(name, 0, wave))
    for key, name in CHIEF_RAY_OPERANDS:
        row[key] = run.attempt(
            f"operand {name}",
            lambda name=name: run.operand(name, image, wave, hx, hy, 0.0, 0.0),
        )
    for key, name in BEAM_OPERANDS:
        if afocal and key.startswith("rms_spot"):
            key = key.replace("_mm", "_afocal_units")
        row[key] = run.attempt(
            f"operand {name}",
            lambda name=name: run.operand(name, QUADRATURE_RINGS, wave, hx, hy),
        )
    return row


def check_same_ray(
    run: Run, label: str, numbers: dict[str, Any], rays: list[dict], afocal: bool = False
) -> None:
    """Warn if the chief ray of the operands is not the centre ray of the pupil grid.

    With Afocal Image Space ticked, Zemax's ray trace ends on the exit pupil (``Z`` is its
    distance from the image surface), where the chief ray crosses the axis, while the operands
    give the image surface. The traced ray is then carried on to the image surface before the two
    are compared (raycrafter #203). Otherwise ``Z`` is the sag of the image and is left alone.
    """
    x_mm, y_mm = rays[0]["X"], rays[0]["Y"]
    if afocal and None not in (x_mm, y_mm) and rays[0].get("N"):
        to_image_mm = -rays[0]["Z"] / rays[0]["N"]
        x_mm, y_mm = x_mm + to_image_mm * rays[0]["L"], y_mm + to_image_mm * rays[0]["M"]
    pairs = [(numbers["chief_x_mm"], x_mm), (numbers["chief_y_mm"], y_mm)]
    if any(a is None or b is None or abs(a - b) > 1e-7 for a, b in pairs):
        run.warn(f"{label}: operands and ray trace disagree on the chief ray: {pairs}")
