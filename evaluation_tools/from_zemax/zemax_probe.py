"""Several exports of one design traced by Zemax, for ``make_zemax_reference.py`` (raycrafter
#367): which of them does Zemax trace as meant?

Zemax took the wrong one of the two points where a ray meets a collimating 90 degree off-axis
parabola (the ray runs parallel to the mirror's vertex plane), and stopped every ray. The other
exports tilt the parabola very slightly, to see whether that settles the choice.

Opt-in, in a design's ``zemax_analyses.json`` (and added to a run that exists with
``--only probe``)::

    "probe": {"files": ["a.zmx", "probes/b.zmx"], "surfaces": [8, 11], "reason": "..."}

``files`` are relative to the design's folder. Each is loaded and the on-axis field's pupil grid
traced, as the file is saved (at rest). Written: ``probe/probe.csv``, one row for each file and
surface: the chief ray's position there, and the rays traced to the image and how many of them
Zemax stopped (an error, or vignetted).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax.zemax_rays import trace_pupil
from evaluation_tools.from_zemax.zemax_settings import PROBE as PROBE_FOLDER

LOG = logging.getLogger("make_zemax_reference")


def stopped_count(rays: list[dict[str, Any]]) -> int:
    """How many rays did not get through: an error, or vignetted."""
    return sum(1 for ray in rays if ray["ErrorCode"] != 0 or ray["vignetteCode"] != 0)


def do_probe(
    run: Any,
    plan: dict[str, Any],
    design_dir: Path,
    open_file: Callable[[Path], Any],
) -> None:
    """Write ``probe/probe.csv`` (see the module docstring); ``run`` is
    ``make_zemax_reference.Run``. A file that fails is logged and the others are still traced."""
    LOG.info("==== %s", PROBE_FOLDER)
    rows: list[dict[str, Any]] = []
    for name in plan["files"]:
        run.attempt(
            f"probe {name}",
            lambda name=name: rows.extend(
                probe_file(run, name, plan["surfaces"], design_dir, open_file)
            ),
        )
    run.write_csv(f"{PROBE_FOLDER}/probe.csv", rows)


def probe_file(
    run: Any,
    name: str,
    surfaces: list[int],
    design_dir: Path,
    open_file: Callable[[Path], Any],
) -> list[dict[str, Any]]:
    """The rows of one file: the chief ray at each of ``surfaces``, the rays stopped."""
    open_file(design_dir / name)
    at_image = trace_pupil(run, 0.0, 0.0, "Image")
    stopped = stopped_count(at_image)
    rows = []
    for surface in surfaces:
        chief = trace_pupil(run, 0.0, 0.0, surface)[0]  # the first ray is the chief ray
        LOG.info(
            "%s: surface %d chief y %s mm; %d of %d rays stopped",
            name,
            surface,
            chief["Y"],
            stopped,
            len(at_image),
        )
        rows.append(
            {
                "file": name,
                "surface": surface,
                "chief_x_mm": chief["X"],
                "chief_y_mm": chief["Y"],
                "rays": len(at_image),
                "rays_stopped": stopped,
            }
        )
    return rows
