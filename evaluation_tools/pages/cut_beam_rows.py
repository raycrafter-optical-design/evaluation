"""The verdict rows of a stopped-down design (``from_raycrafter/cut_beam.py``)."""

from __future__ import annotations

from evaluation_tools.differences import worst_absolute, worst_relative_percent
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.zemax_run import row


def cut_beam_rows(cut: dict) -> list[dict]:
    """Size of the light, and the solve that RayCrafter ran again."""
    rays = (
        f"Zemax: {cut['zemax_rays_through']} of {cut['zemax_rays_traced']} rays get through. "
        f"RayCrafter: {cut['raycrafter_rays_through']} rays of a pattern fitted to the opening"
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

    rows = [relative("Radius of the light at the image", "radius_mm")]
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
