"""Copies of a design with one build error each, traced by Zemax through focus, for
``make_zemax_reference.py`` (raycrafter #257, stage A): RayCrafter's tolerance builds and their
refocus, against Zemax's RMS wavefront at RayCrafter's own field points.

The copies are written by ``evaluation_tools.from_raycrafter.tolerancing_designs`` and listed in
the design's ``zemax_analyses.json`` (added to a run that exists with ``--only tolerancing``, or
done with the first run of a new design)::

    "tolerancing": {"files": ["d.zmx", "tolerancing/a.zmx", ...], "fields": [[hx, hy], ...],
                    "scan_reach_mm": 0.15, "scan_step_mm": 0.01, "reason": "..."}

``files`` are relative to the design's folder; ``fields`` are Zemax's normalised field points,
which need not be among the file's own fields (an operand takes any Hx, Hy; the diagonals are
up to ``LARGEST_RADIUS`` from the axis, a little past the file's largest field). Each file is
loaded, and Zemax's status must be Okay with the chief ray and four rays reaching the image
(``zemax_variants.require_okay``). Quick Focus on the RMS wavefront from the centroid, with the
file's own fields, puts the image near focus; then, with the last thickness stepped
``scan_step_mm`` apart over ``scan_reach_mm`` each way of where Quick Focus left it, the status is
read again after each step and the RMS wavefront from the centroid (RWCE) of every field point
is read. Written: ``tolerancing/quick_focus.csv`` (one row a file) and
``tolerancing/wavefront_through_focus.csv`` (one row a file, step and field).

Every call here is one the ``perturbed`` step (``zemax_perturbed.py``, run 2026-12-20) or the
``finite_object`` step (``require_okay``) has made in Zemax: the thickness read and set, Quick
Focus with its criterion found by name, and RWCE at a field point (``zemax_rays.beam_numbers``).
NOT YET RUN IN ZEMAX as a step.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax.zemax_perturbed import wavefront_criterion
from evaluation_tools.from_zemax.zemax_rays import QUADRATURE_RINGS
from evaluation_tools.from_zemax.zemax_variants import require_okay

LOG = logging.getLogger("make_zemax_reference")
FOLDER = "tolerancing"
PLAN_KEYS = ("files", "fields", "scan_reach_mm", "scan_step_mm")
MOST_STEPS_EACH_WAY = 50
# How far beyond the file's largest field a point may be (normalised radius). RayCrafter's
# diagonal points are at the largest angle to the axis, so their x and y angles (whose tangents
# are the slopes) reach a little past Zemax's unit circle of angles: 1.0063 at 11 degrees.
LARGEST_RADIUS = 1.01


def tolerancing_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``tolerancing`` settings, checked (no Zemax needed).

    Raises
    ------
    SystemExit
        If a key is missing, a field point is beyond ``LARGEST_RADIUS``, or the scan is not a
        whole number of steps of at most ``MOST_STEPS_EACH_WAY`` each way.
    """
    plan = settings[FOLDER]
    missing = [key for key in PLAN_KEYS if key not in plan]
    if missing:
        raise SystemExit(f"tolerancing: no {', '.join(missing)}")
    if not plan["files"] or not plan["fields"]:
        raise SystemExit("tolerancing: no files or no fields")
    for hx, hy in plan["fields"]:
        if hx * hx + hy * hy > LARGEST_RADIUS**2:
            raise SystemExit(f"tolerancing: the field ({hx}, {hy}) is beyond the largest")
    steps = plan["scan_reach_mm"] / plan["scan_step_mm"] if plan["scan_step_mm"] > 0 else 0.0
    if not 1 <= round(steps) <= MOST_STEPS_EACH_WAY or abs(steps - round(steps)) > 1e-9:
        raise SystemExit("tolerancing: scan_reach_mm must be 1 to 50 steps of scan_step_mm")
    return plan


def plan_text(settings: dict[str, Any]) -> str:
    """What the step does, for ``--list``."""
    plan = tolerancing_plan(settings)
    steps = round(plan["scan_reach_mm"] / plan["scan_step_mm"])
    return (
        f"    on each of {len(plan['files'])} files ({plan['files'][0]}, ...): status Okay, Quick "
        f"Focus on the wavefront, then RWCE at {len(plan['fields'])} field points with the image "
        f"moved {plan['scan_step_mm']:g} mm at a time, {steps} steps each way: tolerancing/ (or "
        "alone, on a design already run: --only tolerancing). Not yet run in Zemax"
    )


def do_tolerancing(
    run: Any, settings: dict[str, Any], design_dir: Path, open_file: Callable[[Path], Any]
) -> None:
    """Write the two tables of the module docstring; ``run`` is ``make_zemax_reference.Run``.
    A file that fails (its status not Okay, or a call that raises) is logged and the others
    are still done."""
    plan = tolerancing_plan(settings)
    LOG.info("==== %s", FOLDER)
    foci: list[dict[str, Any]] = []
    scan: list[dict[str, Any]] = []
    for name in plan["files"]:
        run.attempt(
            f"tolerancing {name}",
            lambda name=name: one_file(run, name, plan, design_dir, open_file, foci, scan),
        )
    run.write_csv(f"{FOLDER}/quick_focus.csv", foci)
    run.write_csv(f"{FOLDER}/wavefront_through_focus.csv", scan)


def one_file(
    run: Any,
    name: str,
    plan: dict[str, Any],
    design_dir: Path,
    open_file: Callable[[Path], Any],
    foci: list[dict[str, Any]],
    scan: list[dict[str, Any]],
) -> None:
    """The rows of one file, added to ``foci`` and ``scan`` only once all of them are read."""
    open_file(design_dir / name)
    require_okay(run, f"tolerancing {name}, as loaded")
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
    rows = []
    thickness = run.oss.LDE.GetSurfaceAt(surface)
    steps = round(plan["scan_reach_mm"] / plan["scan_step_mm"])
    try:
        for step in range(-steps, steps + 1):
            thickness.Thickness = after + step * plan["scan_step_mm"]
            set_mm = float(thickness.Thickness)
            require_okay(run, f"tolerancing {name}, image at {set_mm:.6f} mm")
            for field, (hx, hy) in enumerate(plan["fields"], start=1):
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
            "status": "Okay",  # require_okay stopped the file otherwise
        }
    )
    scan.extend(rows)
