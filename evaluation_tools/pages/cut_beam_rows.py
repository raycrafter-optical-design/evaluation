"""The verdict rows of a stopped-down design (``from_raycrafter/cut_beam.py``)."""

from __future__ import annotations

from evaluation_tools.differences import worst_absolute, worst_relative_percent
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.zemax_run import row


def cut_beam_rows(cut: dict) -> list[dict]:
    """Size of the light, and the solve that RayCrafter ran again."""
    pattern = "its spot pattern" if cut["solve"] == "none" else "a pattern fitted to the opening"
    rays = (
        f"Zemax: {cut['zemax_rays_through']} of {cut['zemax_rays_traced']} rays get through. "
        f"RayCrafter: {cut['raycrafter_rays_through']} rays of {pattern}"
    )

    def relative(label: str, key: str) -> dict:
        pair = cut[key]
        return row(
            label,
            worst_relative_percent([pair["raycrafter"]], [pair["zemax"]]),
            tolerances.CUT_BEAM_SIZE,
            f"Zemax {pair['zemax']:.5g}, RayCrafter {pair['raycrafter']:.5g}. {rays}",
        )

    def absolute(label: str, key: str, tolerance: tolerances.Tolerance, note: str) -> dict:
        pair = cut[key]
        return row(
            label,
            worst_absolute([pair["raycrafter"]], [pair["zemax"]]),
            tolerance,
            f"Zemax {pair['zemax']:.7g}, RayCrafter {pair['raycrafter']:.7g}. {note}",
        )

    rows = [
        light_share_row(cut["light_share"]),
        relative("Radius of the light at the image", "radius_mm"),
    ]
    if cut["solve"] == "none":
        # An afocal design has no RMS spot radius.
        if "rms_spot_mm" in cut:
            rows.append(relative("RMS spot radius", "rms_spot_mm"))
        rows.append(relative("Divergence behind the lens", "divergence_urad"))
        return entrance_rows(cut["entrance"]) + rows
    if cut["solve"] == "autofocus":
        rows += [
            relative("RMS spot radius", "rms_spot_mm"),
            relative("Divergence behind the lens", "divergence_urad"),
            absolute(
                "Autofocus: where the image plane goes",
                "best_focus_z_mm",
                tolerances.BEST_FOCUS,
                "Zemax: where the RMS spot of its rays is smallest",
            ),
        ]
        return rows
    rows += [
        absolute(
            "Divergence at the gap RayCrafter's Collimate found",
            "divergence_urad",
            tolerances.COLLIMATED_DIVERGENCE,
            "The exported file is saved at that gap, so Zemax's rays must leave it collimated",
        ),
        absolute(
            "Collimate, run again: the gap",
            "collimating_gap_mm",
            tolerances.BEST_FOCUS,
            "Against the gap in the file that Zemax traced",
        ),
    ]
    return rows


def light_share_row(share: dict) -> dict:
    """RayCrafter's vignetting share against the range Zemax's rings of rays allow."""
    bounds, ours = share["zemax_share"], share["raycrafter_vignetting_share"]
    return row(
        "Share of the pupil's rays that get through the apertures",
        100 * max(bounds["low"] - ours, ours - bounds["high"], 0.0),
        tolerances.PUPIL_SHARE_OUTSIDE_BOUNDS,
        f"RayCrafter's vignetting analysis {100 * ours:.2f} %; Zemax's rays allow "
        f"{100 * bounds['low']:.2f} to {100 * bounds['high']:.2f} %",
    )


def entrance_rows(entrance: dict) -> list[dict]:
    """The width of the entrance beam that gets through; the f-numbers are recorded only."""
    low, high = entrance["zemax_diameter_between_mm"]
    ours = entrance["raycrafter_diameter_mm"]
    numbers = entrance["f_numbers"]
    recorded = (
        f"RayCrafter f/{numbers['raycrafter']:.3f}, of the light that gets through. Zemax: image "
        f"space f/{numbers['zemax_image_space']:.3f}, working f/{numbers['zemax_working']:.3f}, "
        f"both of the whole {entrance['beam_diameter_mm']:.4g} mm beam: it ignores apertures"
    )
    if "zemax_image_space_float_by_stop" in numbers:
        recorded += (
            f". With Float By Stop Size: image space f/"
            f"{numbers['zemax_image_space_float_by_stop']:.3f}, working f/"
            f"{numbers['zemax_working_float_by_stop']:.3f}"
        )
    return [
        row(
            "Diameter of the entrance beam that gets through",
            max(low - ours, ours - high, 0.0),
            tolerances.RAY_POSITION,
            f"Zemax: between {low:.4g} and {high:.4g} mm (its rings of rays); RayCrafter "
            f"{ours:.5g} mm. The difference is how far RayCrafter's lies outside",
        ),
        {
            "label": "f-number (recorded, not scored: raycrafter #5)",
            "difference": "none",
            "tolerance": "",
            "note": recorded,
            "result": None,
        },
    ]
