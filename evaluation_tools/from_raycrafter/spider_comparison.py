"""RayCrafter's spider vanes against Zemax's spider (``SPID``, raycrafter #393, #418).

For a design whose ``zemax_analyses.json`` has a ``"spider"`` entry; Zemax's side is the
``spider`` step of ``make_zemax_reference.py`` (``from_zemax/zemax_spider.py``). Two checks:

* **Light through on the axis**: the share of the on-axis beam that reaches the image, Zemax's
  count over a fine grid of rays (``spider/light_through.json``) against RayCrafter's
  ``Bench.psf(0).fraction_through``.
* **Single rays across an arm**: rays Zemax traced to points either side of each vane's edge.
  Each is judged by RayCrafter's own rule for its obstruction (``obstructions.blocked``) at the
  point where Zemax says the ray crossed the spider's surface, and Zemax's fate of the ray (its
  vignetting code at the image) must be the same.

Until Zemax has been run with the step, the result holds RayCrafter's number only (``not_run``).
The spider must be in front of every fold mirror: the arms' directions behind a fold (whose axes
Zemax turns with coordinate breaks) are not checked by these designs.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core import obstructions
from raycrafter.core.state import PlacedObstruction

from evaluation_tools.designs import load_json
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_settings import SETTINGS_FILE
from evaluation_tools.from_zemax.zemax_spider import SPIDER_FOLDER


def spider_settings(design_dir: Path) -> dict[str, Any] | None:
    """The design's ``spider`` settings, or None if it has none."""
    path = design_dir / SETTINGS_FILE
    return load_json(path).get(SPIDER_FOLDER) if path.exists() else None


def the_obstruction(bench: Bench) -> PlacedObstruction:
    """The bench's one obstruction with vanes (the designs have one)."""
    found = [
        element
        for element in bench.state().elements
        if isinstance(element, PlacedObstruction) and element.has_vanes
    ]
    if len(found) != 1:
        raise ValueError(f"expected one obstruction with vanes, found {len(found)}")
    return found[0]


def read_probes(path: Path) -> list[dict[str, Any]]:
    """The rows of ``probe_rays.csv``, numbers as floats (an empty cell is NaN)."""
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return [
        {key: value if key == "label" else float(value or "nan") for key, value in row.items()}
        for row in rows
    ]


def judge_probes(obstruction: PlacedObstruction, probes: list[dict[str, Any]]) -> list[dict]:
    """Each probe with RayCrafter's verdict at Zemax's crossing point (the aim where Zemax gave
    none) and Zemax's own: ``raycrafter_blocks``, ``zemax_blocks`` and ``same``."""
    judged = []
    for probe in probes:
        x, y = probe["x_at_spider_mm"], probe["y_at_spider_mm"]
        if not (np.isfinite(x) and np.isfinite(y)):
            x, y = probe["x_aimed_mm"], probe["y_aimed_mm"]
        ours = bool(obstructions.blocked(obstruction, np.array([x]), np.array([y]))[0])
        theirs = bool(probe["ErrorCode"] or probe["vignetteCode"])
        judged.append(
            {
                "label": probe["label"],
                "x_mm": float(x),
                "y_mm": float(y),
                "aim_missed_by_mm": float(
                    np.hypot(x - probe["x_aimed_mm"], y - probe["y_aimed_mm"])
                ),
                "raycrafter_blocks": ours,
                "zemax_blocks": theirs,
                "zemax_vignette_code": probe["vignetteCode"],
                "same": ours == theirs,
            }
        )
    return judged


def compare_spider(design_dir: Path, bench: Bench) -> dict | None:
    """The spider checks of a design, or None if its settings ask for none.

    Returns
    -------
    dict or None
        ``raycrafter_fraction_through``; ``not_run`` until Zemax has written ``spider/``; then
        ``zemax_fraction_through`` (with its ray counts) and ``relative_difference_percent``, and
        ``probes`` (each judged by both, ``judge_probes``) with ``probes_differing``.
    """
    if spider_settings(design_dir) is None:
        return None
    result: dict[str, Any] = {"raycrafter_fraction_through": bench.psf(0).fraction_through}
    folder = zemax.reference_folder(design_dir) / SPIDER_FOLDER
    light = folder / "light_through.json"
    if not light.exists():
        result["not_run"] = "Zemax's spider step has not been run on this design"
        return result
    counted = load_json(light)
    theirs = counted["fraction_through"]
    result["zemax_fraction_through"] = theirs
    result["zemax_rays"] = {key: counted[key] for key in ("rays", "through", "stopped_by_surface")}
    result["relative_difference_percent"] = (
        100 * abs(result["raycrafter_fraction_through"] - theirs) / theirs
    )
    probes = folder / "probe_rays.csv"
    if probes.exists():
        result["probes"] = judge_probes(the_obstruction(bench), read_probes(probes))
        result["probes_differing"] = sum(not probe["same"] for probe in result["probes"])
    return result
