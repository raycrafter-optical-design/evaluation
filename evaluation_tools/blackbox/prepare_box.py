"""Put a loaded black-box file into the shape ``sample_blackbox`` needs.

The sampler wants the stop on surface 1, a straight axis from there to the box, and fields given
as angles. Two vendor files are not like that:

- FTH100-1064 has two scan mirrors between its stop and the box. Flat mirrors only fold the axis,
  so they are removed and the stop put the same distance straight in front of the box.
- TL200-2P2 gives its fields as real image heights. They are replaced by the angles of the chief
  rays that reach those heights, which are the same rays.

Only the system in memory is changed; nothing is saved. Run on the Zemax PC by the sampler.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

# probe_blackbox is a script beside this one, and make_zemax_reference imports this module too
sys.path.insert(0, str(Path(__file__).resolve().parent))

from probe_blackbox import Probe, box_surface, read_settings, read_surfaces

from evaluation_tools.blackbox.pupil import STOP_SURFACE

# Rays compared before and after unfolding, as (hx, hy, px, py)
UNFOLD_CHECK_RAYS = [
    (0.0, 0.0, 0.0, 1.0),
    (0.0, 0.0, 0.7, 0.0),
    (0.0, 0.5, 0.0, 0.0),
    (0.0, 1.0, 0.5, 0.5),
]
UNFOLD_TOLERANCE = 1e-8  # mm, and direction cosine


def radial_output(probe: Probe, to_surface: int, wave: int) -> list[tuple[float, float]]:
    """Each check ray's distance from the axis and the size of its transverse direction.

    A fold mirrors the coordinates but leaves both unchanged.
    """
    results = probe.trace(UNFOLD_CHECK_RAYS, to_surface, wave)
    if any(result["error"] for result in results):
        raise RuntimeError(f"a check ray for unfolding was not traced: {results}")
    return [(math.hypot(r["x"], r["y"]), math.hypot(r["l"], r["m"])) for r in results]


def unfold_before_box(probe: Probe) -> dict[str, Any] | None:
    """Replace whatever is between the stop and the box by the same length of straight air.

    Returns what was done, or None if the stop is already surface 1 (the file is left alone).

    Raises
    ------
    RuntimeError
        If the stop is not in front of the box, or the rays behind the box change.
    """
    surfaces = read_surfaces(probe)
    stop = next(row["surface"] for row in surfaces if row["is_stop"])
    if stop == STOP_SURFACE:
        return None
    box = box_surface(surfaces)
    if stop > box:
        raise RuntimeError(f"the stop (surface {stop}) is behind the black box (surface {box})")

    # A scanning file holds one mirror position per configuration, and may be saved with the
    # mirrors turned (FTH100-1064 is). Configuration 1 has them at rest.
    if probe.oss.MCE.NumberOfConfigurations > 1:
        probe.oss.MCE.SetCurrentConfiguration(1)
        while probe.oss.MCE.NumberOfConfigurations > 1:
            probe.oss.MCE.DeleteConfiguration(2)
        probe.oss.update_status()

    wave = read_settings(probe)["primary_wavelength"]
    before = radial_output(probe, box + 1, wave)
    distance_mm = sum(abs(float(surfaces[i]["thickness"])) for i in range(stop, box))

    # From the box backwards, so that the numbers of the surfaces still to go do not change
    for index in range(box - 1, 0, -1):
        if index != stop:
            probe.oss.LDE.RemoveSurfaceAt(index)
    surface = probe.oss.LDE.GetSurfaceAt(STOP_SURFACE)
    surface.ThicknessCell.MakeSolveFixed()
    surface.Thickness = distance_mm
    probe.oss.update_status()

    new_box = box_surface(read_surfaces(probe))
    after = radial_output(probe, new_box + 1, wave)
    difference = max(abs(a - b) for old, new in zip(before, after) for a, b in zip(old, new))
    if new_box != STOP_SURFACE + 1 or not difference < UNFOLD_TOLERANCE:
        raise RuntimeError(
            f"unfolding changed the rays behind the box by {difference} (before {before}, "
            f"after {after})"
        )
    return {
        "surfaces_removed": box - 2,
        "stop_to_box_mm": distance_mm,
        "largest_difference": difference,
    }


def set_field_angles(probe: Probe, angles_deg: list[float]) -> None:
    """Give the system these field angles along y, for a file whose scan is in its mirrors."""
    fields = probe.oss.SystemData.Fields
    while fields.NumberOfFields < len(angles_deg):
        fields.AddField(0.0, angles_deg[fields.NumberOfFields], 1.0)
    for number, angle in enumerate(angles_deg, start=1):
        fields.GetField(number).X = 0.0
        fields.GetField(number).Y = angle
    probe.oss.update_status()
    held = [field["y"] for field in read_settings(probe)["fields"]]
    if held != angles_deg:
        raise RuntimeError(f"the fields did not take the angles {angles_deg}: {held}")


def fields_as_angles(probe: Probe) -> list[float] | None:
    """Replace fields given as heights by the chief rays' angles (degrees) at the stop.

    Returns the angles, or None if the fields are angles already. All fields must lie along y,
    with the object at infinity.
    """
    settings = read_settings(probe)
    if "Angle" in str(settings["field_type"]):
        return None
    if any(field["x"] for field in settings["fields"]):
        raise RuntimeError(f"expected fields along y only: {settings['fields']}")

    largest = max(abs(field["y"]) for field in settings["fields"])
    chief_rays = [(0.0, field["y"] / largest, 0.0, 0.0) for field in settings["fields"]]
    traced = probe.trace(chief_rays, STOP_SURFACE, settings["primary_wavelength"])
    if any(result["error"] or not result["n"] for result in traced):
        raise RuntimeError(f"a chief ray was not traced: {traced}")
    angles = [abs(math.degrees(math.atan2(r["m"], r["n"]))) for r in traced]

    fields = probe.oss.SystemData.Fields
    fields.SetFieldType(probe.zos.ZOSAPI.SystemData.FieldType.Angle)
    for number, angle in enumerate(angles, start=1):
        fields.GetField(number).X = 0.0
        fields.GetField(number).Y = angle
    probe.oss.update_status()
    held = [field["y"] for field in read_settings(probe)["fields"]]
    if any(abs(a - b) > 1e-9 for a, b in zip(held, angles, strict=True)):
        raise RuntimeError(f"the fields did not take the angles {angles}: {held}")
    return angles
