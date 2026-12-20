"""Copies of a design with one lens out of place, traced by Zemax, for ``make_zemax_reference.py``
(raycrafter #402): does RayCrafter's tolerance analysis move, tilt and turn a lens as Zemax does?

The copies are written by ``evaluation_tools.from_raycrafter.perturbed_designs`` (coordinate
breaks round one lens) and listed in the design's ``zemax_analyses.json`` (added to a run that
exists with ``--only perturbed``)::

    "perturbed": {"files": ["perturbed/a.zmx", ...], "fields_hy": [0.0, 1.0], "reason": "..."}

``files`` are relative to the design's folder; ``fields_hy`` are the file's fields, normalised.
Each file is loaded and, as it is saved: each field's pupil grid traced to the image, and its
whole-beam numbers (RMS spot and wavefront). Then every field but the first is deleted and
Quick Focus run on the RMS wavefront from the centroid, as RayCrafter's autofocus on the
wavefront works on one field; the last thickness before and after is recorded, with the
criterion's name read back. Written: ``perturbed/rays_at_image.csv`` (one row a ray),
``perturbed/beam_numbers.csv`` (one row a file and field) and ``perturbed/quick_focus.csv`` (one
row a file).

NOT YET RUN IN ZEMAX: written on 2026-12-20 without OpticStudio at hand. The Quick Focus
criterion is looked up by name (``WAVEFRONT_CRITERIA``, the first that the enumeration has); if
none is there, the step fails naming those it has.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax.zemax_rays import beam_numbers, trace_pupil

LOG = logging.getLogger("make_zemax_reference")
FOLDER = "perturbed"
# The names ZOS-API versions give Quick Focus's RMS wavefront criterion, the first found is used
WAVEFRONT_CRITERIA = ("WavefrontOPD", "RMSWavefront", "Wavefront")


def wavefront_criterion(run: Any) -> tuple[Any, str]:
    """Quick Focus's RMS wavefront criterion and its name; ValueError naming those there are."""
    criteria = run.zos.ZOSAPI.Tools.General.QuickFocusCriterion
    for name in WAVEFRONT_CRITERIA:
        if hasattr(criteria, name):
            return getattr(criteria, name), name
    names = [name for name in dir(criteria) if not name.startswith("_")]
    raise ValueError(f"no RMS wavefront criterion among Quick Focus's {names}")


def do_perturbed(
    run: Any, plan: dict[str, Any], design_dir: Path, open_file: Callable[[Path], Any]
) -> None:
    """Write the three tables of the module docstring; ``run`` is ``make_zemax_reference.Run``.
    A file that fails is logged and the others are still done."""
    LOG.info("==== %s", FOLDER)
    rays: list[dict[str, Any]] = []
    numbers: list[dict[str, Any]] = []
    foci: list[dict[str, Any]] = []
    for name in plan["files"]:
        run.attempt(
            f"perturbed {name}",
            lambda name=name: one_file(
                run, name, plan["fields_hy"], design_dir, open_file, rays, numbers, foci
            ),
        )
    run.write_csv(f"{FOLDER}/rays_at_image.csv", rays)
    run.write_csv(f"{FOLDER}/beam_numbers.csv", numbers)
    run.write_csv(f"{FOLDER}/quick_focus.csv", foci)


def one_file(
    run: Any,
    name: str,
    fields_hy: list[float],
    design_dir: Path,
    open_file: Callable[[Path], Any],
    rays: list[dict[str, Any]],
    numbers: list[dict[str, Any]],
    foci: list[dict[str, Any]],
) -> None:
    """The rows of one file, added to ``rays``, ``numbers`` and ``foci``."""
    open_file(design_dir / name)
    for field, hy in enumerate(fields_hy, start=1):
        rays += [
            {"file": name, "field": field, **ray} for ray in trace_pupil(run, 0.0, hy, "Image")
        ]
        numbers.append({"file": name, "field": field, **beam_numbers(run, 0.0, hy)})
    fields = run.oss.SystemData.Fields
    while fields.NumberOfFields > 1:
        fields.DeleteFieldAt(fields.NumberOfFields)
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
    LOG.info("%s: Quick Focus (%s) moved the image %+.6f mm", name, criterion_name, after - before)
    foci.append(
        {
            "file": name,
            "criterion": criterion_name,
            "surface": surface,
            "thickness_before_mm": before,
            "thickness_after_mm": after,
        }
    )
