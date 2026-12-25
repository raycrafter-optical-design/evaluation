"""Verdict rows for the MTF and the Strehl ratio that depend on what Zemax's own output says about
how far it can be trusted as a reference (evaluation #84, #86 and #260).

* **MTF** (``mtf_row_by_field``): where Zemax's Huygens MTF exists and its grid can be trusted
  (``huygens_trust``), RayCrafter's MTF is compared with it, with the same tolerances; the FFT
  difference stays in the note beside it. Zemax's FFT MTF makes two approximations that the
  Huygens MTF does not: it takes the pupil index as linear in the direction cosine, and it scales
  the frequencies by the rays' own angles (h/f'), not by the reference sphere centred on the image
  (h/R), so it is off where the image is away from the focus (raycrafter #558, evaluation #260).
  The Huygens MTF is not exact either: it gives each ray of its uniform pupil grid the same
  amplitude, so it weights the pupil by the density of rays in direction cosine, where
  conservation of energy gives the square root of it (log, 2026-12-04, review of round 4). Where
  that density varies strongly (a high-NA ideal lens) the difference from it overstates
  RayCrafter's; the note says so. Where the pupil mapping is uneven and there is no
  Huygens MTF, or only one whose grid is too coarse or too small (``huygens_trust``: a window under
  twice the spot, a frequency step over 10 cycles/mm), the interim rule holds: a difference
  beyond the Fail threshold is Partial, with the cause and the number. That threshold is fixed: a
  tolerance that grew with the departure would hide a difference the FFT method does not
  explain. Nor is such a field softened where its Strehl ratio fails too (evaluation #86,
  raycrafter #199: the wavefront then differs).
  Where Zemax's FFT and Huygens MTFs differ by more than twice the fail limit and the pupil's
  ray density in direction cosine varies by more than ``tolerances.PUPIL_DENSITY_SPREAD``, the
  two methods weight the pupil differently and neither is a reference (a correct, energy-conserving
  RayCrafter lies between them): ``mtf_rows_by_field`` leaves such a field out of the scored row
  and gives it a row of its own, "not comparable", with all the numbers, unless RayCrafter lies
  outside the band between the two curves (that is scored as any difference).
* **Strehl ratio** (``strehl_rows``): on the axis, where it can be worked out, the reference is
  the Strehl ratio converged from Zemax's own OPD (``from_zemax/converged_strehl.py``), with
  Zemax's Huygens figure shown beside it: that figure is not converged (its pupil grid stops half
  a spacing short of the rim, evaluation #287; where Zemax picks a planar integral, #288).
  The operator's decision of 2026-12-24 (``scored_entry``). At any other field, the reference is
  Zemax's Huygens Strehl ratio, and at a field where Zemax reports a positive exit pupil
  position and its Huygens PSF is reproduced by RayCrafter's with the reference sphere reversed,
  the row is "not comparable", and the page explains why (``strehl_explanation_html``).
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.differences import largest, worst_absolute
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.concise import MORE_MARK
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    ORDER,
    failed,
    join_notes,
    row,
    status_of,
    with_detail,
)
from evaluation_tools.zemax_spread import strehl_spread

ISSUE_MTF = "https://github.com/raycrafter-optical-design/evaluation/issues/86"
ISSUE_STREHL = "https://github.com/raycrafter-optical-design/evaluation/issues/84"
ISSUE_CUT_BEAM = "https://github.com/raycrafter-optical-design/raycrafter/issues/198"
# The design made to test the cut-beam Strehl ratio with Zemax's Huygens sphere of the right sign
# (raycrafter #198), its field that is cut, and where its page is.
DESIGNS_FOLDER = REPO_ROOT / "designs" / "from_raycrafter"
CUT_BEAM_TEST_DESIGN = "fold_periscope_clipping_mirror"
CUT_BEAM_TEST_FIELD = 1
CUT_BEAM_TEST_PAGE = (
    "https://raycrafter.org/evaluation/designs/from_raycrafter/"
    f"{CUT_BEAM_TEST_DESIGN}/HTML_summary/"
)
RAYCRAFTER_STREHL_NOTE = (
    "RayCrafter's Strehl ratio on the pixel grid of Zemax's Huygens PSF"
    f"{DETAIL_MARK}Read as Zemax reads its own (its largest pixel); Zemax's prints three "
    "decimals."
)
HUYGENS_NOTE = (
    "Against Zemax's Huygens MTF, not its FFT MTF, at {fields} (evaluation #260). Difference "
    "from the Huygens MTF {differences}"
    f"{DETAIL_MARK}The FFT MTF scales its frequencies by the rays' own angles, not by the "
    "reference sphere centred on the image, and takes the pupil index as linear in the direction "
    "cosine (Zemax's rays depart from that by {residuals}, from a plane fit of L and M on px, "
    f"py, over half their range; uneven over {tolerances.PUPIL_MAPPING_UNEVEN:g}). "
    "The Huygens MTF makes neither approximation, "
    "but gives every ray the same amplitude, so it weights the pupil by the density of rays in "
    "direction cosine where conservation of energy gives its square root, so it is itself "
    "approximate. The difference from the FFT MTF, not scored there, is {fft_differences} "
    "({issue})"
)
UNTRUSTED_HUYGENS_NOTE = (
    "Zemax's Huygens MTF is not scored at {fields} ({reasons}); the differences from it "
    f"({{differences}}) are shown, not judged (evaluation #86)"
    f"{DETAIL_MARK}A Huygens MTF is the transform of its PSF on a window of that size and has a "
    "value only every 1/window, so one with too coarse or small a grid is judged once Zemax is run "
    "with a finer one"
)
UNEXPLAINED_HUYGENS_NOTE = (
    "Against the FFT MTF at {fields}: Zemax's Huygens MTF goes wrong on a curved image met off its "
    "normal (#264); it is {differences} from RayCrafter, not scored"
    f"{DETAIL_MARK}Why: {{reasons}}. Zemax's own FFT and Huygens MTFs differ there (below), and "
    "the transform of its own Huygens PSF follows the FFT MTF and RayCrafter's, not the Huygens "
    "MTF (checked on conic_image_paraboloid_r4 at 5 deg). With that design's image replaced by its "
    "flat tangent plane, at the same angle to the chief ray, the Huygens MTF is within 0.02 of the "
    "FFT MTF and 0.007 of RayCrafter's (Zemax run of 2026-12-25): the curved surface upsets it, "
    "not the tilt. How is not known. The operator decided (2026-12-24) to score such a field against the FFT MTF "
    "and to keep the Huygens MTF in the figure"
)
OWN_DIFFERENCE_NOTE = (
    f"{DETAIL_MARK}Zemax's own FFT and Huygens MTFs differ from each other by {{differences}} "
    "at {fields} (largest of the two azimuths)"
)
UNSURE_MTF_NOTE = (
    "Zemax unsure at {fields}: its own FFT and Huygens MTFs differ by {spreads}, over S "
    "({scale:g}), so neither is a reference (see Zemax against itself)"
    f"{DETAIL_MARK}Evaluation #160. The difference from the MTF compared at those fields is {{differences}}. A "
    "third method, Zemax's Physical Optics Propagation, is run where the design asks for it "
    '(make_zemax_reference.py, "pop"), stored and shown, not scored'
)
UNSURE_STREHL_NOTE = (
    "Zemax unsure at {fields}: its own Strehl numbers differ by {spreads}, over S ({scale:g}), "
    "so none is a reference"
    f"{DETAIL_MARK}Evaluation #160: the Huygens PSF, Wavefront Map and FFT PSF peak are compared."
)
UNEVEN_PUPIL_NOTE = (
    "Partial, not Fail, at {fields}: Zemax's FFT MTF assumes a pupil mapping that Zemax's own "
    "rays do not follow; difference from it {differences}, and no trusted Huygens MTF to use "
    "instead (evaluation #86)"
    f"{DETAIL_MARK}Departure of the rays from it: {{residuals}}, from a plane fit of L and M "
    f"on px, py, over half their range (limit {tolerances.PUPIL_MAPPING_UNEVEN:g}). The "
    "tolerance does not grow with the departure: the difference stays in the row ({issue})"
)
STREHL_FAILS_NOTE = (
    "Fail, not Partial, at {fields}: Zemax's pupil mapping is uneven there ({residuals}) but "
    "the Strehl ratio fails too, so the wavefront differs and the FFT method does not explain "
    "the MTF difference ({differences})"
)


NOT_COMPARABLE_NOTE = (
    "Not scored at {fields}: Zemax's FFT and Huygens MTFs weight the pupil differently (they "
    "differ by {apart_range}), so neither is a reference. RayCrafter lies between them or "
    "within the fail limit of them (raycrafter #236)"
    f"{DETAIL_MARK}RayCrafter is at most {{outside:.3f}} outside the band, and the Strehl ratio "
    "there is not failing. The FFT MTF takes the pupil as evenly bright in direction cosine (a weight "
    "J^0, J being the area of direction-cosine space that a unit of the pupil goes to), the "
    "Huygens MTF gives every ray the same amplitude (J^-1), and conservation of energy gives "
    "J^-1/2, which RayCrafter follows. The rule: the two Zemax MTFs differ by more than "
    "{apart:g} (twice the fail limit) and the pupil's ray density, from Zemax's own rays, "
    "varies by more than {spread:g} times; RayCrafter lies between the two curves or within the "
    "fail limit of them (else it is scored); and the field's Strehl ratio does not fail. At "
    "each field: {fields_text}"
)
FIELD_NOT_COMPARABLE_TEXT = (
    "{field}: Zemax's FFT and Huygens MTFs differ by {apart:.3f}; ray density varies "
    "{spread:.2f} times; RayCrafter differs from the FFT MTF by {fft:.3f} and from the Huygens "
    "MTF by {huygens:.3f}, {outside:.3f} outside the band between them"
)


def cut_beam_test_text(designs_folder: Path = DESIGNS_FOLDER) -> str:
    """What the cut-beam test design (``CUT_BEAM_TEST_DESIGN``) found, from its own comparison
    file: its Huygens Strehl ratio against RayCrafter's, and Zemax's Wavefront Map and FFT PSF.

    It is evidence for one design, the one it copies (fold_clipping_mirror), so the text says
    which design showed it rather than that every cut beam is explained. Empty if the file or
    the numbers are not there.
    """
    path = designs_folder / CUT_BEAM_TEST_DESIGN / "raycrafter_analysis" / "zemax_comparison.json"
    if not path.exists():
        return ""
    fields = json.loads(path.read_text(encoding="utf-8")).get("fields", [])
    strehl = (
        fields[CUT_BEAM_TEST_FIELD].get("strehl", {}) if len(fields) > CUT_BEAM_TEST_FIELD else {}
    )
    keys = ("zemax", "raycrafter", "zemax_wavefront_map_strehl", "zemax_fft_psf_peak")
    if not all(key in strehl for key in keys):
        return ""
    return (
        f'A design made to test this, <a href="{CUT_BEAM_TEST_PAGE}">{CUT_BEAM_TEST_DESIGN}</a> '
        "(fold_clipping_mirror's optics with a second mirror, so that Zemax's exit pupil "
        "position is negative and its Huygens PSF has the sign of its own map), gives a Huygens "
        f"Strehl ratio of {strehl['zemax']:.3f} against RayCrafter's {strehl['raycrafter']:.3f}, "
        f"while its Wavefront Map ({strehl['zemax_wavefront_map_strehl']:.3f}) and FFT PSF "
        f"({strehl['zemax_fft_psf_peak']:.3f}) stay where they are with one mirror: for that "
        "beam, RayCrafter's sum is the Huygens integral that Zemax's own Huygens PSF reproduces."
    )


def _range(values: list[float]) -> str:
    """The smallest and largest of the values to three decimals ("0.081 to 0.086"; one if alike)."""
    low, high = f"{min(values):.3f}", f"{max(values):.3f}"
    return low if low == high else f"{low} to {high}"


def _numbers(entries: list[dict], key: str) -> str:
    """The ``key`` of each entry to three decimals, comma-separated."""
    return ", ".join(f"{entry[key]:.3f}" for entry in entries)


def mtf_row_by_field(label: str, per_field: list[dict], note: str = "") -> dict:
    """An MTF row, judged field by field.

    Parameters
    ----------
    label : str
        The row's label.
    per_field : list of dict
        For every field: ``field`` (its name, as the page shows it), ``difference`` (the largest
        MTF difference from Zemax's FFT MTF, tangential or sagittal) and ``residual`` (Zemax's
        ``pupil_mapping_residual`` there; NaN or absent if unknown). Where Zemax's Huygens MTF
        exists: ``huygens_difference`` (the same against the Huygens MTF) and ``fft_vs_huygens``
        (how far Zemax's own two MTFs differ). ``strehl_fails`` (``strehl_fails``: True where the
        field's Strehl ratio fails; absent counts as False) matters only without a Huygens MTF.
        ``huygens_untrusted`` (why the field's Huygens MTF is too coarse to be a reference) and
        ``huygens_untrusted_difference`` put it in the note without scoring it; so do
        ``huygens_unexplained`` (the chief ray meets a curved image off its normal, where the
        Huygens MTF is no reference: the field is scored against the FFT MTF, evaluation #264)
        and ``huygens_unexplained_difference``. ``zemax_curve``, if given, is which listing of
        Zemax's MTF the field was scored against (``zemax_curve_note``).
    note : str
        The row's note.

    Returns
    -------
    dict
        A verdict row against ``tolerances.MTF`` whose result is the worst of its fields'. A
        trusted Huygens MTF is the comparison wherever there is one; without it, a field with an
        uneven pupil mapping that would Fail is Partial, unless its Strehl ratio fails too.
    """
    scored, statuses, huygens_used, softened, kept, unsure = [], [], [], [], [], []
    for entry in per_field:
        difference = entry["difference"]
        residual = entry.get("residual", math.nan)
        uneven = residual > tolerances.PUPIL_MAPPING_UNEVEN
        huygens = entry.get("huygens_difference")
        if huygens is not None:
            difference = huygens
            huygens_used.append(entry)
        status = status_of(difference, tolerances.MTF)
        if (
            status == "fail"
            and uneven
            and huygens is None
            and math.isfinite(difference)  # no number at all stays a Fail
        ):
            if entry.get("strehl_fails", False):
                kept.append(entry)
            else:
                status = "partial"
                softened.append(entry)
        # Zemax's own two methods differ by more than S: neither can referee this field, unless
        # RayCrafter is further outside the band between them than the band is wide, which
        # neither method explains (a real error, still scored)
        spread = entry.get("fft_vs_huygens")
        outside = entry.get("outside_range", math.nan)
        if (
            status != "match"
            and isinstance(spread, float)
            and math.isfinite(spread)
            and spread > tolerances.scale_of(tolerances.MTF)
            and not entry.get("huygens_untrusted")  # a coarse Huygens MTF is no second method
            and not entry.get("huygens_unexplained")  # nor one that is scored against nothing
            and not (math.isfinite(outside) and outside > spread)
        ):
            status = "unsure"
            unsure.append(entry | {"compared_difference": difference})
        scored.append(difference)
        statuses.append(status)
    result = row(label, largest(scored), tolerances.MTF, note)
    result["result"] = max(statuses, key=ORDER.__getitem__)
    own = [entry for entry in per_field if entry.get("fft_vs_huygens") is not None]
    huygens_text = HUYGENS_NOTE.format(
        fields=", ".join(entry["field"] for entry in huygens_used),
        residuals=_numbers(huygens_used, "residual"),
        differences=_numbers(huygens_used, "huygens_difference"),
        fft_differences=_numbers(huygens_used, "difference"),
        issue=ISSUE_MTF,
    )
    explanations = [
        template.format(
            fields=", ".join(entry["field"] for entry in entries),
            residuals=_numbers(entries, "residual"),
            differences=_numbers(entries, "difference"),
            issue=ISSUE_MTF,
        )
        for template, entries in ((UNEVEN_PUPIL_NOTE, softened), (STREHL_FAILS_NOTE, kept))
        if entries
    ]
    untrusted = [entry for entry in per_field if entry.get("huygens_untrusted")]
    if untrusted:
        explanations.append(
            UNTRUSTED_HUYGENS_NOTE.format(
                fields=", ".join(entry["field"] for entry in untrusted),
                reasons="; ".join(
                    f"{entry['field']}: {entry['huygens_untrusted']}" for entry in untrusted
                ),
                differences=_numbers(untrusted, "huygens_untrusted_difference"),
            )
        )
    unexplained = [entry for entry in per_field if entry.get("huygens_unexplained")]
    if unexplained:
        explanations.append(
            UNEXPLAINED_HUYGENS_NOTE.format(
                fields=", ".join(entry["field"] for entry in unexplained),
                reasons="; ".join(
                    f"{entry['field']}: {entry['huygens_unexplained']}" for entry in unexplained
                ),
                differences=_numbers(unexplained, "huygens_unexplained_difference"),
            )
        )
    if unsure:
        explanations.insert(
            0,
            UNSURE_MTF_NOTE.format(
                fields=", ".join(entry["field"] for entry in unsure),
                spreads=_numbers(unsure, "fft_vs_huygens"),
                scale=tolerances.scale_of(tolerances.MTF),
                differences=_numbers(unsure, "compared_difference"),
            ),
        )
    if huygens_used:
        explanations.insert(1 if unsure else 0, huygens_text)
    if own:
        explanations.append(
            OWN_DIFFERENCE_NOTE.format(
                fields=", ".join(entry["field"] for entry in own),
                differences=_numbers(own, "fft_vs_huygens"),
            )
        )
    read = zemax_curve_note(per_field)
    if read:
        explanations.append(read)
    if explanations:
        result["note"] = join_notes(note, *explanations)
    return result


def zemax_curve_note(per_field: list[dict]) -> str:
    """Which of Zemax's two listings of its MTF a row read at its fields, as "More detail": the
    printed table where it is the plotted series, only finer, else the plotted series
    (``zemax_reference.mtf_to_compare``; evaluation #263, #275). "" where no field says.

    Parameters
    ----------
    per_field : list of dict
        ``field`` (its name) and ``zemax_curve`` (``zemax_reference.PRINTED_TABLE`` or
        ``PLOTTED_SERIES``, the listing of the curve the field is scored against) for each field.
    """
    read: dict[str, list[str]] = {}
    for entry in per_field:
        if entry.get("zemax_curve"):
            read.setdefault(entry["zemax_curve"], []).append(entry["field"])
    if not read:
        return ""
    if len(read) == 1:
        return f"{DETAIL_MARK}Zemax's curve is read from its {next(iter(read))} (evaluation #263)."
    parts = [f"its {listing} at {', '.join(fields)}" for listing, fields in sorted(read.items())]
    return f"{DETAIL_MARK}Zemax's curve is read from {'; from '.join(parts)} (evaluation #263)."


def weights_the_pupil_differently(entry: dict) -> bool:
    """Whether Zemax's two MTF methods at a field weight the pupil so differently that neither is
    a reference, and RayCrafter's MTF lies between them (``tolerances.MTF_METHODS_APART``,
    ``tolerances.PUPIL_DENSITY_SPREAD``). False where a number is missing: the field is scored.
    False too where the field's Strehl ratio fails (``strehl_fails``), as for the #86 rule: the
    band between the two curves can be 0.15 wide, and a wavefront error that left RayCrafter's
    MTF inside it is seen in the Strehl ratio.

    Parameters
    ----------
    entry : dict
        A field of ``mtf_row_by_field``'s input. Needs ``fft_vs_huygens``, ``huygens_difference``
        (a trusted Huygens MTF), ``density_spread`` and ``outside_range`` (how far RayCrafter's
        MTF lies outside the band between Zemax's two curves).
    """
    needed = ("fft_vs_huygens", "huygens_difference", "density_spread", "outside_range")
    if any(not math.isfinite(entry.get(key, math.nan)) for key in needed):
        return False
    return (
        entry["fft_vs_huygens"] > tolerances.MTF_METHODS_APART
        and entry["density_spread"] > tolerances.PUPIL_DENSITY_SPREAD
        and entry["outside_range"] <= tolerances.MTF_BAND_MARGIN  # its pre-#160 0.02
        and not entry.get("strehl_fails", False)
    )


def mtf_rows_by_field(label: str, per_field: list[dict], note: str = "") -> list[dict]:
    """The MTF rows of one plot: the scored row (``mtf_row_by_field``) for the fields that Zemax's
    two MTFs can judge, and a "not comparable" row, with no verdict, for those where they weight
    the pupil differently (``weights_the_pupil_differently``).

    Parameters
    ----------
    label, per_field, note
        As ``mtf_row_by_field``; a field may also hold ``density_spread`` and ``outside_range``.

    Returns
    -------
    list of dict
        The scored row (absent if every field is not comparable), then the not-comparable row
        (absent if none is). Where no field is left out the scored row is as it always was.
    """
    apart = [entry for entry in per_field if weights_the_pupil_differently(entry)]
    scored = [entry for entry in per_field if entry not in apart]
    rows = []
    if scored:
        scored_label = label if not apart else label.replace(", every field", ", other fields")
        rows.append(mtf_row_by_field(scored_label, scored, note))
    if apart:
        fields_text = "; ".join(
            FIELD_NOT_COMPARABLE_TEXT.format(
                field=entry["field"],
                apart=entry["fft_vs_huygens"],
                spread=entry["density_spread"],
                fft=entry["difference"],
                huygens=entry["huygens_difference"],
                outside=entry["outside_range"],
            )
            for entry in apart
        )
        rows.append(
            {
                "label": label.replace(", every field", "")
                + ", fields where Zemax's two MTF methods weight the pupil differently",
                "difference": "not comparable",
                "tolerance": "",
                "note": NOT_COMPARABLE_NOTE.format(
                    fields=", ".join(entry["field"] for entry in apart),
                    apart=tolerances.MTF_METHODS_APART,
                    apart_range=_range([entry["fft_vs_huygens"] for entry in apart]),
                    outside=max(entry["outside_range"] for entry in apart),
                    spread=tolerances.PUPIL_DENSITY_SPREAD,
                    fields_text=fields_text,
                ),
                "result": None,
            }
        )
    return rows


def strehl_fails(strehl: dict) -> bool:
    """Whether a field's Strehl ratio fails against its reference (``scored_entry``): both
    numbers there, the field not one left out because Zemax's Huygens PSF disagrees with its own
    wavefront map (``left_out_as_inconsistent``), and the difference beyond
    ``tolerances.STREHL``'s Partial."""
    entry = scored_entry(strehl)
    if "zemax" not in entry or "raycrafter" not in entry or left_out_as_inconsistent(strehl):
        return False
    difference = abs(entry["raycrafter"] - entry["zemax"])
    return math.isfinite(difference) and status_of(difference, tolerances.STREHL) == "fail"


# ------------------------------------------------------------------------- Strehl ---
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
CONVERGED_NOTE = (
    "Axis: against the Strehl ratio converged from Zemax's OPD"
    f"{DETAIL_MARK}"
    "On the axis ({fields}) the reference is the Strehl ratio converged from Zemax's "
    "own OPD, {converged}; Zemax's Huygens PSF gives {huygens}. That figure is not converged: "
    "where tested, its pupil grid stops half a spacing short of the rim (evaluation #287), or "
    "its integral is planar, not on the exit-pupil sphere (evaluation #288). The operator's "
    "decision of 2026-12-24. Converged: Zemax's OPD fan, an even polynomial to it, integrated to "
    "the rim of the light of its Wavefront Map, with the file's apodization, read at its largest "
    "value as a Strehl ratio is. Elsewhere the reference is Zemax's Huygens figure."
)
# Where a field on the axis keeps Zemax's Huygens figure although a converged value was tried
HUYGENS_ON_AXIS_NOTE = (
    "On the axis ({field}) the reference is Zemax's Huygens figure, {huygens:.3f}: {reason}."
)
RIM_NOT_PINNED_SUMMARY = (
    "Axis: against Zemax's Huygens figure, as the rim of its light is not pinned down"
)


def why_not_converged(strehl: dict) -> str | None:
    """Why an on-axis field keeps Zemax's Huygens figure as its reference: the reason no
    converged value was worked out, or that its cut rim moves it too far
    (``CONVERGED_RIM_SPREAD``); None where the converged value is the reference, or where none
    was tried (off the axis)."""
    if "zemax" not in strehl or converged_reference(strehl) is not None:
        return None
    if "zemax_converged_not_computed" in strehl:
        reason = strehl["zemax_converged_not_computed"]
        return f"no value converged from its OPD was worked out, as {reason}"
    spread = strehl.get("zemax_converged_rim_spread")
    if spread is None:
        return None
    return (
        f"the value converged from its OPD, {strehl['zemax_converged_strehl']:.4f}, is not used, "
        "as the rim of its cut pupil lies between two points of its Wavefront Map and the value "
        f"moves by {spread:.4f} between them, more than half the match limit (evaluation #287)"
    )


def converged_reference(strehl: dict) -> float | None:
    """The Strehl ratio converged from Zemax's own OPD at a field where it is the reference
    (on the axis, worked out by ``from_zemax/converged_strehl.py``, its rim known to
    ``CONVERGED_RIM_SPREAD``); None elsewhere."""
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


def left_out_as_inconsistent(strehl: dict) -> bool:
    """Whether a field is left out of the Strehl verdict as "not comparable": Zemax's Huygens PSF
    disagrees with its own wavefront (``strehl_is_inconsistent``) and the field is not scored
    against the value converged from that wavefront instead."""
    return strehl_is_inconsistent(strehl) and converged_reference(strehl) is None


def converged_note(scored: list[dict], field_names: list[str]) -> str:
    """The note that says which reference each field is scored against: where it is the
    converged value, with both numbers; where an on-axis field keeps Zemax's Huygens figure, why
    (``why_not_converged``). Empty where every field is against Zemax's Huygens figure and none
    on the axis tried another."""
    chosen = [i for i, entry in enumerate(scored) if entry.get("reference") == "converged"]
    kept = [(i, why_not_converged(entry)) for i, entry in enumerate(scored)]
    kept_notes = [
        HUYGENS_ON_AXIS_NOTE.format(field=field_names[i], huygens=scored[i]["zemax"], reason=reason)
        for i, reason in kept
        if reason
    ]
    notes = []
    if chosen:
        notes.append(
            CONVERGED_NOTE.format(
                fields=", ".join(field_names[i] for i in chosen),
                converged=", ".join(f"{scored[i]['zemax']:.4f}" for i in chosen),
                huygens=", ".join(f"{scored[i]['zemax_huygens']:.3f}" for i in chosen),
            )
        )
    if kept_notes:
        # Visible only where a converged value exists but its rim is not pinned down
        pinned = all("zemax_converged_rim_spread" not in scored[i] for i, reason in kept if reason)
        summary = "" if pinned or chosen else RIM_NOT_PINNED_SUMMARY
        notes.append(with_detail(summary, " ".join(kept_notes)))
    return join_notes(*notes) if notes else ""


def strehl_is_inconsistent(strehl: dict) -> bool:
    """Whether Zemax's Huygens PSF at a field disagrees with Zemax's own wavefront.

    True where Zemax's reported exit pupil position is positive and RayCrafter's PSF with the
    reference sphere reversed reproduces Zemax's Huygens grid to within
    ``tolerances.STREHL_SIGN_GRID_AGREES``, and better than with the sphere as it is by
    ``tolerances.STREHL_SIGN_RATIO``. (A positive position with a far pupil gives the same grid
    either way: nothing to tell, so the field is compared.)
    """
    as_is = strehl.get("grid_difference_as_is")
    reversed_sphere = strehl.get("grid_difference_reversed")
    if as_is is None or reversed_sphere is None:
        return False
    return (
        (strehl.get("exit_pupil_position_mm") or 0.0) > 0
        and reversed_sphere <= tolerances.STREHL_SIGN_GRID_AGREES
        and as_is >= tolerances.STREHL_SIGN_RATIO * reversed_sphere
    )


def huygens_mtf_has_the_wrong_sign(strehl: dict) -> str | None:
    """Why the Huygens MTF of a field cannot be a reference although its grid is fine: it is the
    transform of the Huygens PSF, which there disagrees with Zemax's own wavefront map
    (``strehl_is_inconsistent``: an odd number of mirrors, evaluation #84). None if it can."""
    if not strehl_is_inconsistent(strehl):
        return None
    return (
        "it is made from Zemax's Huygens PSF, which has its reference sphere reversed there "
        "(evaluation #84)"
    )


def strehl_rows(
    strehl_by_field: list[dict],
    field_names: list[str],
    note: str,
    section: str = "",
    declined_fails: bool = False,
) -> list[dict]:
    """The Strehl rows of a design: one verdict row for the fields that can be compared, and a row
    with no verdict, "not comparable", for those where Zemax's Huygens PSF disagrees with its own
    wavefront.

    Parameters
    ----------
    strehl_by_field : list of dict
        ``zemax`` (Huygens Strehl ratio) and ``raycrafter`` for each field that has both; an entry
        RayCrafter declined has ``declined`` instead. Entries from ``strehl_evidence``.
    field_names : list of str
        The fields' names for the page, in the same order.
    note : str
        The note of the verdict row.
    section : str
        Where on the page the explanation is (an anchor), for the not-comparable row's note.
    declined_fails : bool
        Whether a field RayCrafter gives no Strehl ratio at (``declined``) fails the row, as it does
        where Zemax's file was made in Zemax and RayCrafter must read it; else the caller says.

    Returns
    -------
    list of dict
        Empty if no field has a number from both programs and none is inconsistent. Rows with a
        ``result`` of None are not scored (see ``raycrafter_page.build_design``).
    """
    inconsistent = [i for i, entry in enumerate(strehl_by_field) if left_out_as_inconsistent(entry)]
    # Each field against its reference: on the axis the converged value where there is one
    scored = [scored_entry(entry) for entry in strehl_by_field]
    rows = []
    comparable = [
        entry
        for i, entry in enumerate(scored)
        if i not in inconsistent and "raycrafter" in entry and "zemax" in entry
    ]
    if comparable:
        reference_note = converged_note(scored, field_names)
        verdict = row(
            "Strehl ratio, "
            + ("fields where Zemax's Huygens PSF is consistent" if inconsistent else "every field"),
            worst_absolute(
                [entry["raycrafter"] for entry in comparable],
                [entry["zemax"] for entry in comparable],
            ),
            tolerances.STREHL,
            join_notes(note, reference_note) if reference_note else note,
        )
        weighting = equal_amplitude_note(scored, field_names, inconsistent)
        if verdict["result"] != "match" and weighting:
            verdict["note"] = join_notes(verdict["note"], weighting)
        verdict = zemax_unsure_strehl(verdict, scored, field_names, inconsistent)
        rows.append(verdict)
    bound_row = strehl_bound_row(scored, field_names)
    if bound_row:
        rows.append(bound_row)
    declined = [entry["declined"] for entry in strehl_by_field if "declined" in entry]
    if declined_fails and declined:
        rows.append(
            failed(
                "Strehl ratio, fields RayCrafter gives none at",
                "none",
                f"RayCrafter gives none at {len(declined)} of {len(strehl_by_field)} fields: "
                f"“{declined[0]}”",
            )
        )
    if inconsistent:
        shown = "; ".join(
            f"at {field_names[i]}: Zemax {strehl_by_field[i]['zemax']:.3f}, RayCrafter "
            f"{strehl_by_field[i]['raycrafter']:.3f}, Zemax's own wavefront map "
            f"{strehl_by_field[i].get('zemax_wavefront_map_strehl', math.nan):.3f}"
            for i in inconsistent
        )
        rows.append(
            {
                "label": "Strehl ratio, fields where Zemax's Huygens PSF disagrees with its "
                "own wavefront map",
                "difference": "not comparable",
                "tolerance": "",
                "note": (
                    "Zemax's Huygens PSF is summed over the reference sphere of the opposite sign "
                    "to its own wavefront map's (its exit pupil position is positive), and "
                    "RayCrafter's reproduces it that way round. Not scored (evaluation #84)"
                    f"{DETAIL_MARK}The numbers are in {section or 'the section below'}. {shown}"
                ),
                "result": None,
            }
        )
    return rows


STREHL_BOUND_LABEL = "Strehl ratio, fields where RayCrafter gives only a bound"
STREHL_BOUND_NOTE = (
    "Too aberrated for RayCrafter to work the Strehl ratio out, so it gives the most it can be. "
    "Scored one-sided: a Match where Zemax's Huygens Strehl ratio is at most "
    "the bound, else the amount Zemax is above it"
)


def bound_text(bound: float) -> str:
    """A bound as RayCrafter shows it: "≈ 0 (< 0.01)" where it is at most 0.01, else "< 0.03"."""
    return "≈ 0 (< 0.01)" if bound <= 0.01 else f"< {bound:.2g}"


def strehl_bound_row(strehl_by_field: list[dict], field_names: list[str]) -> dict | None:
    """The Strehl row of the fields where RayCrafter gives only an upper bound (raycrafter #551:
    ``raycrafter_bound`` in a field's entry), or None where there is none.

    One-sided (evaluation #225, WP8): the difference is how far Zemax's Huygens Strehl ratio is
    above the bound, 0 where it is at most the bound (a Match). Above it, the usual Strehl
    tolerance decides between Partial and Fail; a bound that Zemax exceeds is never a Match.
    """
    bounded = [
        (name, entry)
        for name, entry in zip(field_names, strehl_by_field, strict=True)
        if "raycrafter_bound" in entry and "zemax" in entry
    ]
    if not bounded:
        return None
    above = max(max(0.0, entry["zemax"] - entry["raycrafter_bound"]) for _, entry in bounded)
    listed = "; ".join(
        f"{name}: Zemax {entry['zemax']:.3f}, RayCrafter {bound_text(entry['raycrafter_bound'])}"
        for name, entry in bounded
    )
    verdict = row(
        STREHL_BOUND_LABEL, above, tolerances.STREHL, f"{STREHL_BOUND_NOTE}{DETAIL_MARK}{listed}"
    )
    if above > 0 and verdict["result"] == "match":
        verdict["result"] = "partial"
    return verdict


# RayCrafter's PSF conserves energy (raycrafter #236); Zemax's Huygens PSF gives every ray the same
# amplitude. The number with RayCrafter's rays weighted as Zemax's are is shown, never scored.
EQUAL_AMPLITUDE_NOTE = (
    "RayCrafter's PSF conserves energy, Zemax's does not (raycrafter #236); weighted as "
    "Zemax's, the worst is {worst}"
    f"{DETAIL_MARK}The row scores RayCrafter as it is. Strehl ratio with every ray at the same "
    "amplitude: {fields}"
)


def zemax_unsure_strehl(
    verdict: dict, strehl_by_field: list[dict], field_names: list[str], left_out: list[int]
) -> dict:
    """The Strehl row, "Zemax unsure" where every field that is not a match is one at which
    Zemax's own Strehl numbers differ by more than S (``strehl_spread``): none is a reference.

    A field that is a match, or whose Zemax numbers agree, still counts as itself, so a row with
    one field Zemax cannot referee and another it can is the worse of the two (evaluation #160).
    """
    statuses, unsure = [], []
    for index, entry in enumerate(strehl_by_field):
        if index in left_out or "raycrafter" not in entry or "zemax" not in entry:
            continue
        status = status_of(abs(entry["raycrafter"] - entry["zemax"]), tolerances.STREHL)
        spread = strehl_spread(entry)
        # A field scored against the value converged from Zemax's own OPD has a reference
        if (
            status != "match"
            and entry.get("reference") != "converged"
            and spread > tolerances.scale_of(tolerances.STREHL)
        ):
            status = "unsure"
            unsure.append((field_names[index], spread))
        statuses.append(status)
    if not unsure or not statuses:
        return verdict
    result = max(statuses, key=ORDER.__getitem__)
    if result != "unsure":
        return verdict
    return verdict | {
        "result": "unsure",
        "note": join_notes(
            verdict["note"],
            UNSURE_STREHL_NOTE.format(
                fields=", ".join(name for name, _ in unsure),
                spreads=", ".join(f"{spread:.3f}" for _, spread in unsure),
                scale=tolerances.scale_of(tolerances.STREHL),
            ),
        ),
    }


def equal_amplitude_note(
    strehl_by_field: list[dict], field_names: list[str], left_out: list[int]
) -> str:
    """The Strehl ratio RayCrafter gives with its rays weighted as Zemax's Huygens PSF weights
    them (``raycrafter_equal_amplitude``, from ``strehl_evidence.equal_amplitude_rays``), with its
    difference from Zemax's, at each scored field that is not a Match; empty if there is none."""
    shown, worst_gap, worst = [], -1.0, ""
    for i, entry in enumerate(strehl_by_field):
        equal = entry.get("raycrafter_equal_amplitude")
        if i in left_out or equal is None or "raycrafter" not in entry or "zemax" not in entry:
            continue
        as_it_is = abs(entry["raycrafter"] - entry["zemax"])
        if status_of(as_it_is, tolerances.STREHL) == "match":
            continue
        gap = abs(equal - entry["zemax"])
        shown.append(
            f"{equal:.4f} at {field_names[i]} ({gap:.4f} from Zemax's {entry['zemax']:.3f}, "
            f"against {as_it_is:.4f} as it is)"
        )
        if as_it_is > worst_gap:
            worst_gap = as_it_is
            worst = f"{field_names[i]}: {gap:.4f} from Zemax's"
            # "not 0.0326" only where the weighting changes the number as printed
            if f"{gap:.4f}" != f"{as_it_is:.4f}":
                worst += f", not {as_it_is:.4f}"
            else:
                worst += ", the same as it is"
    return EQUAL_AMPLITUDE_NOTE.format(worst=worst, fields="; ".join(shown)) if shown else ""


def _number(value: float | None, decimals: int = 3) -> str:
    """A number for a table cell; a dash where there is none."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    return f"{value:.{decimals}f}"


def strehl_explanation_html(
    strehl_by_field: list[dict],
    field_names: list[str],
    unit_label: str,
    anchor_suffix: str = "",
) -> str:
    """The section that explains, for each field, why its Strehl ratio is not comparable.

    Shows, as Rob's decision on evaluation #84 asks: both Strehl ratios (Zemax's Huygens and
    RayCrafter's, on Zemax's pixel grid), the Strehl ratio of Zemax's own wavefront map (and the
    peak of its FFT PSF where it ran one), the sign test, and the other designs whose wavefront
    map is the same but whose Huygens Strehl ratio is not. Empty if no field is inconsistent.

    Parameters
    ----------
    strehl_by_field : list of dict
        As for ``strehl_rows``.
    field_names : list of str
        The fields' names for the page.
    unit_label : str
        What a field is ("deg" or "mm"), for the table's heading.
    anchor_suffix : str
        Added to the section's anchor, where a page has more than one such section.
    """
    chosen = [i for i, entry in enumerate(strehl_by_field) if left_out_as_inconsistent(entry)]
    if not chosen:
        return ""
    lines = []
    for i in chosen:
        entry = strehl_by_field[i]
        lines.append(
            "    <tr>"
            f"<td>{html.escape(field_names[i])}</td>"
            f'<td class="num">{_number(entry["exit_pupil_position_mm"], 2)}</td>'
            f'<td class="num">{_number(entry["zemax"])}</td>'
            f'<td class="num">{_number(entry["raycrafter"])}</td>'
            f'<td class="num">{_number(entry.get("zemax_wavefront_map_strehl"), 4)}</td>'
            f'<td class="num">{_number(entry.get("zemax_fft_psf_peak"), 4)}</td>'
            f'<td class="num">{_number(entry["grid_difference_as_is"], 4)}</td>'
            f'<td class="num">{_number(entry["grid_difference_reversed"], 4)}</td>'
            "</tr>"
        )
    twins = [
        (field_names[i], twin)
        for i in chosen
        for twin in strehl_by_field[i].get("same_wavefront_map_elsewhere", [])
    ]
    twin_items = "".join(
        f"<li>{html.escape(name)}: <strong>{html.escape(twin['design'])}</strong> has the same "
        f"wavefront map, and Zemax's Huygens Strehl ratio {twin['zemax_huygens']:.3f}, with its "
        f"exit pupil position at {twin['exit_pupil_position_mm']:+.2f} mm.</li>"
        for name, twin in twins
    )
    twin_block = (
        "  <p><strong>Same wavefront, a different Strehl ratio.</strong> Zemax's Wavefront Map "
        "is the same, to 1e-6 waves, in these designs, and the Huygens Strehl ratio is not:</p>\n"
        f"  <ul>{twin_items}</ul>\n"
        if twin_items
        else ""
    )
    checks = [
        f"{name}: FFT PSF peak {entry['zemax_fft_psf_peak']:.4f}, wavefront map "
        f"{entry['zemax_wavefront_map_strehl']:.4f}, Huygens {entry['zemax']:.3f}"
        for name, entry in zip(field_names, strehl_by_field)
        if not strehl_is_inconsistent(entry)
        and "zemax_fft_psf_peak" in entry
        and "zemax_wavefront_map_strehl" in entry
    ]
    scale_check = (
        "; ".join(checks)
        if checks
        else "no field of this page is one, so the scale is not checked here (on the folded "
        "designs' pages it is checked on the axis)"
    )
    gaps = [
        (field_names[i], abs(strehl_by_field[i]["raycrafter"] - strehl_by_field[i][key]), label)
        for i in chosen
        for key, label in (
            ("zemax_wavefront_map_strehl", "Zemax's wavefront map"),
            ("zemax_fft_psf_peak", "Zemax's FFT PSF"),
        )
        if key in strehl_by_field[i]
    ]
    map_agreement = (
        "it differs from "
        + ", ".join(f"{label} by {gap:.3f} at {name}" for name, gap, label in gaps)
        if gaps
        else "Zemax gave no wavefront map here to compare with"
    )
    apart = sorted({name for name, gap, _ in gaps if gap > tolerances.STREHL.partial})
    residual_of = {field_names[i]: strehl_by_field[i].get("pupil_mapping_residual") for i in chosen}
    linear_index_violated = [
        name for name in apart if (residual_of[name] or 0) > tolerances.PUPIL_MAPPING_UNEVEN
    ]
    unexplained = [name for name in apart if name not in linear_index_violated]
    map_detail = ""
    if linear_index_violated:
        residuals = ", ".join(f"{residual_of[name]:.4f}" for name in linear_index_violated)
        map_detail += (
            f"At {', '.join(linear_index_violated)} that is more than the Strehl ratio's Fail "
            f"limit of {tolerances.STREHL.partial:g}. RayCrafter's sum is the Huygens integral "
            "over the reference sphere, while the Wavefront Map and FFT PSF take the pupil index "
            "as linear in the direction cosines, which this beam does not satisfy (the plane-fit "
            f"residual of Zemax's own direction cosines is {residuals}, against the limit "
            f"{tolerances.PUPIL_MAPPING_UNEVEN:g}), so the gap is expected to be the difference "
            "between those two models, not an error of RayCrafter's sum "
            f'(<a href="{ISSUE_CUT_BEAM}">raycrafter #198</a>). '
            + cut_beam_test_text()
            + " Not scored. "
        )
    if unexplained:
        map_detail += (
            f"At {', '.join(unexplained)} that is more than the Strehl ratio's Fail limit of "
            f"{tolerances.STREHL.partial:g}: a difference of RayCrafter's own, which nothing here "
            "explains and which these fields' not being compared leaves unscored"
        )
    return f"""<section id="strehl-not-comparable{anchor_suffix}">
  <h2>Strehl ratio: Zemax's Huygens PSF disagrees with Zemax's own wavefront map</h2>
  <div class="callout warn"><strong class="h">Not comparable at these fields</strong>
  <p>At a positive exit pupil position Zemax's Huygens PSF is the image of a different wavefront
  from its own Wavefront Map, so its Strehl ratio is not that of the wavefront it reports and
  the two cannot be compared: an inconsistency in Zemax's output
  (<a href="{ISSUE_STREHL}">evaluation #84</a>). RayCrafter's, from the map's wavefront
  ({map_agreement}).{MORE_MARK}We
  do not claim to know that Zemax's code is wrong. {map_detail}</p></div>
  <p>Strehl ratios here are read on the pixel grid of Zemax's Huygens PSF. Where RayCrafter's
  sum with the reference sphere reversed reproduces that grid and the sphere as it is does not,
  Zemax's Huygens PSF used the opposite sign.{MORE_MARK}The grid differences are the largest
  difference of relative intensity over the 128 x 128 pixels, RayCrafter's PSF against Zemax's:
  once with the reference sphere of the exit pupil as RayCrafter has it and as Zemax's own
  Wavefront Map and OPD have it, and once with the sphere's radius reversed (the one change;
  RayCrafter does the sum).</p>
  <div class="scroll"><table>
  <thead><tr><th>Field ({html.escape(unit_label)})</th>
  <th class="num">Zemax exit pupil position (mm)</th>
  <th class="num">Strehl, Zemax Huygens</th>
  <th class="num">Strehl, RayCrafter (Zemax's grid)</th>
  <th class="num">Strehl of Zemax's own wavefront map</th>
  <th class="num">Peak of Zemax's FFT PSF</th>
  <th class="num">Grid difference, sphere as it is</th>
  <th class="num">Grid difference, sphere reversed</th></tr></thead>
  <tbody>
{chr(10).join(lines)}
  </tbody></table></div>
{twin_block}  <p><strong>Zemax's FFT PSF.</strong> Its text prints no Strehl ratio and its values are "not
  normalized", so its largest grid value is read as one, on the scale where a perfect wavefront
  peaks at 1. A dash in the table means Zemax was not asked for the FFT PSF or a wavefront map
  there.{MORE_MARK}That scale is read off the fields where nothing tells the two signs apart (nearly
  diffraction limited, so the wavefront map's own Strehl ratio is known): {scale_check}. It is
  not computed: Zemax gives no unaberrated PSF of the same sampling. The peak is a pixel of the
  256 x 256 grid, so it can sit a little below the true peak.</p>
  <p><strong>What is and is not shown.</strong> Zemax's Huygens grid is reproduced by RayCrafter
  with the sphere reversed, and by nothing else we tried. Why Zemax's Huygens PSF uses that sign
  is not shown, nor why the wavefront map's and FFT PSF's Strehl ratios differ from RayCrafter's
  (Zemax's FFT takes plane waves, RayCrafter and Zemax's Huygens PSF sum the wavelets of the
  reference sphere).</p>
</section>

"""
