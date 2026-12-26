"""Copies of a design with one build error each, traced by Zemax through focus, for
``make_zemax_reference.py`` (raycrafter #257, stage A): RayCrafter's tolerance builds and their
refocus, against Zemax's RMS wavefront at RayCrafter's own field points.

The copies are written by ``evaluation_tools.from_raycrafter.tolerancing_designs`` and listed in
the design's ``zemax_analyses.json`` (added to a run that exists with ``--only tolerancing``, or
done with the first run of a new design)::

    "tolerancing": {"files": ["d.zmx", "tolerancing/a.zmx", ...],
                    "fields_deg": [[x_deg, y_deg], ...],
                    "scan_reach_mm": 0.15, "scan_step_mm": 0.01, "reason": "..."}

``files`` are relative to the design's folder. ``fields_deg`` are Zemax field angles (degrees;
their tangents are the beam's slopes), which need not be among the file's own fields: an operand
takes any Hx, Hy. Each file, in this order:

1. is loaded, and Zemax's status must be Okay with the chief ray and four rays reaching the image
   (``zemax_variants.require_okay``); its fields must be angles, normalised radially;
2. Quick Focus on the RMS wavefront from the centroid, with the file's own fields, puts the image
   near focus; the status is read again;
3. RayCrafter's diagonal points are at the largest angle to the axis, so their x and y angles
   reach past the file's largest field (1.0062 of it at 11 degrees): one field is added at the
   farthest of them, so that every point is within Zemax's unit circle of normalised fields,
   the field is read back and the status read again. Each point's Hx, Hy is then its angles
   over the largest field Zemax now has;
4. the chief ray of each point is read at the image (``REAX``, ``REAY``), and that of the file's
   own largest field before the field was added: ``tolerancing_designs`` checks from them that
   the points are where RayCrafter has them;
5. with the last thickness stepped ``scan_step_mm`` apart over ``scan_reach_mm`` each way of where
   Quick Focus left it, the status is read after each step and the RMS wavefront from the
   centroid (RWCE) of every point is read. The thickness is put back where Quick Focus left it.

The same step under the key ``tolerancing_builds`` does the files of stage B, builds with every
error at once and errors of a design that sends the light back (``tolerancing_builds.py``), into a
folder of that name.

Written: ``tolerancing/quick_focus.csv`` (one row a file), ``tolerancing/chief_rays.csv`` (one
row a file and point) and ``tolerancing/wavefront_through_focus.csv`` (one row a file, step and
point). The next file is loaded afresh, as is the design by every later step.

Every call here is one that an earlier step has made in Zemax: the thickness read and set, Quick
Focus with its criterion found by name, and the RMS wavefront scan through focus (``perturbed``,
``zemax_perturbed.py``); RWCE, REAX and REAY at a field point (``zemax_rays.beam_numbers``); a
field added and its X and Y read back (``make_zemax_reference.set_own_fields``); the field type
and normalisation read (``read_system``); the status (``require_okay``). First run as a
step on 2026-12-25 (OpticStudio 24.1.3, ``250mm_TL_achro_obj_at_infinity``), with no failed step.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax.zemax_perturbed import wavefront_criterion
from evaluation_tools.from_zemax.zemax_rays import QUADRATURE_RINGS
from evaluation_tools.from_zemax.zemax_variants import require_okay

LOG = logging.getLogger("make_zemax_reference")
FOLDER = "tolerancing"
PLAN_KEYS = ("files", "fields_deg", "scan_reach_mm", "scan_step_mm")
MOST_STEPS_EACH_WAY = 50
# A point's normalised field radius may pass 1 by rounding only (the farthest point is the
# field added, so its radius is 1 to within this).
ROUNDING = 1e-12
FIELD_TYPE = "Angle"
NORMALIZATION = "Radial"


def tolerancing_plan(settings: dict[str, Any], folder: str = FOLDER) -> dict[str, Any]:
    """The design's ``tolerancing`` settings, or those of ``folder``, checked (no Zemax needed).

    Raises
    ------
    SystemExit
        If a key is missing, a field point is not an angle below 90 degrees, or the scan is not
        a whole number of steps of at most ``MOST_STEPS_EACH_WAY`` each way.
    """
    plan = settings[folder]
    missing = [key for key in PLAN_KEYS if key not in plan]
    if missing:
        raise SystemExit(f"{folder}: no {', '.join(missing)}")
    if not plan["files"] or not plan["fields_deg"]:
        raise SystemExit(f"{folder}: no files or no fields")
    for x_deg, y_deg in plan["fields_deg"]:
        if not (abs(x_deg) < 90.0 and abs(y_deg) < 90.0):
            raise SystemExit(f"{folder}: the field ({x_deg}, {y_deg}) deg is not an angle")
    steps = plan["scan_reach_mm"] / plan["scan_step_mm"] if plan["scan_step_mm"] > 0 else 0.0
    if not 1 <= round(steps) <= MOST_STEPS_EACH_WAY or abs(steps - round(steps)) > 1e-9:
        raise SystemExit(f"{folder}: scan_reach_mm must be 1 to 50 steps of scan_step_mm")
    return plan


def plan_text(settings: dict[str, Any], folder: str = FOLDER) -> str:
    """What the step does, for ``--list``."""
    plan = tolerancing_plan(settings, folder)
    steps = round(plan["scan_reach_mm"] / plan["scan_step_mm"])
    return (
        f"    on each of {len(plan['files'])} files ({plan['files'][0]}, ...): status Okay, Quick "
        "Focus on the wavefront, Okay, a field added at the farthest point, Okay, the chief ray "
        f"and then RWCE at {len(plan['fields_deg'])} field points with the image moved "
        f"{plan['scan_step_mm']:g} mm at a time, {steps} steps each way, Okay at each: "
        f"{folder}/ (or alone, on a design already run: --only {folder})"
    )


def normalised_points(
    points_deg: list[list[float]], largest_field_deg: float
) -> list[tuple[float, float]]:
    """Each point's Hx, Hy: its angles over the largest field (radial normalisation).

    Raises
    ------
    RuntimeError
        If a point is beyond Zemax's unit circle (the field that holds it was not added).
    """
    points = [(x_deg / largest_field_deg, y_deg / largest_field_deg) for x_deg, y_deg in points_deg]
    beyond = [point for point in points if math.hypot(*point) > 1.0 + ROUNDING]
    if beyond:
        raise RuntimeError(f"field points beyond the largest field: {beyond}")
    return points


def do_tolerancing(
    run: Any,
    settings: dict[str, Any],
    design_dir: Path,
    open_file: Callable[[Path], Any],
    folder: str = FOLDER,
) -> None:
    """Write the three tables of the module docstring; ``run`` is ``make_zemax_reference.Run``.
    ``folder`` is the settings' key and the output's folder (``tolerancing_builds``: stage B).
    A file that fails (its status not Okay, or a call that raises) is logged and the others
    are still done."""
    plan = tolerancing_plan(settings, folder)
    LOG.info("==== %s", folder)
    foci: list[dict[str, Any]] = []
    chiefs: list[dict[str, Any]] = []
    scan: list[dict[str, Any]] = []
    for name in plan["files"]:
        run.attempt(
            f"{folder} {name}",
            lambda name=name: one_file(run, name, plan, design_dir, open_file, foci, chiefs, scan),
        )
    run.write_csv(f"{folder}/quick_focus.csv", foci)
    run.write_csv(f"{folder}/chief_rays.csv", chiefs)
    run.write_csv(f"{folder}/wavefront_through_focus.csv", scan)


def _field_angles(fields: Any) -> list[tuple[float, float]]:
    """The X and Y (degrees) of each of the system's fields, as Zemax has them."""
    return [
        (float(fields.GetField(number).X), float(fields.GetField(number).Y))
        for number in range(1, fields.NumberOfFields + 1)
    ]


def _chief_ray_mm(run: Any, hx: float, hy: float) -> tuple[float | None, float | None]:
    """The chief ray's x and y at the image surface (its own axes), as ``beam_numbers`` reads
    them."""
    image = run.oss.LDE.NumberOfSurfaces - 1
    return tuple(  # type: ignore[return-value]
        run.operand(name, image, run.wavelength, hx, hy, 0.0, 0.0) for name in ("REAX", "REAY")
    )


def _add_farthest_point(run: Any, name: str, points_deg: list[list[float]]) -> bool:
    """Add a field (weight 1) at the point farthest from the axis if it is beyond the file's
    largest field, read it back and check the status; True if one was added."""
    fields = run.oss.SystemData.Fields
    largest_own_deg = max(math.hypot(x, y) for x, y in _field_angles(fields))
    x_deg, y_deg = max(points_deg, key=lambda point: math.hypot(*point))
    if math.hypot(x_deg, y_deg) <= largest_own_deg * (1.0 + ROUNDING):
        return False
    count = fields.NumberOfFields
    fields.AddField(float(x_deg), float(y_deg), 1.0)
    require_okay(run, f"tolerancing {name}, a field added at ({x_deg:.6f}, {y_deg:.6f}) deg")
    found = _field_angles(fields)
    if len(found) != count + 1 or not all(
        abs(have - want) <= 1e-9 for have, want in zip(found[-1], (x_deg, y_deg), strict=True)
    ):
        raise RuntimeError(f"tolerancing {name}: the fields read back as {found}")
    return True


def one_file(
    run: Any,
    name: str,
    plan: dict[str, Any],
    design_dir: Path,
    open_file: Callable[[Path], Any],
    foci: list[dict[str, Any]],
    chiefs: list[dict[str, Any]],
    scan: list[dict[str, Any]],
) -> None:
    """The rows of one file, added to ``foci``, ``chiefs`` and ``scan`` only once all of them
    are read."""
    try:
        open_file(design_dir / name)
    except SystemExit as error:  # a glass Zemax does not have, say: the rest is still done
        raise RuntimeError(f"{name} could not be opened: {error}") from error
    require_okay(run, f"tolerancing {name}, as loaded")
    fields = run.oss.SystemData.Fields
    field_type, normalization = str(fields.GetFieldType()), str(fields.Normalization)
    if (field_type, normalization) != (FIELD_TYPE, NORMALIZATION):
        raise RuntimeError(
            f"tolerancing {name}: fields of type {field_type}, normalised {normalization}; the "
            f"points are {FIELD_TYPE} fields, normalised {NORMALIZATION}"
        )
    criterion, criterion_name = wavefront_criterion(run)
    surface = run.oss.LDE.NumberOfSurfaces - 2  # the one whose thickness reaches the image
    before = float(run.oss.LDE.GetSurfaceAt(surface).Thickness)
    tool = run.oss.Tools.OpenQuickFocus()
    try:
        tool.Criterion = criterion
        tool.UseCentroid = True
        tool.RunAndWaitForCompletion()
    finally:
        tool.Close()
    after = float(run.oss.LDE.GetSurfaceAt(surface).Thickness)
    require_okay(run, f"tolerancing {name}, after Quick Focus")
    LOG.info("%s: Quick Focus (%s) moved the image %+.6f mm", name, criterion_name, after - before)

    # The chief ray of the file's own largest field, before a field is added (Hx, Hy of it
    # change when one is): the check that the added field moved no point.
    own = _field_angles(fields)
    largest_own_deg = max(math.hypot(x, y) for x, y in own)
    own_x_deg, own_y_deg = max(own, key=lambda point: math.hypot(*point))
    own_chief = _chief_ray_mm(run, own_x_deg / largest_own_deg, own_y_deg / largest_own_deg)
    added = _add_farthest_point(run, name, plan["fields_deg"])
    largest_deg = max(math.hypot(x, y) for x, y in _field_angles(fields))
    points = normalised_points(plan["fields_deg"], largest_deg)
    chief_rows = []
    for field, ((x_deg, y_deg), (hx, hy)) in enumerate(
        zip(plan["fields_deg"], points, strict=True), start=1
    ):
        chief_x_mm, chief_y_mm = _chief_ray_mm(run, hx, hy)
        chief_rows.append(
            {
                "file": name,
                "field": field,
                "x_deg": x_deg,
                "y_deg": y_deg,
                "hx": hx,
                "hy": hy,
                "chief_x_mm": chief_x_mm,
                "chief_y_mm": chief_y_mm,
            }
        )

    rows = []
    thickness = run.oss.LDE.GetSurfaceAt(surface)
    steps = round(plan["scan_reach_mm"] / plan["scan_step_mm"])
    try:
        for step in range(-steps, steps + 1):
            thickness.Thickness = after + step * plan["scan_step_mm"]
            set_mm = float(thickness.Thickness)
            require_okay(run, f"tolerancing {name}, image at {set_mm:.6f} mm")
            for field, (hx, hy) in enumerate(points, start=1):
                rms = run.operand("RWCE", QUADRATURE_RINGS, run.wavelength, hx, hy)
                rows.append(
                    {
                        "file": name,
                        "field": field,
                        "hx": hx,
                        "hy": hy,
                        "thickness_mm": set_mm,
                        "moved_mm": set_mm - before,
                        "rms_wavefront_centroid_waves": rms,
                    }
                )
    finally:
        thickness.Thickness = after
    foci.append(
        {
            "file": name,
            "criterion": criterion_name,
            "surface": surface,
            "thickness_before_mm": before,
            "thickness_after_mm": after,
            "largest_own_field_x_deg": own_x_deg,
            "largest_own_field_y_deg": own_y_deg,
            "largest_own_field_chief_x_mm": own_chief[0],
            "largest_own_field_chief_y_mm": own_chief[1],
            "field_added": added,
            "largest_field_deg": largest_deg,
            "status": "Okay",  # require_okay stopped the file otherwise
        }
    )
    chiefs.extend(chief_rows)
    scan.extend(rows)
