"""A lens file whose black boxes are one lens, sampled as one (the Avocado objective).

The Avocado's maker gives the objective as two black boxes, the lenses in front of its stop and
those behind it, with nothing but the stop between them. Nothing there is moved by a user of this
file, so one surrogate stands for the whole objective: from the flat surface in front of the first
box to the one behind the last. (A beam expander's two boxes, whose gap changes, have one each:
``box_groups.py``.) The design's ``zemax_analyses.json`` asks for it::

    "boxes_as_one": {"boxes": [2, 4], "stop_surface": 3, "stop_semi_diameter_mm": 17.062}

which is what the maker's file must have; anything else stops the run.

The probe and the sampler launch rays from a flat stop on surface 1, at angles and pupil points
that say exactly where each ray starts. In the maker's file the stop is inside and the rays are
aimed at it, so ``make_one`` moves the stop to surface 1, in memory, and switches ray aiming off.
The lens is untouched, and it is checked that the same rays still leave it in the same places.

The stop inside then limits nothing, as it has no aperture of its own in the file: it only said
how wide the beam is. Where each sampled ray crosses it is recorded (``stop_xy`` in the samples),
so that the opening's edge can be applied exactly, and is not blurred into the fitted rims.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

# The probe is a script beside this one, and is run as one on the Zemax PC
sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluation_tools.blackbox.box_groups import (  # noqa: E402
    CHECK_RAYS,
    SAME_RAY,
    at_stop,
    black_box_surfaces,
    drop_configurations,
)
from evaluation_tools.blackbox.pupil import ENTRANCE_PUPIL_DIAMETER, STOP_SURFACE  # noqa: E402

KEYS = {"boxes", "stop_surface", "stop_semi_diameter_mm"}
SAME_SIZE_MM = 1e-9
NO_APERTURE = "None"  # Zemax's name for the aperture of a surface that stops no ray
MARGINAL_RAY = (0.0, 0.0, 0.0, 1.0)
# Rays at the largest field's angle, besides ``CHECK_RAYS`` along the axis
ANGLED_RAYS = [(0.0, 1.0, 0.0, 0.5), (0.0, 1.0, 0.5, -0.7)]


def check_file(plan: dict[str, Any], surfaces: list[dict[str, Any]]) -> None:
    """Check that the loaded file is the one ``plan`` describes.

    Parameters
    ----------
    plan : dict
        The design's ``boxes_as_one``.
    surfaces : list of dict
        ``probe_blackbox.read_surfaces``.

    Raises
    ------
    RuntimeError
        If a key is missing or unknown, or the boxes, the stop or its size are not as said.
    """
    if set(plan) != KEYS:
        raise RuntimeError(f"boxes_as_one needs {sorted(KEYS)}, not {sorted(plan)}")
    boxes = black_box_surfaces(surfaces)
    stops = [row["surface"] for row in surfaces if row["is_stop"]]
    stop = plan["stop_surface"]
    if boxes != plan["boxes"] or stops != [stop] or boxes[0] != STOP_SURFACE + 1:
        raise RuntimeError(f"expected {plan}; the file has boxes on {boxes}, the stop on {stops}")
    between = [row for row in surfaces[boxes[0] : boxes[-1]] if row["surface"] not in boxes]
    if not boxes[0] < stop < boxes[-1] or any(row["material"] for row in between):
        raise RuntimeError(f"expected the stop, in air, between the boxes: {between}")
    radius_mm = float(surfaces[stop]["semi_diameter"])
    if abs(radius_mm - plan["stop_semi_diameter_mm"]) > SAME_SIZE_MM:
        raise RuntimeError(f"the stop is {radius_mm} mm in semi-diameter, not as in {plan}")


def make_one(probe: Any, plan: dict[str, Any]) -> dict[str, Any]:
    """Put the stop of the loaded system in front of its boxes (module docstring).

    The beam becomes as wide as the one that fills the stop inside, measured on surface 1 by
    Zemax's own marginal ray. ``probe.boxes_as_one`` is set, so that ``probe_blackbox.box_span``
    takes the boxes as one.

    Parameters
    ----------
    probe : probe_blackbox.Probe
        The connection, with the maker's file loaded.
    plan : dict
        The design's ``boxes_as_one``.

    Returns
    -------
    dict
        What was done: the plan, the beam's diameter and the largest difference of the check rays.

    Raises
    ------
    RuntimeError
        If the file is not the one described, a setting is not taken, or the lens does not send
        the check rays where it did.
    """
    from probe_blackbox import read_settings, read_surfaces

    drop_configurations(probe)
    check_file(plan, read_surfaces(probe))
    lens_data, data = probe.oss.LDE, probe.oss.SystemData
    stop = lens_data.GetSurfaceAt(plan["stop_surface"])
    if str(stop.ApertureData.CurrentType) != NO_APERTURE:
        raise RuntimeError(f"the stop has an aperture: {stop.ApertureData.CurrentType}")
    wave = read_settings(probe)["primary_wavelength"]
    behind = plan["boxes"][-1] + 1

    rays = [MARGINAL_RAY, *CHECK_RAYS, *ANGLED_RAYS]
    entering = probe.trace(rays, STOP_SURFACE, wave)
    leaving = probe.trace(rays, behind, wave)
    if any(ray["error"] or not ray["n"] for ray in [*entering, *leaving]):
        raise RuntimeError(f"a check ray was not traced: {entering}, {leaving}")
    diameter_mm = 2.0 * abs(float(entering[0]["y"]))

    lens_data.GetSurfaceAt(STOP_SURFACE).IsStop = True
    kinds = probe.zos.ZOSAPI.SystemData
    data.RayAiming.RayAiming = kinds.RayAimingMethod.Off
    data.Aperture.ApertureType = kinds.ZemaxApertureType.EntrancePupilDiameter
    data.Aperture.ApertureValue = diameter_mm
    status = str(probe.oss.update_status() or "Okay")
    if status.strip().lower() != "okay":
        raise RuntimeError(f"with the stop in front of the boxes, Zemax says: {status}")
    check_taken(read_surfaces(probe), read_settings(probe), diameter_mm)

    launched = [at_stop(ray, 0.0) for ray in entering]
    now = probe.trace(launched, behind, wave, from_surface=STOP_SURFACE)
    difference = max(
        abs(a[key] - b[key])
        for a, b in zip(leaving, now, strict=True)
        for key in ("x", "y", "l", "m")
    )
    if any(ray["error"] for ray in now) or not difference < SAME_RAY:
        raise RuntimeError(
            f"with its stop moved, the lens sends rays elsewhere, by up to {difference}: "
            f"{leaving}, {now}"
        )
    probe.boxes_as_one = True
    return {"plan": plan, "beam_diameter_mm": diameter_mm, "largest_difference": difference}


def check_taken(
    surfaces: list[dict[str, Any]], settings: dict[str, Any], diameter_mm: float
) -> None:
    """Raise a RuntimeError unless Zemax holds the stop on surface 1, no ray aiming, and an
    entrance pupil of ``diameter_mm``."""
    stops = [row["surface"] for row in surfaces if row["is_stop"]]
    if (
        stops != [STOP_SURFACE]
        or str(settings["ray_aiming"]) != "Off"
        or str(settings["aperture_type"]) != ENTRANCE_PUPIL_DIAMETER
        or not math.isclose(settings["aperture_value"], diameter_mm, abs_tol=SAME_SIZE_MM)
    ):
        raise RuntimeError(f"Zemax did not take the stop in front: stop on {stops}, {settings}")
