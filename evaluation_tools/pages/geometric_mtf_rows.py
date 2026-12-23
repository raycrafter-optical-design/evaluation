"""The rows of RayCrafter's geometric MTF against Zemax's Geometric MTF (raycrafter #551;
evaluation #225, WP8).

The numbers are ``from_raycrafter/geometric_mtf.py``'s: for each field, the worst difference of
RayCrafter's geometric MTF from Zemax's Geometric MTF (made with "Multiply by diffraction limit",
as RayCrafter's is), or why it is not compared (``not_compared``). A geometric MTF is never scored
against Zemax's FFT or Huygens MTF. Where RayCrafter gives its geometric MTF in place of the
diffraction one, the diffraction MTF row says so (``instead_note``) and leaves that field out.
"""

from __future__ import annotations

from evaluation_tools.from_raycrafter.geometric_mtf import GEOMETRIC_INSTEAD, NOT_COMPARED
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import DETAIL_MARK, fails_outright, not_given, row

GEOMETRIC_LABEL = "Geometric MTF, every field"
NOT_COMPARED_LABEL = "Geometric MTF, fields with no Zemax Geometric MTF to compare with"
# No issue is cited: a note's issue is taken as the cause of a row that does not match
# (``failure_causes``), and raycrafter #551 added the quantity, it is not a cause.
GEOMETRIC_NOTE = (
    "RayCrafter's geometric MTF (from where its rays land, times the diffraction limit) against "
    "Zemax's Geometric MTF with “Multiply by diffraction limit”, at Zemax's own frequencies, as "
    "far as RayCrafter's curve goes"
)


def instead_note(names: list[str]) -> str:
    """The diffraction MTF row's note where RayCrafter gave its geometric MTF at some fields; ""
    for none."""
    if not names:
        return ""
    return (
        f"At {', '.join(names)} RayCrafter gives its geometric MTF in place of the diffraction one "
        "(too aberrated): not compared with Zemax's FFT or Huygens MTF"
    )


def instead_fields(entries: list[tuple[str, dict]]) -> list[str]:
    """The names of the fields whose diffraction MTF entry is RayCrafter's geometric MTF."""
    return [name for name, entry in entries if GEOMETRIC_INSTEAD in entry]


def geometric_mtf_rows(entries: list[tuple[str, dict]]) -> list[dict]:
    """The geometric MTF rows of a design, from ``(field name, entry)`` of every field that has
    one.

    Returns
    -------
    list of dict
        A scored row of the fields compared with Zemax's Geometric MTF (a Fail where RayCrafter
        gives none there, as for any quantity Zemax gives), and a row with no verdict naming the
        fields where RayCrafter gave its geometric MTF and Zemax has none to compare with (for
        instance "Zemax's Geometric MTF not yet run"). Empty where no field has an entry.
    """
    scored = [(name, entry) for name, entry in entries if "tangential" in entry]
    missing = [(name, entry) for name, entry in entries if "none" in entry]
    waiting = [(name, entry) for name, entry in entries if NOT_COMPARED in entry]
    rows = []
    if scored or missing:
        if scored:
            worst_name, worst = max(
                scored, key=lambda pair: max(pair[1]["tangential"], pair[1]["sagittal"])
            )
            by_field = "; ".join(
                f"{name}: {max(entry['tangential'], entry['sagittal']):.3g}"
                for name, entry in scored
            )
            verdict = row(
                GEOMETRIC_LABEL,
                max(worst["tangential"], worst["sagittal"]),
                tolerances.MTF,
                f"{GEOMETRIC_NOTE}. Worst at {worst_name}{DETAIL_MARK}By field: {by_field}",
            )
        else:
            verdict = {"label": GEOMETRIC_LABEL, "difference": "none", "tolerance": ""}
        if missing:
            names = ", ".join(name for name, _ in missing)
            verdict["note"] = (
                f"RayCrafter gives no geometric MTF at {names}, where Zemax gives one: "
                f"“{missing[0][1]['none']}”. " + verdict.get("note", GEOMETRIC_NOTE)
            )
            fails_outright(verdict)
        rows.append(verdict)
    if waiting:
        reasons = sorted({entry[NOT_COMPARED] for _, entry in waiting})
        names = ", ".join(name for name, _ in waiting)
        rows.append(
            not_given(
                NOT_COMPARED_LABEL,
                f"Geometric MTF: {'; '.join(reasons)}. RayCrafter gives its geometric MTF at "
                f"{names} (too aberrated for a diffraction MTF): not scored",
            )
        )
    return rows
