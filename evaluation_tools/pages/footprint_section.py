"""The footprint diagram rows and figures of a design made in RayCrafter (raycrafter #238).

RayCrafter's ``Bench.footprint_diagram`` against Zemax's Footprint Diagram at the surfaces a
design's settings name (``from_raycrafter/footprint_comparison.py`` does the comparing). Each
surface has three rows: the ray limits, the largest radius, and the rim rays one by one. Until
Zemax has been run with the footprint settings each surface has one row that says so, with no
verdict.
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import failed, not_given, row
from evaluation_tools.pages.zemax_run_page import figure_html

LIMIT_KEYS = ("x_min_mm", "x_max_mm", "y_min_mm", "y_max_mm")
LIMIT_NAMES = ("x min", "x max", "y min", "y max")


def title(entry: dict[str, Any]) -> str:
    """How a surface is named in a row: ``Footprint at surface 18 (SMOD objective)``."""
    return f"Footprint at surface {entry['surface']} ({entry['label']})"


def footprint_rows(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The verdict rows of every surface in ``results["footprints"]``."""
    rows: list[dict[str, Any]] = []
    for entry in entries:
        rows += surface_rows(entry)
    return rows


def surface_rows(entry: dict[str, Any]) -> list[dict[str, Any]]:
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
                f"RayCrafter {mine['max_radius_mm']:.4f} mm, Zemax {radius:.4f} mm ({source})",
            )
        )
    rim = entry.get("rim_rays")
    if rim is not None:
        rows.append(rim_row(name, rim))
    return rows


def rim_row(name: str, rim: dict[str, Any]) -> dict[str, Any]:
    """The rim rays of every field against their RayCrafter twins: a verdict row if they pair,
    else a failing one that gives how many rays each program gets to the surface."""
    counts = "; ".join(
        f"field {each['field']}: RayCrafter {each['raycrafter']}, Zemax {each['zemax']}"
        for each in rim["rim_rays_reaching"]
    )
    if "worst_difference_mm" in rim and all(
        each["raycrafter"] == each["zemax"] for each in rim["rim_rays_reaching"]
    ):
        return row(
            f"{name}: rim rays, one by one",
            rim["worst_difference_mm"],
            tolerances.RAY_POSITION,
            "The same pupil points round the rim of each field's pupil in both programs; "
            f"{rim['rays_paired']} rays paired",
        )
    return failed(
        f"{name}: rim rays, one by one",
        "not paired",
        f"The programs do not get the same rim rays to the surface ({counts})",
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
