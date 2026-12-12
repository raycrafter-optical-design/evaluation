"""RayCrafter's rows of the rays at the image, ray by ray, and of RMS spot against focus, for a
design with fields (made in Zemax, or a vendor's black box).

The numbers are ``compare_raycrafter.compare_fields``'s (``raycrafter_rays_focus.py``): each
field's ``rays_by_ray`` and ``through_focus``, and each other wavelength's ``rays_by_ray``. The
same rows, with the same tolerances, as the designs made in RayCrafter have
(``raycrafter_rows.paired_ray_rows``, ``rows.through_focus_row``). A design whose Zemax run saved
no such file has no row.
"""

from __future__ import annotations

from evaluation_tools.differences import largest
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    failed,
    not_given,
    row,
    through_focus_row,
)

RAYS_LABEL = "Rays at the image, ray by ray"


def named(values: list[float], unit: str) -> str:
    """Fields as a list: ``0, 5 and 9 deg``."""
    names = [f"{value:g}" for value in values]
    listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return f"{listed} {unit}"


def ray_by_ray_rows(sweep: dict) -> list[dict]:
    """Position and slope of every ray both programs trace, and a row for the fields where the
    rays cannot be paired. Primary wavelength first, then each other wavelength Zemax saved."""
    unit = sweep.get("field_unit", "deg")
    primary = [field["rays_by_ray"] for field in sweep["fields"] if "rays_by_ray" in field]
    others = [
        (entry["wavelength_um"], entry["rays_by_ray"])
        for entry in sweep.get("other_wavelengths", [])
        if "rays_by_ray" in entry
    ]
    scored = [found for found in primary if found.get("compared")]
    unpaired = [found for found in primary if not found["paired"]]
    rows = []
    if scored:
        every = [
            *scored,
            *(found for _, group in others for found in group if found.get("compared")),
        ]
        counts = f"{sum(found['compared'] for found in scored)} rays at {named([f['field'] for f in scored], unit)}"
        if others:
            counts += "; other wavelengths: " + ", ".join(
                f"{wavelength:g} µm at "
                + (named([f["field"] for f in group if f.get("compared")], unit) or "no field")
                for wavelength, group in others
            )
        rows += [
            row(
                f"{RAYS_LABEL}: position",
                largest(found["position_worst_mm"] for found in every),
                tolerances.RAY_POSITION,
                f"The rays that both programs trace and get through: {counts}",
            ),
            row(
                f"{RAYS_LABEL}: slope",
                largest(found["slope_worst"] for found in every),
                tolerances.RAY_SLOPE,
                "dx/dz and dy/dz",
            ),
        ]
    if unpaired:
        rows.append(
            not_given(
                RAYS_LABEL,
                f"Not compared at {named([found['field'] for found in unpaired], unit)}: an "
                "aperture stops part of the light, so the two pupil patterns do not have the same "
                f"points left.{DETAIL_MARK}Where the rays do pair, they are scored above; the "
                "share of light through is scored in the vignetting rows.",
            )
        )
    return rows


def focus_rows(sweep: dict) -> list[dict]:
    """RMS spot against focus, over the fields where Zemax's operand can be used.

    Where Zemax's apertures stop rays, its RMS operand counts them too, so that field has no
    curve here (``compare_fields``). A field where RayCrafter gives no curve is a Fail.
    """
    entries = [field["through_focus"] for field in sweep["fields"] if "through_focus" in field]
    if not entries:
        return []
    stopped = any("with_apertures" in field for field in sweep["fields"])
    which = "fields with no ray stopped" if stopped else "every field"
    label = f"RMS spot against focus, {which}"
    curves = [entry for entry in entries if "zemax_mm" in entry]
    declined = [entry["declined"] for entry in entries if "declined" in entry]
    rows = [through_focus_row(label, curves)] if curves else []
    if declined:
        rows.append(
            failed("RMS spot against focus: RayCrafter gives no curve", "none", declined[0])
        )
    return rows
