"""The rows of a collection optic: the light it collects and the size of its footprints.

What the numbers are, and why a collection optic is scored on them instead of a wavefront, is in
``from_zemax/collection.py`` (evaluation #225, WP3d). The rows are made only where the comparison
has the numbers, which only a design whose ``design.json`` has ``collection`` gets.
"""

from __future__ import annotations

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import DETAIL_MARK, row

SHARE = "Share of the light that gets through"
DETECTOR_FOOTPRINT = "Footprint on the detector, every field"
SURFACE_FOOTPRINTS = "Footprint on the surfaces that matter, fields with no ray stopped"


def detector_footprint_row(fields: list[dict], tool: str) -> dict:
    """The size of the footprint on the detector, a tool's against Zemax's, every field."""
    compared = [field["detector_footprint"] for field in fields if "detector_footprint" in field]
    differences = [
        entry["worst_difference_mm"] for entry in compared if "worst_difference_mm" in entry
    ]
    widest = max(compared, key=lambda entry: entry["zemax"].get("max_radius_mm", 0.0))
    return row(
        DETECTOR_FOOTPRINT,
        max(differences),
        tolerances.RAY_POSITION,
        f"The largest distance from the axis and the x and y widths of the rays that reach the "
        f"image plane, {tool}'s own rays at Zemax's pupil points against Zemax's. Up to "
        f"{widest['zemax']['max_radius_mm']:.3f} mm from the axis in Zemax (at "
        f"{widest['field_deg']:g} deg). A field where no ray gets there is left out",
    )


def optiland_collection_rows(field_systems: list[dict]) -> list[dict]:
    """Optiland's collection and detector footprint rows; none if it is not a collection optic."""
    fields = [field for system in field_systems for field in system["fields"]]
    if not any("detector_footprint" in field for field in fields):
        return []
    shares = [
        share
        for system in field_systems
        for share in system.get("relative_illumination", {}).get("share_through", [])
    ]
    rows = []
    if shares:
        worst = max(shares, key=lambda share: abs(share["optiland"] - share["zemax"]))
        rows.append(
            row(
                SHARE,
                100 * abs(worst["optiland"] - worst["zemax"]),
                tolerances.BLOCKED_RAYS,
                "The share of Zemax's launched rays (a hexapolar pupil) that reach the detector, "
                "the detector's own aperture counted, Optiland's of the same rays against "
                f"Zemax's, every field (at {worst['field_deg']:g} deg: Optiland "
                f"{100 * worst['optiland']:.1f} %, Zemax {100 * worst['zemax']:.1f} %)",
            )
        )
    rows.append(detector_footprint_row(fields, "Optiland"))
    return rows


def raycrafter_collection_rows(sweep: dict) -> list[dict]:
    """RayCrafter's detector footprint and surface footprint rows; none if it is not a
    collection optic. Its collection is the existing "Share of the light that gets through"."""
    if not any("detector_footprint" in field for field in sweep["fields"]):
        return []
    rows = [detector_footprint_row(sweep["fields"], "RayCrafter")]
    surfaces = sweep.get("surface_footprints", [])
    compared = [
        (surface, field)
        for surface in surfaces
        for field in surface["fields"]
        if "difference_percent" in field
    ]
    declined = [
        f"surface {surface['surface']}: {field['declined']}"
        for surface in surfaces
        for field in surface["fields"]
        if "declined" in field
    ]
    if compared:
        surface, field = max(compared, key=lambda pair: pair[1]["difference_percent"])
        names = ", ".join(f"{entry['surface']} ({entry['label']})" for entry in surfaces)
        note = (
            "RayCrafter's largest ray radius (its footprint diagram) against Zemax's "
            "(surfaces.csv), at the fields where Zemax stops no ray; worst on surface "
            f"{surface['surface']}: {field['raycrafter_max_radius_mm']:.6f} against "
            f"{field['zemax_max_radius_mm']:.6f} mm{DETAIL_MARK}Surfaces {names}. Where Zemax "
            "stops rays, its extents also count the stopped ones, so those fields are left out"
        )
        if declined:
            note += ". RayCrafter declines: " + "; ".join(declined)
        rows.append(
            row(
                SURFACE_FOOTPRINTS,
                max(pair[1]["difference_percent"] for pair in compared),
                tolerances.FOOTPRINT_EXTENT,
                note,
            )
        )
    return rows
