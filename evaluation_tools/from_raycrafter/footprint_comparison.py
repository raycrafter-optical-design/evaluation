"""RayCrafter's footprint diagram against Zemax's (raycrafter #238), for designs made in RayCrafter.

A design's ``zemax_analyses.json`` names the surfaces to look at (``"footprint"``: for each, the
Zemax surface number ``surface``, a ``label``, and the RayCrafter element and face it is,
``raycrafter: {"element": <index in the project>, "surface": <face, from 0 at the front>}``).
``make_zemax_reference.py`` writes Zemax's Footprint Diagram text and its rim rays for each
(``from_zemax/zemax_footprint.py``). Here ``Bench.footprint_diagram`` gives RayCrafter's, and the two
are compared:

* the ray limits and the largest radius (Zemax's printed numbers, or, where the run has no text of
  the analysis or an aperture stops light, the same worked out from the rim rays of both programs);
* each rim ray against its RayCrafter twin (the same pupil points).

**Where an aperture stops some of the light** the two diagrams print the limits of different rays.
RayCrafter's are of every ray that arrives at the surface, those outside its clear aperture
included. Zemax's leave out each ray that is stopped anywhere in the system, before the surface, at
it or after it: traced finely, the rays that reach the image give all of its printed numbers, to
the spacing of the rays, at the eight surfaces of six designs where this matters (2026-12-26).
So the same rays are compared: those that get through the surface, one by one in both programs, and
it fails if one program lets through a ray that the other stops. What each prints is kept in
``as_printed``, and shown without a verdict.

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
    ring RayCrafter closes), in the same order, and both leave out the rays lost before the surface.
    So where the counts are equal, ray ``i`` is ray ``i``; a ray lost at another place of the rim
    would show as a difference of the size of the rays' spacing. A field's rays are paired if both
    programs let the same ones through the surface: all that arrive at it, or, where the counts of
    those differ, the ones that get through (each other ray is then lost in both programs: one
    stops it at the surface, the other before it, or finds no ray to aim at its pupil point).

    Returns
    -------
    dict
        ``worst_difference_mm`` over the paired rays (absent if a field does not pair),
        ``rays_paired``, and per field ``rim_rays_reaching``: how many arrive (``raycrafter``,
        ``zemax``) and how many get through the surface (``raycrafter_through``,
        ``zemax_through``).
    """
    worst, paired, counts, all_pair = [], 0, [], True
    by_field = {footprint.field_index + 1: footprint for footprint in ours.footprints}
    for field in sorted(set(by_field) | set(theirs)):
        if field not in by_field or field not in theirs:  # one program has no light there at all
            through = int(zemax.passes_surface(theirs[field]).sum()) if field in theirs else 0
            inside = by_field[field].inside if field in by_field else np.array([])
            all_pair = all_pair and through == 0 and not np.any(inside)
            continue
        footprint, rays = by_field[field], theirs[field]
        reaching, passing = zemax.reaches_surface(rays, surface), zemax.passes_surface(rays)
        rim_x, rim_y = footprint.x[footprint.on_rim], footprint.y[footprint.on_rim]
        inside = np.asarray(footprint.inside)[footprint.on_rim]
        counts.append(
            {
                "field": field,
                "raycrafter": int(rim_x.size),
                "zemax": int(reaching.sum()),
                "raycrafter_through": int(inside.sum()),
                "zemax_through": int(passing.sum()),
            }
        )
        if rim_x.size == reaching.sum():
            same = np.array_equal(inside, passing[reaching])
            chosen, there = np.full(rim_x.size, True), reaching
        else:
            same = inside.sum() == passing.sum()
            chosen, there = inside, passing
        if not same:
            all_pair = False
            continue
        apart = np.hypot(rim_x[chosen] - rays["X"][there], rim_y[chosen] - rays["Y"][there])
        if apart.size:
            worst.append(apart.max())
        paired += int(apart.size)
    result: dict[str, Any] = {"rays_paired": paired, "rim_rays_reaching": counts}
    if worst and all_pair:
        result["worst_difference_mm"] = float(np.max(worst))
    return result


def light_is_stopped(ours: Any, rim: dict[int, dict[str, np.ndarray]]) -> bool:
    """Whether, in either program, a rim ray is lost at the surface or before it."""
    lost = any(not zemax.passes_surface(rays).all() for rays in rim.values())
    return lost or (ours is not None and cuts_light(ours))


def cuts_light(ours: Any) -> bool:
    """Whether some of RayCrafter's rim rays arrive at the surface outside its clear aperture."""
    return any(
        not np.asarray(footprint.inside)[footprint.on_rim].all() for footprint in ours.footprints
    )


def compare_surface(design_dir: Path, bench: Bench, entry: dict[str, Any]) -> dict[str, Any]:
    """One surface: RayCrafter's numbers, Zemax's where the run has them, and their differences.

    Zemax's numbers are those its Footprint Diagram prints, unless some rim ray is stopped at the
    surface or before it: the two programs then print the limits of different rays (see the top of
    this file), so both sides are the rim rays that get through the surface, and the printed
    numbers are kept beside them (``as_printed``, where RayCrafter's count rays that this surface
    stops). With no Footprint text they are the rim rays' as well.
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
    rim_numbers = zemax.footprint_rim_extent(theirs_rim) if theirs_rim else {}
    printed = zemax.footprint_text_numbers(text_path) if text_path.exists() else {}
    other_surface = printed.get("surface", surface) != surface
    stopped = bool(theirs_rim) and light_is_stopped(ours, theirs_rim)
    if printed and not other_surface and not stopped:
        result["zemax"], result["zemax_source"] = printed, "the Footprint Diagram's printed numbers"
        compared_with = ours_numbers
    else:
        result["zemax"] = rim_numbers
        compared_with = rim_extent_of(ours)
        if other_surface:
            why = (
                f" (Zemax's Footprint Diagram text is of surface {printed['surface']}, "
                f"not {surface})"
            )
        elif printed:
            why = ", as an aperture stops others"
        else:
            why = ", as there is no Footprint Diagram text"
        result["zemax_source"] = "its rim rays that get through the surface" + why
        if printed and not other_surface and ours is not None and cuts_light(ours):
            result["as_printed"] = {
                "raycrafter": {key: ours_numbers[key] for key in LIMITS},
                "zemax": {key: printed[key] for key in LIMITS if key in printed},
            }
    if printed:
        result["zemax_printed"] = printed
    if ours is None:
        return result
    if not result["zemax"] or not compared_with:  # one program lets none of its rim rays through
        return result | {"none_through": "RayCrafter" if result["zemax"] else "Zemax"}
    result["raycrafter_compared"] = {key: compared_with[key] for key in LIMITS}
    result["differences_mm"] = {
        key: compared_with[key] - result["zemax"][key] for key in LIMITS if key in result["zemax"]
    }
    if theirs_rim:
        result["rim_rays"] = rim_pairs(ours, theirs_rim, surface)
    return result


def rim_extent_of(ours: Any) -> dict[str, float]:
    """RayCrafter's ray limits and largest radius from its rim rays that get through the surface,
    as ``zemax_reference.footprint_rim_extent`` gives Zemax's. Empty if none do."""
    if ours is None:
        return {}
    through = [footprint.on_rim & np.asarray(footprint.inside) for footprint in ours.footprints]
    x = np.concatenate([each.x[kept] for each, kept in zip(ours.footprints, through)])
    y = np.concatenate([each.y[kept] for each, kept in zip(ours.footprints, through)])
    if not x.size:
        return {}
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
