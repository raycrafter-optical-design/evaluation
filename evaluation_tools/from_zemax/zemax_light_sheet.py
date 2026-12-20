"""Zemax's Physical Optics Propagation (POP) through a cylinder's line focus, for
``make_zemax_reference.py`` (raycrafter #439): is RayCrafter's light-sheet profile right?

RayCrafter works out a light sheet's profile across its line focus from rays, each a plane wave
(``raycrafter.core.light_sheet``). POP carries the wave itself, with diffraction at every
surface, so it relies on nothing RayCrafter does. The copies of the design with the image plane
moved along the light are written by ``evaluation_tools.from_raycrafter.light_sheet_designs`` and
listed in the design's ``zemax_analyses.json`` (added to a run that exists with
``--only light_sheet``)::

    "light_sheet": {"files": ["light_sheet/a.zmx", ...], "sampling": 2048,
                    "array_width_mm": 100.0, "reason": "..."}

Each file is loaded and POP run from the entrance pupil to the image for field 1, a uniform beam
as wide as the entrance pupil (``zemax_pop.run_pop_field``, which ran on Zemax for evaluation
#160: its Top Hat beam is round). The array is ``array_width_mm`` wide at the start, wider than
OpticStudio would make it: POP's grid at a far-field focus is wavelength x distance / width, and
the sheet is a few um thin. Written: ``light_sheet/<name>_irradiance.csv.gz`` for each file, and
``light_sheet/light_sheet_run.json`` with the settings POP had (the width it would have chosen
too).

POP runs with "Separate X/Y" (``separate_xy``): its first run (2026-12-20) had one round pilot
beam, which did not move to the far field across the sheet, so the grid there stayed as coarse as
at the lens (24 um pixels across a 3.4 um sheet), reported by ``light_sheet_designs.compare`` as
too few pixels across the waist. That run was not kept. With Separate X/Y: NOT YET RUN IN ZEMAX.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax.zemax_pop import DEFAULT_SAMPLING, run_pop_field

LOG = logging.getLogger("make_zemax_reference")
FOLDER = "light_sheet"


def irradiance_name(relative: str, sampling: int | None = None) -> str:
    """Where a file's irradiance is written, in the output folder: ``light_sheet/<stem>_...``,
    or for the sampling check ``light_sheet/sampling_<n>/<stem>_...``."""
    folder = FOLDER if sampling is None else f"{FOLDER}/sampling_{sampling}"
    return f"{folder}/{Path(relative).stem}_irradiance.csv.gz"


def do_light_sheet(
    run: Any, plan: dict[str, Any], design_dir: Path, open_file: Callable[[Path], Any]
) -> None:
    """POP of field 1 on each file of ``plan`` (``run`` is ``make_zemax_reference.Run``); a file
    that fails is logged and recorded, and the others are still done."""
    LOG.info("==== %s", FOLDER)
    check = plan.get("sampling_check")
    if check:
        do_sampling_check(run, plan, check, design_dir, open_file)
    if (run.output / FOLDER / "light_sheet_run.json").exists():
        LOG.info("%s: already run, kept", FOLDER)  # the output is only ever added to
        return
    sampling = plan.get("sampling", DEFAULT_SAMPLING)
    record: dict[str, Any] = {
        "sampling": sampling,
        "array_width_mm": plan["array_width_mm"],
        "per_file": {},
        "failed": [],
    }
    for name in plan["files"]:
        entry: dict[str, Any] = {}
        record["per_file"][name] = entry
        step = f"light sheet {name}"
        before = len(run.failed)
        run.attempt(
            step,
            lambda name=name, entry=entry: one_file(run, name, plan, design_dir, open_file, entry),
        )
        if len(run.failed) > before:
            record["failed"].append(step)
    run.write_json(f"{FOLDER}/light_sheet_run.json", record)


def do_sampling_check(
    run: Any,
    plan: dict[str, Any],
    check: dict[str, Any],
    design_dir: Path,
    open_file: Callable[[Path], Any],
) -> None:
    """POP again on some of the files at a finer sampling (``sampling_check``: its ``sampling``
    and ``files``), into ``light_sheet/sampling_<n>/``, unless done: does POP's profile move
    towards RayCrafter's where they differ? (On the first run, 2048, two planes away from the
    waist differed by 0.03 in their fine ripples, while RayCrafter's had converged to 0.001.)"""
    sampling = check["sampling"]
    folder = f"{FOLDER}/sampling_{sampling}"
    if (run.output / folder / "light_sheet_run.json").exists():
        LOG.info("%s: already run, kept", folder)
        return
    finer = {**plan, "sampling": sampling}
    record: dict[str, Any] = {"sampling": sampling, "per_file": {}, "failed": []}
    for name in check["files"]:
        entry: dict[str, Any] = {}
        record["per_file"][name] = entry
        step = f"light sheet {name} at {sampling}"
        before = len(run.failed)
        run.attempt(
            step,
            lambda name=name, entry=entry: one_file(
                run, name, finer, design_dir, open_file, entry, sampling
            ),
        )
        if len(run.failed) > before:
            record["failed"].append(step)
    run.write_json(f"{folder}/light_sheet_run.json", record)


def one_file(
    run: Any,
    name: str,
    plan: dict[str, Any],
    design_dir: Path,
    open_file: Callable[[Path], Any],
    entry: dict[str, Any],
    check_sampling: int | None = None,
) -> None:
    """Open one file and write its POP irradiance; ``entry`` collects its settings.
    ``check_sampling`` writes it into the sampling check's folder."""
    open_file(design_dir / name)
    semi_diameter_mm = run.operand("EPDI") / 2.0
    entry["semi_diameter_mm"] = semi_diameter_mm
    run_pop_field(
        run,
        1,
        {"sampling": plan.get("sampling", DEFAULT_SAMPLING)},
        semi_diameter_mm,
        entry,
        array_width_mm=plan["array_width_mm"],
        relative=irradiance_name(name, check_sampling),
        separate_xy=True,
    )
