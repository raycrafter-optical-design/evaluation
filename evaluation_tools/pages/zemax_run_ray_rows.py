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
    """Fields as a list: ``0, 5 and 9 deg``; "" for none."""
    names = [f"{value:g}" for value in values]
    if not names:
        return ""
    listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return f"{listed} {unit}"


def where(group: list[tuple[float | None, dict]], unit: str) -> str:
    """The fields of ``(wavelength_um, result)`` pairs, the primary wavelength's first and each
    other wavelength's after it: ``0 and 5 deg; 0.91 µm at 0 deg``."""
    wavelengths = list(dict.fromkeys(wavelength for wavelength, _ in group))
    parts = []
    for wavelength in wavelengths:
        fields = named([found["field"] for w, found in group if w == wavelength], unit)
        parts.append(fields if wavelength is None else f"{wavelength:g} µm at {fields}")
    return "; ".join(parts)


def ray_by_ray_rows(sweep: dict) -> list[dict]:
    """Position and slope of every ray both programs trace, at the primary wavelength and each
    other wavelength Zemax saved, and "Not compared" rows for the fields whose rays cannot be
    paired, with the reason."""
    unit = sweep.get("field_unit", "deg")
    entries: list[tuple[float | None, dict]] = [
        (None, field["rays_by_ray"]) for field in sweep["fields"] if "rays_by_ray" in field
    ]
    for other in sweep.get("other_wavelengths", []):
        entries += [(other["wavelength_um"], found) for found in other.get("rays_by_ray", [])]
    scored = [(w, found) for w, found in entries if found.get("compared")]
    by_aperture = [
        (w, found) for w, found in entries if not found["paired"] and "reason" not in found
    ]
    other_cause = [(w, found) for w, found in entries if not found["paired"] and "reason" in found]
    rows = []
    if scored:
        counts = f"{sum(found['compared'] for _, found in scored)} rays at {where(scored, unit)}"
        rows += [
            row(
                f"{RAYS_LABEL}: position",
                largest(found["position_worst_mm"] for _, found in scored),
                tolerances.RAY_POSITION,
                f"The rays that both programs trace and get through: {counts}",
            ),
            row(
                f"{RAYS_LABEL}: slope",
                largest(found["slope_worst"] for _, found in scored),
                tolerances.RAY_SLOPE,
                "dx/dz and dy/dz",
            ),
        ]
    if by_aperture:
        rows.append(
            not_given(
                RAYS_LABEL,
                f"Not compared at {where(by_aperture, unit)}: an aperture stops part of the light, "
                f"so the two pupil patterns do not have the same points left.{DETAIL_MARK}Where "
                "the rays do pair, they are scored above; the share of light through is scored "
                "in the vignetting rows, or for a lens with its stop inside with the edge of the "
                "light.",
            )
        )
    if other_cause:
        reasons = "; ".join(sorted({found["reason"] for _, found in other_cause}))
        rows.append(
            not_given(
                f"{RAYS_LABEL}, not paired",
                f"Not compared at {where(other_cause, unit)}: {reasons}.",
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
    curves = [entry for entry in entries if entry.get("zemax_mm")]
    declined = [entry["declined"] for entry in entries if "declined" in entry]
    no_overlap = [entry["no_overlap"] for entry in entries if "no_overlap" in entry]
    rows = [through_focus_row(label, curves)] if curves else []
    if no_overlap:
        rows.append(not_given(f"{label}, outside RayCrafter's range", no_overlap[0]))
    if declined:
        rows.append(
            failed("RMS spot against focus: RayCrafter gives no curve", "none", declined[0])
        )
    return rows
