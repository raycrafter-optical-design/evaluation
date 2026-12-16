"""Zemax's spider (``SPID``) checked with rays, for ``make_zemax_reference.py`` (raycrafter #393,
#418): how much of the on-axis beam gets through, and single rays either side of a vane's edge.

NOT YET RUN IN ZEMAX: written on 2026-12-16 from the batch ray trace the script's other steps
already use (``zemax_rays.trace_pupil``), without OpticStudio at hand.

Opt-in, in a design's ``zemax_analyses.json`` (and added to a run that exists with
``--only spider``)::

    "spider": {"surface": 2, "pupil_grid_steps": 600,
               "probes": [{"label": "...", "x_mm": 60.0, "y_mm": 0.4}, ...], "reason": "..."}

``surface`` is the Zemax surface that holds the spider. The design must have the spider in
collimated light in front of anything with power (ray aiming, on or off, then changes nothing
on axis), so that a ray of the on-axis beam at normalised pupil point (px, py) crosses it at
(px, py) times the entrance pupil's radius (Zemax's EPDI operand, half of it): that is how each
probe is aimed. Where Zemax says the
ray crossed the surface is written too, so a probe that misses its aim shows.

Written into ``spider/``:

``light_through.json``
    The on-axis beam traced as a fine grid of pupil points (``pupil_grid``, about
    ``pi / 4 * steps**2`` rays, in chunks), and the share that reaches the image with no error and
    unvignetted; how many each surface stopped; the grid's settings.
``probe_rays.csv``
    Each probe: its label, aim, pupil point, where it crossed the spider's surface, and its error
    and vignetting codes at the image (0: it got through; else the surface that stopped it).
``spider_run.json``
    The entrance pupil's radius, the wavelength number and any step that failed.

The grid is a square lattice turned by ``GRID_TURN_RAD`` and shifted by fractions of a step, so
that no row of points lies along a vane's edge (a lattice along x would count a 1 mm vane as a
whole number of rows): on the two designs it counts the open area to within 5e-5 of the closed
form at 400 steps (``tests/test_unit/test_zemax_spider.py``).
"""

from __future__ import annotations

import logging
import math
from typing import Any

from evaluation_tools.from_zemax.zemax_settings import SPIDER as SPIDER_FOLDER

LOG = logging.getLogger("make_zemax_reference")

DEFAULT_GRID_STEPS = 600
CHUNK = 10000  # rays per batch trace, as the light guide's
GRID_TURN_RAD = 0.5  # the lattice's turn: no simple fraction of a turn, so no row lies along a vane
GRID_SHIFT = (0.3819660112501051, 0.6180339887498949)  # of a step: the golden ratio's parts


def pupil_grid(steps: int) -> tuple[list[float], list[float]]:
    """Normalised pupil points (px, py) of a turned square lattice, ``steps`` points across the
    pupil's diameter (about ``pi / 4 * steps**2`` in all), inside the unit circle (see the module
    docstring). Standard library only, as the Zemax PC runs it."""
    step = 2.0 / steps
    reach = steps // 2 + 2  # rows and columns enough to cover the circle once turned
    cosine, sine = math.cos(GRID_TURN_RAD), math.sin(GRID_TURN_RAD)
    xs, ys = [], []
    for row in range(-reach, reach + 1):
        v = (row + GRID_SHIFT[1]) * step
        for column in range(-reach, reach + 1):
            u = (column + GRID_SHIFT[0]) * step
            x, y = cosine * u - sine * v, sine * u + cosine * v
            if x * x + y * y <= 1.0:
                xs.append(x)
                ys.append(y)
    return xs, ys


def probe_points(
    centre_mm: tuple[float, float],
    arm_angles_deg: list[float],
    along_mm: float,
    offsets_mm: list[float],
) -> list[dict[str, Any]]:
    """Probes across each arm: at ``along_mm`` from the spider's centre along the arm, and
    ``offset`` across it (towards the arm's left, seen from the centre), for each offset.

    Used to write the ``probes`` of a design's settings; the label says where each is.
    """
    probes = []
    for angle in arm_angles_deg:
        radians = math.radians(angle)
        along = (math.cos(radians), math.sin(radians))
        across = (-math.sin(radians), math.cos(radians))
        for offset in offsets_mm:
            probes.append(
                {
                    "label": f"arm at {angle:g} deg, {offset:+g} mm across",
                    "x_mm": round(centre_mm[0] + along_mm * along[0] + offset * across[0], 12),
                    "y_mm": round(centre_mm[1] + along_mm * along[1] + offset * across[1], 12),
                }
            )
    return probes


def spider_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``spider`` settings, checked; SystemExit if they cannot be used."""
    plan = dict(settings["spider"])
    if not isinstance(plan.get("surface"), int) or plan["surface"] < 1:
        raise SystemExit("spider: 'surface' must be the number of the spider's surface")
    plan.setdefault("pupil_grid_steps", DEFAULT_GRID_STEPS)
    for probe in plan.get("probes", []):
        if not {"label", "x_mm", "y_mm"} <= set(probe):
            raise SystemExit(f"spider: a probe needs label, x_mm and y_mm: {probe}")
    return plan


def stopped_by_surface(rays: list[dict[str, Any]]) -> dict[str, int]:
    """How many rays each surface stopped (``vignetteCode``), and how many had an error."""
    counts: dict[str, int] = {}
    for ray in rays:
        if ray["ErrorCode"]:
            key = "error"
        elif ray["vignetteCode"]:
            key = str(int(ray["vignetteCode"]))
        else:
            continue
        counts[key] = counts.get(key, 0) + 1
    return counts


# --------------------------------------------------------------------------------------------
# The step (Zemax). NOT YET RUN: see the module docstring.
# --------------------------------------------------------------------------------------------


def do_spider(run: Any, plan: dict[str, Any]) -> None:
    """Write ``spider/`` for the design Zemax has loaded (see the module docstring); ``run`` is
    ``make_zemax_reference.Run``. The light through and the probes are steps of their own."""
    LOG.info("==== %s", SPIDER_FOLDER)
    record: dict[str, Any] = {
        "surface": plan["surface"],
        "wavelength_number": run.wavelength,
        "failed": [],
    }
    diameter_mm = run.attempt("spider entrance pupil diameter", lambda: run.operand("EPDI"))
    if not diameter_mm:
        record["failed"].append("spider entrance pupil diameter")
        run.write_json(f"{SPIDER_FOLDER}/spider_run.json", record)
        return
    record["entrance_pupil_radius_mm"] = diameter_mm / 2
    for step, function in (
        ("spider light through", lambda: trace_light_through(run, plan)),
        ("spider probes", lambda: trace_probes(run, plan, diameter_mm / 2)),
    ):
        before = len(run.failed)
        run.attempt(step, function)
        if len(run.failed) > before:
            record["failed"].append(step)
    run.write_json(f"{SPIDER_FOLDER}/spider_run.json", record)


def trace_light_through(run: Any, plan: dict[str, Any]) -> None:
    """The on-axis beam as a fine grid, traced to the image in chunks: ``light_through.json``."""
    from evaluation_tools.from_zemax.zemax_rays import trace_pupil

    px, py = pupil_grid(plan["pupil_grid_steps"])
    through, stopped = 0, {}
    for start in range(0, len(px), CHUNK):
        chunk = (px[start : start + CHUNK], py[start : start + CHUNK])
        rays = trace_pupil(run, 0.0, 0.0, "Image", pupil=chunk, opd_mode="None")
        through += sum(1 for ray in rays if not ray["ErrorCode"] and not ray["vignetteCode"])
        for key, count in stopped_by_surface(rays).items():
            stopped[key] = stopped.get(key, 0) + count
        LOG.info("  spider: %d of %d rays traced", start + len(chunk[0]), len(px))
    run.write_json(
        f"{SPIDER_FOLDER}/light_through.json",
        {
            "pupil_grid_steps": plan["pupil_grid_steps"],
            "grid_turn_rad": GRID_TURN_RAD,
            "grid_shift": GRID_SHIFT,
            "rays": len(px),
            "through": through,
            "fraction_through": through / len(px),
            "stopped_by_surface": stopped,
        },
    )


def trace_probes(run: Any, plan: dict[str, Any], radius_mm: float) -> None:
    """Each probe aimed at its point on the spider's surface: where it crossed that surface, and
    whether it reached the image (``probe_rays.csv``)."""
    from evaluation_tools.from_zemax.zemax_rays import trace_pupil

    probes = plan.get("probes", [])
    if not probes:
        return
    pupil = ([p["x_mm"] / radius_mm for p in probes], [p["y_mm"] / radius_mm for p in probes])
    at_spider = trace_pupil(run, 0.0, 0.0, plan["surface"], pupil=pupil)
    at_image = trace_pupil(run, 0.0, 0.0, "Image", pupil=pupil, opd_mode="None")
    rows = []
    for probe, px, py, crossing, image in zip(probes, *pupil, at_spider, at_image):
        rows.append(
            {
                "label": probe["label"],
                "x_aimed_mm": probe["x_mm"],
                "y_aimed_mm": probe["y_mm"],
                "px": px,
                "py": py,
                "x_at_spider_mm": crossing["X"],
                "y_at_spider_mm": crossing["Y"],
                "ErrorCode": image["ErrorCode"],
                "vignetteCode": image["vignetteCode"],
            }
        )
    run.write_csv(f"{SPIDER_FOLDER}/probe_rays.csv", rows)
