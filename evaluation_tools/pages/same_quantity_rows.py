"""The rows of a design made in Zemax that score a tool on a quantity the other tool already had
(evaluation #225, WP5); the numbers are ``from_zemax/same_quantities.py``'s.

Each row is scored as the other tool's row of that quantity is, with the same scale S, so that
one difference counts the same in both columns:

* **Optiland**: the chief ray at the image and the tangential ray fan (``RAY_POSITION``), and the
  RMS spot against focus at the fields where Zemax stops no ray (``RMS_SPOT_THROUGH_FOCUS``, as
  ``rows.through_focus_row``).
* **RayCrafter**: the Zernike terms (``pages/zernike_section``, ``ZERNIKE``); the Seidel sums
  (``SEIDEL``, as Optiland's row, by value with Zemax's signs); the index of each glass
  (``GLASS_INDEX``); the OPD of every ray Zemax traced, the worst ray (``OPD_PER_RAY``, as
  Optiland's row); and the RMS spot of Zemax's rays (``RMS_SPOT``, as Optiland's).

A quantity a tool still lacks is said in the side-by-side table (``side_by_side.UNSCORED``).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from evaluation_tools.differences import largest, worst_absolute
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.definitions import ZERNIKE_AFOCAL_LABEL
from evaluation_tools.pages.raycrafter_rows import glass_rows
from evaluation_tools.pages.rows import (
    DEFINITION,
    failed,
    not_given,
    number,
    row,
    share_row,
    spot_row,
    with_detail,
)
from evaluation_tools.pages.seidel_section import SUMS, seidel_rows
from evaluation_tools.pages.zemax_run_cases import seidel_refusal_row
from evaluation_tools.pages.zernike_section import largest_zemax_term, zernike_rows

SAME_QUANTITIES = "same_quantities"
ZERNIKE_AFOCAL = "zernike_afocal"  # the same terms against Zemax's afocal run (#5)
CHIEF_RAY = "Chief ray at the image, every field"
RAY_FAN = "Ray fan (tangential), every field"
THROUGH_FOCUS = "RMS spot against focus, every field"
OPD = "OPD of every ray"
SPOT_OF_ZEMAX_RAYS = "RMS spot of the same rays"
GLASS = "Refractive index of each glass"
# Seidel's S2 to S5 grow as the field to the 1st, 2nd, 2nd and 3rd power, S1 not at all.
SEIDEL_FIELD_POWERS = np.array([0, 1, 2, 2, 3])


# ------------------------------------------------------------------------------ Optiland ---
def optiland_rows(field_systems: list[dict], existing: list[dict]) -> list[dict]:
    """Optiland's rows of the quantities RayCrafter's comparison already scored: none for a
    quantity Optiland already has a row of (``existing``), as its through focus on a few
    designs."""
    found = [system[SAME_QUANTITIES] for system in field_systems if SAME_QUANTITIES in system]
    fields = [field for system in found for field in system["fields"]]
    if not fields:
        return []
    rows = [chief_ray_row(fields)]
    fans = [field["ray_fan"] for field in fields if field.get("ray_fan")]
    if fans:
        rows.append(
            row(
                RAY_FAN,
                largest_present(fan["worst_difference_mm"] for fan in fans),
                tolerances.RAY_POSITION,
                "At Zemax's own pupil points. Fields where no ray gets through are left out",
            )
        )
    curves = [field["through_focus"] for field in fields if "through_focus" in field]
    has_focus = any(entry["label"].startswith("RMS spot through focus") for entry in existing)
    if curves and not has_focus:
        rows.append(focus_row(curves, every=len(curves) == len(fields)))
    return rows


def largest_present(values: Any) -> float:
    """The largest of the values that are not None; NaN if none is."""
    present = [value for value in values if value is not None]
    return largest(present) if present else float("nan")


def chief_ray_row(fields: list[dict]) -> dict:
    """The chief ray's height at the image, every field, as RayCrafter's row: a field where
    both programs block it is left out, one where only one does fails the row."""
    chiefs = [field["chief_ray"] for field in fields]
    both = [c for c in chiefs if c["optiland_blocked"] and c["zemax_blocked"]]
    one = [c for c in chiefs if c["optiland_blocked"] != c["zemax_blocked"]]
    kept = [c for c in chiefs if not (c["optiland_blocked"] or c["zemax_blocked"])]
    note = "Its height at the image, against Zemax's (fields.csv)"
    if both:
        note += f". Both programs block it at {len(both)} field(s); left out"
    verdict = row(
        CHIEF_RAY,
        worst_absolute([c["optiland_mm"] for c in kept], [c["zemax_mm"] for c in kept]),
        tolerances.RAY_POSITION,
        note,
    )
    if one:
        verdict["result"] = "fail"
        verdict["note"] += f". Only one program blocks it at {len(one)} field(s): a failure"
    return verdict


def focus_row(curves: list[dict], every: bool) -> dict:
    """RMS spot against focus at Zemax's own offsets, as ``rows.through_focus_row``: the largest
    difference as a percentage of the largest spot of Zemax's curve."""
    label = THROUGH_FOCUS if every else "RMS spot against focus, fields with no ray stopped"
    return row(
        label,
        largest(
            100
            * worst_absolute(curve["optiland_mm"], curve["zemax_mm"])
            / np.nanmax(curve["zemax_mm"])
            for curve in curves
        ),
        tolerances.RMS_SPOT_THROUGH_FOCUS,
        "Every ray counted, as in Zemax's RMS operand, at its own focus offsets",
    )


# ---------------------------------------------------------------------------- RayCrafter ---
def nearer_a_plane(from_sphere: dict, from_plane: dict) -> bool:
    """Whether Zemax's own wavefront at a field is nearer a plane than the sphere on the image: its
    largest Zernike term is smaller in its run with "Afocal Image Space" ticked.

    That it leaves collimated is otherwise RayCrafter's word alone. If RayCrafter took a plane for
    light that comes to a focus, its terms would match that run of Zemax's all the same, and the
    row on the file as written, a true failure, would be set aside.
    """
    return largest_zemax_term(from_plane) < largest_zemax_term(from_sphere)


def raycrafter_rows(sweep: dict) -> list[dict]:
    """RayCrafter's rows of the quantities Optiland's comparison already scored, on one system."""
    found = sweep.get(SAME_QUANTITIES)
    if not found:
        return []
    rows = zernike_rows(found["zernike"])
    # Only where it covers every field, as it explains the whole row above (``definitions``, #5)
    afocal = found.get(ZERNIKE_AFOCAL, [])
    if (
        afocal
        and len(afocal) == len(found["zernike"])
        and all(map(nearer_a_plane, found["zernike"], afocal))
    ):
        rows += zernike_rows(afocal, ZERNIKE_AFOCAL_LABEL)
    if "seidel" in found:
        rows += seidel_sums_rows(found["seidel"])
    glasses = found["glasses"]
    if not glasses["paired"]:
        rows.append(not_given(GLASS, glasses["pairing"]))
    else:
        rows += glass_rows(glasses["glasses"])
    with_opd = [field for field in found["fields"] if "opd_worst_difference_waves" in field]
    if with_opd:
        compared = sum(field["opd_rays_compared"] for field in with_opd)
        traced = sum(field["opd_rays_zemax"] for field in with_opd)
        rows.append(
            share_row(
                OPD,
                [field["opd_worst_difference_waves"] for field in with_opd],
                [field["zemax_opd_rms_waves"] for field in with_opd],
                tolerances.OPD_PER_RAY,
                "Zemax's RMS OPD at the field",
                f"The worst of {compared} of Zemax's {traced} rays that get through, every "
                "field, as Optiland's row",
            )
        )
    spots = [field for field in found["fields"] if "rms_spot_same_rays_zemax_mm" in field]
    if spots:
        rows.append(
            spot_row(
                SPOT_OF_ZEMAX_RAYS,
                [field["rms_spot_same_rays_raycrafter_mm"] for field in spots],
                [field["rms_spot_same_rays_zemax_mm"] for field in spots],
                "RayCrafter's rays at Zemax's pupil points and Zemax's rays that get through, "
                "every one counted alike",
                skip_missing=True,
            )
        )
    return rows


def seidel_sums_rows(entry: dict) -> list[dict]:
    """The Seidel sums S1 to S5, the quantity Optiland's row scores; set aside as a different
    definition where Zemax's field of an image height is the whole difference
    (``field_scaled``)."""
    if "declined" in entry:  # as on a black box: no verdict where Zemax warns its table
        refusal = seidel_refusal_row(entry["declined"], entry.get("zemax_warning"))
        return [refusal | {"label": SUMS}]
    sums = [found for found in seidel_rows(entry) if found["label"] == SUMS]
    if not sums:
        return [failed(SUMS, "none", "RayCrafter gives no Seidel sums")]
    if sums[0]["result"] != "fail":
        return sums
    ours, theirs = entry["totals"]["raycrafter_mm"], entry["totals"]["zemax_mm"]
    scale = field_scaled(ours, theirs)
    if scale is not None:
        why = (
            "A different definition: Zemax takes the field of an image height from the "
            "paraxial chief ray, RayCrafter from its real chief ray, which reaches that "
            f"height. The two fields differ by {number(100 * (scale - 1))} %, and S2 to S5 "
            "by its 1st, 2nd, 2nd and 3rd powers, to within S"
        )
    elif only_axis(ours, theirs):
        why = (
            "A different definition: Zemax's largest field is the axis, so its S2 to S5 are "
            f"0; RayCrafter takes a field of {entry.get('raycrafter_full_field', '?')} for "
            "them. S1, which needs no field, agrees within S"
        )
    else:
        return sums
    return [sums[0] | {"result": DEFINITION, "note": with_detail(why, sums[0]["note"])}]


def only_axis(ours: list[float], theirs: list[float]) -> bool:
    """Whether Zemax's sums have no field terms (S2 to S5 all 0: its only field is the axis)
    and S1 agrees within S."""
    limit = tolerances.scale_of(tolerances.SEIDEL)
    return all(value == 0 for value in theirs[1:]) and abs(ours[0] - theirs[0]) <= limit


def field_scaled(ours: list[float], theirs: list[float]) -> float | None:
    """The ratio of RayCrafter's field to Zemax's that explains every difference of the Seidel
    sums (S1 equal, S2 to S5 by its powers, each within S), or None if none does."""
    ours_array, theirs_array = np.asarray(ours, dtype=float), np.asarray(theirs, dtype=float)
    if abs(theirs_array[4]) <= tolerances.scale_of(tolerances.SEIDEL):
        return None
    scale = float(np.cbrt(ours_array[4] / theirs_array[4]))
    expected = theirs_array * scale**SEIDEL_FIELD_POWERS
    if np.max(np.abs(ours_array - expected)) > tolerances.scale_of(tolerances.SEIDEL):
        return None
    return scale
