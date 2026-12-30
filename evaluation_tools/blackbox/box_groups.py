"""A lens file that holds several black boxes, taken one box at a time (raycrafter #628).

A beam expander is two groups of lenses with a gap that its focus ring changes, and its maker's
file has a black box for each. Each group is probed, sampled and fitted as a lens of its own. The
design's ``zemax_analyses.json`` lists them under ``box_groups``::

    "box_groups": [
      {"name": "input", "entrance_pupil_mm": 8.5, "fields_deg": [0, 1, 3], "air_behind_mm": 27.8},
      {"name": "output", ...}
    ]

in the order the light meets them. The lens is then called ``<design>_<name>``, in the names of
folders and in the tables of ``sampling_domain.py``.

``isolate_group`` takes everything but one box, and the flat surface behind it, out of the system
in memory. What is left has the shape the probe and the sampler expect: a flat stop on surface 1,
air, the box, air and an image. The box is still Zemax's to trace, and it is checked that it
sends the same rays to the same places. Nothing is saved.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

# The probe is a script beside this one, and is run as one on the Zemax PC
sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluation_tools.blackbox.pupil import STOP_SURFACE  # noqa: E402
from evaluation_tools.from_zemax.zemax_settings import BOX_GROUPS  # noqa: E402

STOP_TO_BOX_MM = 2.0  # air between the stop (the input plane) and the box
SAME_RAY = 1e-8  # mm, and direction cosine: rays through the box before and after
# Rays through the whole file, as (hx, hy, px, py), to compare before and after
CHECK_RAYS = [
    (0.0, 0.0, 0.0, 0.0),
    (0.0, 0.0, 0.0, 0.9),
    (0.0, 0.0, -0.6, 0.0),
    (0.0, 0.0, 0.5, 0.5),
]


def lens_names(design_name: str, settings: dict[str, Any]) -> list[str]:
    """The names a design's boxes are sampled under: ``<design>_<group>`` for each of its
    ``box_groups``, or the design's own name if it has none."""
    groups = settings.get(BOX_GROUPS)
    return [f"{design_name}_{group['name']}" for group in groups] if groups else [design_name]


def group_of(design_name: str, settings: dict[str, Any], lens_name: str) -> int | None:
    """Which of the ``box_groups`` (from 0) ``lens_name`` is; None for a design without them."""
    if BOX_GROUPS not in settings:
        return None
    return lens_names(design_name, settings).index(lens_name)


def isolate_group(probe: Any, groups: list[dict[str, Any]], number: int) -> dict[str, Any]:
    """Leave only one black box in the loaded system (module docstring).

    Parameters
    ----------
    probe : probe_blackbox.Probe
        The connection, with the maker's file loaded.
    groups : list of dict
        The design's ``box_groups``.
    number : int
        Which of them to keep, from 0.

    Returns
    -------
    dict
        What was done: the group's settings, the box's surface in the maker's file, and the
        largest difference of the check rays.

    Raises
    ------
    RuntimeError
        If the file has another number of boxes than ``groups``, a solve or a configuration is
        still in force, or the box does not send the check rays where it did.
    """
    from probe_blackbox import read_settings, read_surfaces

    group = groups[number]
    lens_data = probe.oss.LDE
    drop_configurations(probe)
    surfaces = read_surfaces(probe)
    boxes = black_box_surfaces(surfaces)
    if len(boxes) != len(groups):
        raise RuntimeError(f"the file has black boxes on surfaces {boxes}, not {len(groups)}")
    box = boxes[number]
    wave = read_settings(probe)["primary_wavelength"]

    # The rays as they are in the whole file, at the surface before the box and the one behind it
    entering = probe.trace(CHECK_RAYS, box - 1, wave)
    leaving = probe.trace(CHECK_RAYS, box + 1, wave)
    if any(ray["error"] or not ray["n"] for ray in [*entering, *leaving]):
        raise RuntimeError(f"a check ray was not traced: {entering}, {leaving}")
    before_box_mm = float(surfaces[box - 1]["thickness"])

    # Spacings may follow those of surfaces that are about to go. A box's own cannot be read.
    for row in surfaces[1:-1]:
        if row["surface"] not in boxes:
            lens_data.GetSurfaceAt(row["surface"]).ThicknessCell.MakeSolveFixed()

    lens_data.GetSurfaceAt(STOP_SURFACE).IsStop = True
    # From the back, so that the numbers of the surfaces still to go do not change
    unwanted = [*range(len(surfaces) - 2, box + 1, -1), *range(box - 1, STOP_SURFACE, -1)]
    for index in unwanted:
        lens_data.RemoveSurfaceAt(index)
    lens_data.GetSurfaceAt(STOP_SURFACE).Thickness = STOP_TO_BOX_MM
    lens_data.GetSurfaceAt(STOP_SURFACE + 2).Thickness = float(group["air_behind_mm"])
    set_beam(probe, group)

    status = str(probe.oss.update_status() or "Okay")
    if status.strip().lower() != "okay":
        raise RuntimeError(f"with only the {group['name']} group left, Zemax says: {status}")
    check_shape(read_surfaces(probe), float(group["air_behind_mm"]))

    launched = [at_stop(ray, before_box_mm - STOP_TO_BOX_MM) for ray in entering]
    now = probe.trace(launched, STOP_SURFACE + 2, wave, from_surface=STOP_SURFACE)
    difference = max(
        abs(a[key] - b[key])
        for a, b in zip(leaving, now, strict=True)
        for key in ("x", "y", "l", "m")
    )
    if any(ray["error"] for ray in now) or not difference < SAME_RAY:
        raise RuntimeError(
            f"taken out of its file, the {group['name']} group sends rays elsewhere, by up to "
            f"{difference}: {leaving}, {now}"
        )
    return {"group": group, "surface_in_file": box, "largest_difference": difference}


def black_box_surfaces(surfaces: list[dict[str, Any]]) -> list[int]:
    """The indices of the black boxes among ``probe_blackbox.read_surfaces``' rows."""
    return [row["surface"] for row in surfaces if "black" in str(row["type"]).lower()]


def drop_configurations(probe: Any) -> None:
    """Keep the first configuration only, and switch off what the others were made with.

    A multi-configuration operand left in force would put a wavelength or a spacing back after
    the sampler had changed it, so each is turned into a comment (``MOFF``).
    """
    editor = probe.oss.MCE
    editor.SetCurrentConfiguration(1)
    if editor.NumberOfConfigurations > 1:
        editor.MakeSingleConfiguration()
    if editor.NumberOfConfigurations != 1:
        raise RuntimeError(f"{editor.NumberOfConfigurations} configurations are left")
    off = probe.zos.ZOSAPI.Editors.MCE.MultiConfigOperandType.MOFF
    for number in range(1, editor.NumberOfOperands + 1):
        operand = editor.GetOperandAt(number)
        if "MOFF" not in str(operand.Type):
            operand.ChangeType(off)
    left = [str(editor.GetOperandAt(n).Type) for n in range(1, editor.NumberOfOperands + 1)]
    if any("MOFF" not in kind for kind in left):
        raise RuntimeError(f"multi-configuration operands are still in force: {left}")


def set_beam(probe: Any, group: dict[str, Any]) -> None:
    """Give the system the group's own beam: parallel light over ``entrance_pupil_mm`` (across),
    at the angles ``fields_deg``, the largest last."""
    from prepare_box import set_field_angles

    data = probe.oss.SystemData
    kinds = probe.zos.ZOSAPI.SystemData
    data.Aperture.ApertureType = kinds.ZemaxApertureType.EntrancePupilDiameter
    data.Aperture.ApertureValue = float(group["entrance_pupil_mm"])
    data.Aperture.AFocalImageSpace = False
    data.Fields.SetFieldType(kinds.FieldType.Angle)
    set_field_angles(probe, [float(angle) for angle in group["fields_deg"]])


def check_shape(surfaces: list[dict[str, Any]], air_behind_mm: float) -> None:
    """Raise a RuntimeError unless the system is object, stop, box, output plane, image."""
    stops = [row["surface"] for row in surfaces if row["is_stop"]]
    wanted = [STOP_TO_BOX_MM, air_behind_mm]
    if len(surfaces) != STOP_SURFACE + 4:
        raise RuntimeError(f"not a stop, one box and an image: {surfaces}")
    thicknesses = [surfaces[index]["thickness"] for index in (STOP_SURFACE, STOP_SURFACE + 2)]
    if (
        black_box_surfaces(surfaces) != [STOP_SURFACE + 1]
        or stops != [STOP_SURFACE]
        or max(abs(a - b) for a, b in zip(thicknesses, wanted, strict=True)) > SAME_RAY
    ):
        raise RuntimeError(f"not a stop, one box and an image: {surfaces}")


def at_stop(ray: dict[str, float], along_mm: float) -> tuple[float, ...]:
    """A ray ``(x, y, z, l, m, n)`` in the axes of a surface, carried through air to the plane
    ``along_mm`` behind that surface's vertex and given in that plane's axes."""
    path_mm = (along_mm - ray["z"]) / ray["n"]
    x, y = ray["x"] + path_mm * ray["l"], ray["y"] + path_mm * ray["m"]
    if not math.isfinite(path_mm):
        raise RuntimeError(f"the ray does not go along the axis: {ray}")
    return (x, y, 0.0, ray["l"], ray["m"], ray["n"])
