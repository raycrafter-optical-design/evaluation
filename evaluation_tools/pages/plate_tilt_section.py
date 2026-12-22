"""The rows of a tilted flat plate in a converging beam (raycrafter #425).

``from_raycrafter/plate_tilt_comparison.py`` does the comparing, for the designs whose
``design.json`` asks for it (``"compare_plate_tilt"``). The chief ray and the spot use
``tolerances.PLATE_SHIFT`` and ``PLATE_SPOT``, the Zernike terms ``tolerances.ZERNIKE``.
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.from_raycrafter.plate_tilt_comparison import ZERNIKE_NAMES
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import not_given, row, status_by_value, with_detail

CHIEF_RAY = "Plate: chief ray's landing point (x, y)"
WIDTHS = {
    "rms_radius": "Plate: RMS spot radius",
    "x_width": "Plate: RMS spot x width",
    "y_width": "Plate: RMS spot y width",
}
ZERNIKES = "Plate: Zernike defocus and astigmatism (Z4, Z5, Z6)"


def plate_text(plate: dict[str, Any]) -> str:
    """The plate and its tilt, in words."""
    axis, tilt = ("x", plate["tilt_x_deg"]) if plate["tilt_x_deg"] else ("y", plate["tilt_y_deg"])
    return f"{plate['thickness_mm']:g} mm {plate['material']} plate turned {tilt:g} degrees about {axis}"


def plate_tilt_rows(entry: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The rows of ``results["plate_tilt"]``; none for a design that does not ask for them."""
    if not entry:
        return []
    ours = entry["raycrafter"]
    plate = plate_text(entry["plate"])
    if "not_run" in entry:
        return [
            not_given(
                CHIEF_RAY,
                f"{entry['not_run']}. RayCrafter's numbers for the {plate}: chief ray "
                f"({ours['chief_x_mm']:.6f}, {ours['chief_y_mm']:.6f}) mm, RMS x and y widths "
                f"{1000 * ours['x_width_mm']:.4f} and {1000 * ours['y_width_mm']:.4f} µm.",
            )
        ]
    theirs = entry["zemax"]
    turned = (
        " Zemax's landing point agrees with RayCrafter's with the sign turned: a sign slip."
        if entry["chief_ray_worst_mm"] > tolerances.PLATE_SHIFT.match
        and entry["chief_ray_sign_turned_worst_mm"] <= tolerances.PLATE_SHIFT.match
        else ""
    )
    rows = [
        row(
            CHIEF_RAY,
            entry["chief_ray_worst_mm"],
            tolerances.PLATE_SHIFT,
            with_detail(
                f"The {plate}: the beam's sideways shift. RayCrafter "
                f"({ours['chief_x_mm']:.6f}, {ours['chief_y_mm']:.6f}) mm, Zemax "
                f"({theirs['chief_x_mm']:.6f}, {theirs['chief_y_mm']:.6f}) mm.{turned}",
                f"Zemax's numbers are from {theirs['source']}.",
            ),
        )
    ]
    for key, label in WIDTHS.items():
        rows.append(
            row(
                label,
                entry[f"{key}_percent"],
                tolerances.PLATE_SPOT,
                f"RayCrafter {1000 * ours[f'{key}_mm']:.4f} µm, Zemax "
                f"{1000 * theirs[f'{key}_mm']:.4f} µm, over {ours['rings']} hexapolar rings.",
            )
        )
    # Read back from zemax_comparison.json, the term numbers are text ("4"), not numbers.
    ours_zernike = {int(term): value for term, value in ours["zernike"].items()}
    theirs_zernike = {int(term): value for term, value in theirs["zernike"].items()}
    terms = "; ".join(
        f"{name}: RayCrafter {ours_zernike[term]:.4f}, Zemax {theirs_zernike[term]:.4f}"
        for term, name in ZERNIKE_NAMES.items()
    )
    sign = (
        " They agree with RayCrafter's sign turned: a sign convention."
        if entry["zernike_worst_waves"] > tolerances.ZERNIKE.match
        and entry["zernike_sign_turned_worst_waves"] <= tolerances.ZERNIKE.match
        else ""
    )
    scored = row(
        ZERNIKES,
        entry["zernike_worst_waves"],
        tolerances.ZERNIKE,
        with_detail(
            f"Waves; RayCrafter's are Optiland's fit to the system RayCrafter builds.{sign}",
            terms + ".",
        ),
    )
    # Fails beyond 0.01 waves or 1 % of Zemax's largest term, whichever is larger (#504).
    scored["result"] = status_by_value(
        [entry["zernike_worst_waves"]],
        [max(abs(value) for value in theirs_zernike.values())],
        tolerances.ZERNIKE,
    )
    rows.append(scored)
    return rows
