"""RayCrafter's footprint diagram against Zemax's (raycrafter #238), for designs made in RayCrafter.

A design's ``zemax_analyses.json`` names the surfaces to look at (``"footprint"``: for each, the
Zemax surface number ``surface``, a ``label``, and the RayCrafter element and face it is,
``raycrafter: {"element": <index in the project>, "surface": <face, from 0 at the front>}``).
``make_zemax_reference.py`` writes Zemax's Footprint Diagram text and its rim rays for each
(``from_zemax/zemax_footprint.py``). Here ``Bench.footprint_diagram`` gives RayCrafter's, and the two
are compared:

* the ray limits and the largest radius (Zemax's printed numbers, or, where the run has no text of
  the analysis, the same worked out from the rim rays it traced);
* each rim ray against its RayCrafter twin (the same pupil points), where both programs get every
  rim ray to the surface.

Until Zemax has been run with the footprint settings the entry says "no Zemax run yet".
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench

from evaluation_tools.designs import load_json
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_settings import SETTINGS_FILE

NO_RUN = "no Zemax run yet"
LIMITS = ("x_min_mm", "x_max_mm", "y_min_mm", "y_max_mm", "max_radius_mm")


def footprint_entries(design_dir: Path) -> list[dict[str, Any]]:
    """The surfaces a design's settings ask Zemax's footprint for; empty if none."""
    return load_json(design_dir / SETTINGS_FILE).get("footprint", [])


def raycrafter_footprint(bench: Bench, entry: dict[str, Any]) -> tuple[dict[str, Any], Any]:
    """RayCrafter's footprint diagram of one entry: its numbers, and the result itself.

    The numbers are ``Bench.footprint_diagram``'s as Zemax prints them; if RayCrafter declines
    (a fold mirror, or no light reaching the surface) they are ``{"declined": reason}`` and the
    result is None.
    """
    target = entry["raycrafter"]
    try:
        result = bench.footprint_diagram(element=target["element"], surface=target["surface"])
    except ValueError as error:
        return {"declined": str(error)}, None
    if result.unavailable_reason:
        return {"declined": result.unavailable_reason}, None
    (x_min, x_max), (y_min, y_max) = result.ray_x_range_mm, result.ray_y_range_mm
    numbers = {
        "label": result.label,
        "x_min_mm": x_min,
        "x_max_mm": x_max,
        "y_min_mm": y_min,
        "y_max_mm": y_max,
        "max_radius_mm": result.max_radius_mm,
        "aperture_diameter_mm": result.aperture_diameter_mm,
        "fraction_inside": result.fraction_inside,
        "fields": [footprint.field_index for footprint in result.footprints],
    }
    return numbers, result


def rim_pairs(ours: Any, theirs: dict[int, dict[str, np.ndarray]], surface: int) -> dict[str, Any]:
    """Each field's rim rays on the surface, RayCrafter's against Zemax's, ray by ray.

    Both programs trace the same pupil points round the rim (``zemax_footprint.rim_pupil``, the
    ring RayCrafter closes), in the same order, so ray ``i`` is ray ``i``. A field is paired only
    if both get every one of its rim rays to the surface; otherwise the counts are given.

    Returns
    -------
    dict
        ``worst_difference_mm`` over the paired rays (absent if no field pairs), ``rays_paired``,
        and per field ``rim_rays_reaching`` (RayCrafter's and Zemax's counts).
    """
    worst, paired, counts = [], 0, []
    for footprint in ours.footprints:
        field = footprint.field_index + 1
        rays = theirs.get(field)
        if rays is None:
            continue
        reaching = zemax.reaches_surface(rays, surface)
        rim_x, rim_y = footprint.x[footprint.on_rim], footprint.y[footprint.on_rim]
        counts.append({"field": field, "raycrafter": int(rim_x.size), "zemax": int(reaching.sum())})
        if rim_x.size == reaching.size and reaching.all():
            worst.append(np.hypot(rim_x - rays["X"], rim_y - rays["Y"]).max())
            paired += int(rim_x.size)
    result: dict[str, Any] = {"rays_paired": paired, "rim_rays_reaching": counts}
    if worst:
        result["worst_difference_mm"] = float(max(worst))
    return result


def stopped_before(rim: dict[int, dict[str, np.ndarray]], surface: int) -> bool:
    """Whether any rim ray is traced without error but stopped before ``surface`` by an aperture."""
    return any(
        bool(((rays["ErrorCode"] == 0) & ~np.isin(rays["vignetteCode"], (0, surface))).any())
        for rays in rim.values()
    )


def compare_surface(design_dir: Path, bench: Bench, entry: dict[str, Any]) -> dict[str, Any]:
    """One surface: RayCrafter's numbers, Zemax's where the run has them, and their differences.

    Zemax's numbers are those its Footprint Diagram prints, unless some rim ray is stopped before
    the surface: RayCrafter does not count rays lost earlier, and the printed text does not say
    whether Zemax does, so the numbers are then those of the rim rays that reach the surface (the
    printed ones are kept beside them, and not scored). With no Footprint text they are the rim
    rays' as well.
    """
    surface = int(entry["surface"])
    folder = zemax.reference_folder(design_dir) / "as_exported"
    text_path = folder / f"footprint_surface_{surface}.txt"
    rim_path = folder / f"footprint_rim_rays_surface_{surface}.csv"
    ours_numbers, ours = raycrafter_footprint(bench, entry)
    result: dict[str, Any] = {
        "surface": surface,
        "label": entry["label"],
        "raycrafter_target": entry["raycrafter"],
        "raycrafter": ours_numbers,
    }
    if not text_path.exists() and not rim_path.exists():
        return result | {"not_run": NO_RUN}
    theirs_rim = zemax.footprint_rim_rays(rim_path) if rim_path.exists() else {}
    rim_numbers = zemax.footprint_rim_extent(theirs_rim, surface) if theirs_rim else {}
    printed = zemax.footprint_text_numbers(text_path) if text_path.exists() else {}
    other_surface = printed.get("surface", surface) != surface
    if printed and not other_surface and not (theirs_rim and stopped_before(theirs_rim, surface)):
        result["zemax"], result["zemax_source"] = printed, "the Footprint Diagram's printed numbers"
        compared_with = ours_numbers
    else:
        result["zemax"] = rim_numbers
        compared_with = rim_extent_of(ours)
        if other_surface:
            why = f" (Zemax's Footprint Diagram text is of surface {printed['surface']}, not {surface})"
        elif printed:
            why = (
                " (some rim rays are stopped before it, and Zemax's printed numbers do not "
                "say whether they count those)"
            )
        else:
            why = " (no Footprint Diagram text)"
        result["zemax_source"] = "its rim rays traced to the surface, the ones that reach it" + why
    if printed:
        result["zemax_printed"] = printed
    if ours is None or not result["zemax"]:
        return result
    result["raycrafter_compared"] = {key: compared_with[key] for key in LIMITS}
    result["differences_mm"] = {
        key: compared_with[key] - result["zemax"][key] for key in LIMITS if key in result["zemax"]
    }
    if theirs_rim:
        result["rim_rays"] = rim_pairs(ours, theirs_rim, surface)
    return result


def rim_extent_of(ours: Any) -> dict[str, float]:
    """RayCrafter's ray limits and largest radius from its rim rays alone, as Zemax's rim rays
    give theirs."""
    if ours is None:
        return {}
    x = np.concatenate([footprint.x[footprint.on_rim] for footprint in ours.footprints])
    y = np.concatenate([footprint.y[footprint.on_rim] for footprint in ours.footprints])
    return {
        "x_min_mm": float(x.min()),
        "x_max_mm": float(x.max()),
        "y_min_mm": float(y.min()),
        "y_max_mm": float(y.max()),
        "max_radius_mm": float(np.hypot(x, y).max()),
    }


def compare_footprints(design_dir: Path, bench: Bench) -> list[dict[str, Any]]:
    """Every surface of the design's settings, compared; empty if it asks for none."""
    return [compare_surface(design_dir, bench, entry) for entry in footprint_entries(design_dir)]


def footprint_figures(
    design_dir: Path, bench: Bench, entries: list[dict[str, Any]]
) -> dict[str, Any]:
    """One figure per surface that has Zemax's rim rays: the outlines of every field's beam on the
    surface, Zemax red and RayCrafter blue, with the surface's clear aperture; ``{name: figure}``.
    """
    import matplotlib.pyplot as plt

    from evaluation_tools.plot_style import RAYCRAFTER_COLOUR, ZEMAX_MARKS

    figures = {}
    for entry in entries:
        surface = int(entry["surface"])
        rim_path = (
            zemax.reference_folder(design_dir)
            / "as_exported"
            / f"footprint_rim_rays_surface_{surface}.csv"
        )
        if not rim_path.exists():
            continue
        _, ours = raycrafter_footprint(bench, entry)
        if ours is None:
            continue
        theirs = zemax.footprint_rim_rays(rim_path)
        figure, axes = plt.subplots(figsize=(5.4, 5.4))
        for footprint in ours.footprints:
            field = footprint.field_index + 1
            rays = theirs.get(field)
            if rays is not None:  # Zemax first, so RayCrafter's outline is drawn over it
                kept = zemax.reaches_surface(rays, surface)
                axes.plot(
                    rays["X"][kept],
                    rays["Y"][kept],
                    **{**ZEMAX_MARKS, "ms": 6, "mew": 0.9},
                    label="Zemax" if field == 1 else None,
                )
            x, y = footprint.x[footprint.on_rim], footprint.y[footprint.on_rim]
            axes.plot(
                x,
                y,
                color=RAYCRAFTER_COLOUR,
                lw=1.0,
                zorder=11,
                label="RayCrafter (outline)" if field == 1 else None,
            )
        if ours.radius_mm:
            angle = np.linspace(0, 2 * np.pi, 361)
            axes.plot(
                ours.radius_mm * np.cos(angle),
                ours.radius_mm * np.sin(angle),
                color="black",
                lw=0.8,
                label=f"clear aperture, diameter {2 * ours.radius_mm:g} mm",
            )
        axes.set_aspect("equal", adjustable="datalim")
        axes.set_xlabel("x (mm)")
        axes.set_ylabel("y (mm)")
        axes.set_title(f"Surface {surface}: {entry['label']}", fontsize=10)
        axes.grid(color="#e5e5e5", lw=0.8)
        axes.legend(fontsize=8, loc="lower center", bbox_to_anchor=(0.5, -0.32), ncol=3)
        figure.tight_layout()
        figures[f"footprint_surface_{surface}"] = figure
    return figures
