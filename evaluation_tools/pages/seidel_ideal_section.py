"""The rows of the Seidel coefficients of a design with an ideal lens (raycrafter #232, part 3).

``from_raycrafter/seidel_ideal_comparison.py`` does the comparing, for the designs whose
``design.json`` asks for it (``"compare_seidel_ideal"``). A design it asks for with no ideal lens
(a beam that converges in front of a singlet) has rows of its own names, with no Paraxial rows to
leave out or report. The scored rows use
``tolerances.SEIDEL_IDEAL`` (each term within 1 % or 1e-6 mm, whichever is larger). What Zemax
prints for a Paraxial surface is reported in a row of its own and not scored, but it is named
in the sums, which it changes.
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.from_raycrafter.seidel_ideal_comparison import ALL_TERMS
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import failed, not_given, row, with_detail

SURFACES = "Ideal-lens design: Seidel terms of the real surfaces"
SUMS_REAL = "Ideal-lens design: Seidel sums of the real surfaces (Paraxial rows left out)"
SUMS_ALL = "Ideal-lens design: Seidel sums as printed (Paraxial rows in)"
PARAXIAL = "Ideal-lens design: Zemax's row for the Paraxial surface"
# The rows of a design with no ideal lens.
LENS_SURFACES = "Seidel terms of each lens surface, colour included"
LENS_SUMS = "Seidel sums, colour included"
# Zemax's row of a Paraxial surface that is zero in every term, to its printing.
ZERO_MM = 5e-7


def listed(values: list[float]) -> str:
    """S1 to S5, CL and CT as text, in mm."""
    return ", ".join(f"{term} {value:.7f}" for term, value in zip(ALL_TERMS, values))


def slips_text(slips: list[str]) -> str:
    """The sign slips, as a sentence ("" for none)."""
    if not slips:
        return ""
    return f" Sign slips (a term that matches with its sign turned over): {', '.join(slips)}."


def seidel_ideal_rows(entry: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The rows of ``results["seidel_ideal"]``; none for a design that does not ask for them."""
    if not entry:
        return []
    # Unknown where RayCrafter or Zemax gives no table: the names then stay the ideal lens's.
    ideal_lens = entry.get("ideal_lens", True)
    surfaces_label = SURFACES if ideal_lens else LENS_SURFACES
    sums_label = SUMS_ALL if ideal_lens else LENS_SUMS
    if "declined" in entry:
        return [failed(sums_label, "none", f"RayCrafter gives no Seidel sums: {entry['declined']}")]
    if "not_run" in entry:
        return [not_given(sums_label, entry["not_run"])]
    source = f"Zemax's numbers are from {entry['source']} (S1 to S5 from its waves table)."
    rows = []
    if entry["paired"]:
        details = "; ".join(
            f"{surface['raycrafter_label']} (Zemax surface {surface['zemax_surface']}): "
            f"RayCrafter {listed(surface['raycrafter_mm'])}; Zemax {listed(surface['zemax_mm'])}"
            for surface in entry["surfaces"]
        )
        left_out = entry.get("left_out")
        unpaired = (
            f" Not paired: Zemax's flat surfaces in air ({', '.join(left_out)}), zero in every "
            "term, for which RayCrafter lists no row."
            if left_out
            else ""
        )
        rows.append(
            row(
                surfaces_label,
                entry["worst_surface_in_allowances"],
                tolerances.SEIDEL_IDEAL,
                with_detail(
                    f"{len(entry['surfaces'])} real surfaces, the worst term.",
                    f"{source} {details}{unpaired}",
                ),
            )
        )
        if ideal_lens:  # without one they are the sums as printed
            rows.append(sums_row(SUMS_REAL, entry["sums_real"], source))
    else:
        rows.append(failed(surfaces_label, "not paired", entry["pairing"]))
    if zemax_leaves_out_ideal_lens_terms(entry):
        rows.append(
            not_given(
                SUMS_ALL,
                with_detail(
                    "Not scored: they differ only by RayCrafter's ideal-lens rows, which Zemax "
                    "prints as 0 for a surface type it does not support (row below).",
                    f"RayCrafter {listed(entry['sums_all']['raycrafter_mm'])}. {source} "
                    f"Zemax {listed(entry['sums_all']['zemax_mm'])}.",
                ),
            )
        )
    else:
        rows.append(sums_row(sums_label, entry["sums_all"], source))
    if entry["paired"] and ideal_lens:
        rows.append(paraxial_row(entry))
    return rows


def zemax_leaves_out_ideal_lens_terms(entry: dict[str, Any]) -> bool:
    """True where Zemax prints 0 for every Paraxial surface, warning that the type is not
    supported, while RayCrafter's ideal-lens rows are not 0 (colour in a medium, raycrafter #232),
    and the real surfaces' sums agree: the sums as printed then differ by Zemax's omission."""
    paraxial = entry.get("paraxial") or []
    if not (entry.get("paired") and paraxial and "unsupported" in (entry.get("warning") or "")):
        return False
    zemax_zero = all(max(map(abs, s["zemax_mm"])) <= ZERO_MM for s in paraxial)
    ours_nonzero = any(max(map(abs, s["raycrafter_mm"])) > ZERO_MM for s in paraxial)
    real_agree = entry["sums_real"]["difference_in_allowances"] <= 1.0
    return zemax_zero and ours_nonzero and real_agree


def sums_row(label: str, sums: dict[str, Any], source: str) -> dict[str, Any]:
    """A sums row: both programs' sums and the worst term."""
    return row(
        label,
        sums["difference_in_allowances"],
        tolerances.SEIDEL_IDEAL,
        with_detail(
            f"RayCrafter {listed(sums['raycrafter_mm'])}.{slips_text(sums['sign_slips'])}",
            f"{source} Zemax {listed(sums['zemax_mm'])}.",
        ),
    )


def paraxial_row(entry: dict[str, Any]) -> dict[str, Any]:
    """What Zemax prints for each Paraxial surface, said plainly and not scored."""
    paraxial = entry["paraxial"]
    if not paraxial:
        return not_given(PARAXIAL, "The design has no ideal lens.")
    warning = f" Zemax warns: {entry['warning']}" if entry["warning"] else ""
    nonzero = any(
        max(abs(value) for value in surface["zemax_mm"]) > ZERO_MM for surface in paraxial
    )
    summary = (
        "Zemax gives the Paraxial surface a row that is not zero: RayCrafter's ideal lens has "
        "S1 to S5 of 0, so the sums as printed differ by that row. It is not a failure of "
        "RayCrafter's trace."
        if nonzero
        else "Zemax prints 0 in every term for the Paraxial surface, as RayCrafter does for S1 "
        "to S5."
    )
    if zemax_leaves_out_ideal_lens_terms(entry):
        summary += (
            " RayCrafter's row also has the colour of the media round the lens, which Zemax "
            "leaves out; it matches the traced focus shift (raycrafter test_seidel_ideal_lens)."
        )
    details = "; ".join(
        f"{surface['raycrafter_label']} (Zemax surface {surface['zemax_surface']}): RayCrafter "
        f"{listed(surface['raycrafter_mm'])}; Zemax {listed(surface['zemax_mm'])}"
        for surface in paraxial
    )
    return not_given(PARAXIAL, with_detail(f"{summary}{warning}", details))
