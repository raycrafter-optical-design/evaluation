"""The footprint diagram rows and figures of a design made in RayCrafter (raycrafter #238).

RayCrafter's ``Bench.footprint_diagram`` against Zemax's Footprint Diagram at the surfaces a
design's settings name (``from_raycrafter/footprint_comparison.py`` does the comparing). Each
surface has three rows: the ray limits, the largest radius, and the rim rays one by one; and, where
an aperture stops light, one with the limits each program prints, a different definition. Until
Zemax has been run with the footprint settings each surface has one row that says so, with no
verdict.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from evaluation_tools.differences import largest
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.raycrafter_rows import (
    MIRRORED_PUPIL_NOTE,
    MIRRORED_PUPIL_POSITION_MM,
)
from evaluation_tools.pages.rows import DEFINITION, failed, not_given, row, with_detail
from evaluation_tools.pages.zemax_run_page import figure_html

LIMIT_KEYS = ("x_min_mm", "x_max_mm", "y_min_mm", "y_max_mm")
LIMIT_NAMES = ("x min", "x max", "y min", "y max")
PRINTED_LIMITS = (
    "A different definition: RayCrafter's limits are of every ray that arrives at the surface, "
    "Zemax's leave out each ray that is stopped anywhere in the system. The same rays are compared "
    "in the rows above"
)


def title(entry: dict[str, Any]) -> str:
    """How a surface is named in a row: ``Footprint at surface 18 (SMOD objective)``."""
    return f"Footprint at surface {entry['surface']} ({entry['label']})"


def footprint_rows(
    entries: list[dict[str, Any]], mirrored_pupil: bool = False
) -> list[dict[str, Any]]:
    """The verdict rows of every surface in ``results["footprints"]``.

    ``mirrored_pupil`` says the design's ray-by-ray rows have the signature of raycrafter #325
    (``raycrafter_rows.mirrored_pupil``), which then also names the cause of a rim-ray row that
    differs by the size of the pupil.
    """
    rows: list[dict[str, Any]] = []
    for entry in entries:
        rows += surface_rows(entry, mirrored_pupil)
    return rows


def as_printed_row(entry: dict[str, Any], like_for_like: list[dict[str, Any]]) -> dict[str, Any]:
    """The numbers each program prints, where an aperture stops some of the light: a different
    definition, shown and not scored, if a check shows that the definition is the difference.

    RayCrafter's limits are of every ray that arrives at the surface, Zemax's of the rays that no
    surface stops. So Zemax's must lie within RayCrafter's (but for the sampling of the rim, the
    Partial limit), and the same rays, compared one by one (``like_for_like``: the surface's other
    rows), must all match. Otherwise the row is scored.
    """
    ours, theirs = entry["as_printed"]["raycrafter"], entry["as_printed"]["zemax"]
    percent = 100 / theirs["max_radius_mm"]
    beyond = {  # how far each of RayCrafter's limits lies outside Zemax's
        key: (theirs[key] - ours[key] if key.endswith("min_mm") else ours[key] - theirs[key])
        for key in (*LIMIT_KEYS, "max_radius_mm")
    }
    result = row(
        f"{title(entry)}: the limits each program prints",
        largest([abs(value) * percent for value in beyond.values()]),
        tolerances.FOOTPRINT_EXTENT,
        f"Largest radius {ours['max_radius_mm']:.4f} mm in RayCrafter, "
        f"{theirs['max_radius_mm']:.4f} mm in Zemax. {PRINTED_LIMITS}",
    )
    # numpy's min: a NaN is not within
    within = np.min(list(beyond.values())) * percent >= -tolerances.FOOTPRINT_EXTENT.partial
    if within and all(other["result"] == "match" for other in like_for_like):
        return result | {"result": DEFINITION}
    return result | {
        "note": "Only part of the difference is a different definition: "
        + ("the same rays do not match either. " if within else "Zemax's limits lie outside. ")
        + result["note"]
    }


def surface_rows(entry: dict[str, Any], mirrored_pupil: bool = False) -> list[dict[str, Any]]:
    """The rows of one surface."""
    name = title(entry)
    ours = entry["raycrafter"]
    if "not_run" in entry:
        note = f"{entry['not_run']}: Zemax's Footprint Diagram has not been run on this design"
        if "declined" in ours:
            note += f". RayCrafter declines: {ours['declined']}"
        return [not_given(name, note)]
    if "declined" in ours:
        return [failed(name, "none", f"RayCrafter gives no footprint here: {ours['declined']}")]
    if "none_through" in entry:
        note = f"{entry['none_through']} lets none of its rim rays through this surface"
        return [failed(name, "none", note)]
    rows = []
    theirs = entry.get("zemax")
    if theirs:
        source = entry["zemax_source"]
        radius = theirs["max_radius_mm"]
        differences = entry["differences_mm"]
        mine = entry["raycrafter_compared"]
        limits = [abs(differences[key]) for key in LIMIT_KEYS if key in differences]
        shown = ", ".join(
            f"{label} {mine[key]:.4f} against {theirs[key]:.4f}"
            for label, key in zip(LIMIT_NAMES, LIMIT_KEYS)
            if key in theirs
        )
        note = f"Zemax's numbers are {source}. RayCrafter against Zemax, mm: {shown}"
        rows.append(
            row(
                f"{name}: ray X and Y limits",
                100 * max(limits) / radius if radius else float("nan"),
                tolerances.FOOTPRINT_EXTENT,
                note,
            )
        )
        rows.append(
            row(
                f"{name}: largest radius",
                100 * abs(differences["max_radius_mm"]) / radius if radius else float("nan"),
                tolerances.FOOTPRINT_EXTENT,
                f"RayCrafter {mine['max_radius_mm']:.4f} mm, Zemax {radius:.4f} mm: {source}",
            )
        )
    rim = entry.get("rim_rays")
    if rim is not None:
        rows.append(rim_row(name, rim, mirrored_pupil))
    if "as_printed" in entry:
        rows.append(as_printed_row(entry, rows))
    return rows


def rim_row(name: str, rim: dict[str, Any], mirrored_pupil: bool = False) -> dict[str, Any]:
    """The rim rays of every field against their RayCrafter twins: a verdict row if they pair,
    else a failing one that gives how many rays each program gets through the surface (to it, in a
    result from before those were counted)."""
    fields = rim["rim_rays_reaching"]
    counted = "_through" if all("raycrafter_through" in each for each in fields) else ""
    counts = "; ".join(
        f"field {each['field']}: RayCrafter {each['raycrafter' + counted]}, "
        f"Zemax {each['zemax' + counted]}"
        for each in fields
    )
    if "worst_difference_mm" in rim and all(
        each["raycrafter" + counted] == each["zemax" + counted] for each in fields
    ):
        note = (
            "The same pupil points round the rim of each field's pupil in both programs; "
            f"{rim['rays_paired']} rays paired"
        )
        if counted and any(each["raycrafter"] != each["raycrafter_through"] for each in fields):
            arriving = "; ".join(
                f"field {each['field']}: {each['raycrafter']} and {each['zemax']}"
                for each in fields
            )
            note = with_detail(
                f"{note}. Both let the same rays through this surface and stop all the others",
                f"Through the surface, {counts}. Arriving at it, those it stops itself included, "
                f"RayCrafter and Zemax, {arriving}: a ray that one program stops here, the other "
                "may stop at a surface before, or find no ray to aim at that point of the pupil.",
            )
        if mirrored_pupil and rim["worst_difference_mm"] > MIRRORED_PUPIL_POSITION_MM:
            note += MIRRORED_PUPIL_NOTE
        return row(
            f"{name}: rim rays, one by one",
            rim["worst_difference_mm"],
            tolerances.RAY_POSITION,
            note,
        )
    where = "through" if counted else "to"
    return failed(
        f"{name}: rim rays, one by one",
        "not paired",
        f"The programs do not get the same rim rays {where} the surface ({counts})",
    )


def footprint_figures_html(entries: list[dict[str, Any]], figures: dict[str, str]) -> str:
    """A section with each surface's figure (Zemax red, RayCrafter blue), or "" if none is drawn."""
    shown = [
        figure_html(
            "raycrafter_analysis",
            figures[f"footprint_surface_{entry['surface']}"],
            f"Footprint on surface {entry['surface']} ({entry['label']}): the rays round the rim "
            "of each field's pupil.",
        )
        for entry in entries
        if f"footprint_surface_{entry['surface']}" in figures
    ]
    if not shown:
        return ""
    return (
        '<section id="footprint">\n  <h2>Footprint diagram</h2>\n'
        "  <p>Where each field's beam crosses a surface of the design (Zemax's Footprint Diagram, "
        "RayCrafter's <code>Bench.footprint_diagram</code>): the rays round the rim of each "
        "field's pupil, open red circles for Zemax and filled blue diamonds for RayCrafter, with "
        'the surface\'s clear aperture in black.</p>\n  <div class="pair">\n'
        + "\n".join(shown)
        + "\n  </div>\n</section>\n"
    )
