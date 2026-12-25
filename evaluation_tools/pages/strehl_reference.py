"""Which of Zemax's Strehl ratios a field is scored against, and the note that says so.

Zemax's Huygens Strehl ratio is not converged: its pupil grid stops half a spacing short of the
rim (evaluation #287), and where its Auto setting picks a planar integral it is not on the
exit-pupil sphere (evaluation #288). Where the Strehl ratio converged from Zemax's own OPD can be
worked out, that is the reference, and the Huygens figure is shown beside it with the cause:

* on the axis, from Zemax's OPD fan (``from_zemax/converged_strehl.py``; the operator's decision
  of 2026-12-24), if the rim of a cut pupil is known well enough (``CONVERGED_RIM_SPREAD``);
* off the axis, from its Zernike fit (``from_zemax/converged_strehl_off_axis.py``; raycrafter
  #465's review), if that module's five guards hold.

Everywhere else Zemax's Huygens figure stays the reference. The choice uses no RayCrafter number.
"""

from __future__ import annotations

import math

from evaluation_tools.from_zemax import converged_strehl_off_axis as off_axis
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import join_notes, with_detail

# The converged reference is used only where the rim of a cut pupil is known well enough. Its
# rim lies between two points of Zemax's Wavefront Map, and the value is worked out at their
# middle, so it is uncertain by half of how far it moves between them
# (``zemax_converged_rim_spread``). That uncertainty must be at most a quarter of the match
# limit: the 4:1 ratio of a reference's uncertainty to the tolerance it judges by that is usual
# in calibration. So the spread may be at most half the match limit (an uncut pupil: 0). Where it
# is larger, Zemax's Huygens figure stays the reference. (Review of PR #311: on the designs of
# 2026-12-25 the spreads are 0.0021, aperture_in_front_of_source_tilted_beams, used, and 0.0097,
# cut_cone_object_point, not used.)
CONVERGED_RIM_SPREAD = tolerances.STREHL.match / 2

# The visible sentence. It cites no issue: the first one there is taken as the cause of a row that
# does not match (``failure_causes.cause_of``). The detail below cites them.
COUNTS_NOTE = (
    "{converged} against the value converged from Zemax's OPD, √J-weighted; "
    "Huygens unconverged: {huygens}"
)
ON_AXIS_NOTE = (
    "On the axis ({fields}) the reference is the Strehl ratio converged from Zemax's "
    "own OPD, {converged}; Zemax's Huygens PSF gives {huygens}. That figure is not converged: "
    "where tested, its pupil grid stops half a spacing short of the rim (evaluation #287), or "
    "its integral is planar, not on the exit-pupil sphere (evaluation #288). The operator's "
    "decision of 2026-12-24. Converged: Zemax's OPD fan, an even polynomial to it, integrated to "
    "the rim of the light of its Wavefront Map, with the file's apodization, read at its largest "
    "value as a Strehl ratio is. "
)
OFF_AXIS_NOTE = (
    "Off the axis ({fields}) the reference is the Strehl ratio converged from Zemax's Zernike fit "
    "to its OPD, {converged}; Zemax's Huygens PSF gives {huygens}. Its pupil grid stops half a "
    "spacing short of the rim, where the wavefront is steepest (evaluation #287, raycrafter "
    "#465): the same sum on that grid gives its whole PSF back, to {rms} of the peak (RMS). Used "
    "only where the design has no ideal lens (raycrafter #510), Zemax stops no ray, its Zernike fit is within "
    f"{off_axis.ZERNIKE_FIT_WAVES:g} waves, its PSF is given back to "
    f"{off_axis.GRID_RMS_OF_PEAK:g} of the peak and its peak to {off_axis.GRID_PEAK:g}, and the "
    f"pupil's density varies at most {off_axis.DENSITY_SPREAD:g} times. "
)
PLANAR_NOTE = (
    "At {fields} Zemax sums its rays over a plane, not the reference sphere (evaluation #288): it "
    "is that sum which gives its PSF back. The converged value is still the sphere's. "
)
EVEN_WEIGHT_NOTE = "Every ray counted the same, as Zemax does, gives {even}. "
WEIGHT_NOTE = (
    "Each part of the pupil counts by √J of the reference sphere, which conserves the light "
    "(raycrafter #580); a scalar wave would need √(J/N), but light is a vector wave, for which √J "
    "was right to 0.0006 on 18 designs whose exit pupil is far from the image (raycrafter #583)."
)
HUYGENS_NOTE = "{where} the reference is Zemax's Huygens figure, {huygens:.3f}: {reason}."
RIM_NOT_PINNED = "the rim of the axis's light not pinned down"
RIM_NOT_PINNED_SUMMARY = (
    "Axis: against Zemax's Huygens figure, as the rim of its light is not pinned down"
)


def converged_reference(strehl: dict) -> float | None:
    """The Strehl ratio converged from Zemax's own OPD at a field where it is the reference
    (worked out, and its rim known to ``CONVERGED_RIM_SPREAD``); None elsewhere."""
    value = strehl.get("zemax_converged_strehl")
    if value is None or not math.isfinite(value):
        return None
    if strehl.get("zemax_converged_rim_spread", math.inf) > CONVERGED_RIM_SPREAD:
        return None
    return float(value)


def scored_entry(strehl: dict) -> dict:
    """A field's Strehl entry as it is scored: where the converged value is the reference
    (``converged_reference``), ``zemax`` is that value, Zemax's Huygens figure is kept as
    ``zemax_huygens`` and ``reference`` says "converged"; otherwise the entry as it is."""
    converged = converged_reference(strehl)
    if converged is None or "zemax" not in strehl:
        return strehl
    return strehl | {"zemax": converged, "zemax_huygens": strehl["zemax"], "reference": "converged"}


def why_not_converged(strehl: dict) -> tuple[str, str] | None:
    """Why a field keeps Zemax's Huygens figure as its reference, in a few words and in full: a
    guard refused, or its cut rim moves the value too far (``CONVERGED_RIM_SPREAD``). None where
    the converged value is the reference, or where none was tried."""
    if "zemax" not in strehl or converged_reference(strehl) is not None:
        return None
    if "zemax_converged_not_computed" in strehl:
        reason = strehl["zemax_converged_not_computed"]
        return (
            strehl.get("zemax_converged_refused_by", "no converged value on the axis"),
            f"no value converged from its OPD was worked out, as {reason}",
        )
    spread = strehl.get("zemax_converged_rim_spread")
    if spread is None:
        return None
    return (
        RIM_NOT_PINNED,
        f"the value converged from its OPD, {strehl['zemax_converged_strehl']:.4f}, is not used, "
        "as the rim of its cut pupil lies between two points of its Wavefront Map and the value "
        f"moves by {spread:.4f} between them, more than half the match limit (evaluation #287)",
    )


def fields_text(count: int) -> str:
    """ "1 field" or "3 fields"."""
    return f"{count} field" if count == 1 else f"{count} fields"


def reference_note(scored: list[dict], field_names: list[str]) -> str:
    """The note that says what each scored field is scored against.

    Parameters
    ----------
    scored : list of dict
        The entries of the fields in the verdict, from ``scored_entry``.
    field_names : list of str
        Their names for the page, in the same order.

    Returns
    -------
    str
        In the visible part, where a converged value is used: how many fields are scored against
        it, with Zemax's Huygens figures there, and how many against the Huygens PSF, with why.
        In the detail: every number, the cause and the guards. Where none is used, the reasons
        are in the detail only, unless a rim is not pinned down. "" where none was tried.
    """
    named = list(zip(field_names, scored, strict=True))
    chosen = [(name, entry) for name, entry in named if entry.get("reference") == "converged"]
    kept = [(name, entry, why_not_converged(entry)) for name, entry in named]
    kept = [(name, entry, why) for name, entry, why in kept if why]

    def numbers(fields: list[tuple[str, dict]], key: str, decimals: int) -> str:
        return ", ".join(f"{entry[key]:.{decimals}f}" for _, entry in fields)

    notes = []
    if chosen:
        summary = COUNTS_NOTE.format(
            converged=fields_text(len(chosen)), huygens=numbers(chosen, "zemax_huygens", 3)
        )
        others = len(named) - len(chosen)
        if others:
            reasons = ", ".join(dict.fromkeys(short for _, _, (short, _) in kept))
            summary += f"; {fields_text(others)} against Huygens" + (
                f" ({reasons})" if reasons else ""
            )
        notes.append(summary)
    for is_off_axis, text in ((False, ON_AXIS_NOTE), (True, OFF_AXIS_NOTE)):
        there = [
            (name, entry)
            for name, entry in chosen
            if bool(entry.get("zemax_converged_off_axis")) == is_off_axis
        ]
        if there:
            detail = text.format(
                fields=", ".join(name for name, _ in there),
                converged=numbers(there, "zemax", 4),
                huygens=numbers(there, "zemax_huygens", 3),
                rms=f"{max(entry.get('zemax_converged_grid_rms', 0.0) for _, entry in there):.0e}",
            )
            planar = [
                name for name, entry in there if entry.get("zemax_converged_grid_sum") == "planar"
            ]
            if planar:
                detail += PLANAR_NOTE.format(fields=", ".join(planar))
            if all("zemax_converged_even_weight" in entry for _, entry in there):
                detail += EVEN_WEIGHT_NOTE.format(
                    even=numbers(there, "zemax_converged_even_weight", 4)
                )
            notes.append(with_detail("", detail.strip()))
    if chosen:
        notes.append(with_detail("", WEIGHT_NOTE))
    if kept:
        detail = " ".join(
            HUYGENS_NOTE.format(
                where=f"At {name}"
                if entry.get("zemax_converged_off_axis")
                else f"On the axis ({name})",
                huygens=entry["zemax"],
                reason=full,
            )
            for name, entry, (_, full) in kept
        )
        rim = any(short == RIM_NOT_PINNED for _, _, (short, _) in kept)
        notes.append(with_detail(RIM_NOT_PINNED_SUMMARY if rim and not chosen else "", detail))
    return join_notes(*notes) if notes else ""
