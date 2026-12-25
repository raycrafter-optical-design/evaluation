"""Rows where a tool and Zemax define the quantity differently: shown, with the difference and the
reason, but not counted as match, partial or fail (evaluation #225).

A row is only set aside here if it passes checks, so that this cannot hide a failure:

* its note says how the definitions differ (not that a fault is the cause);
* the tool gave a number (a refusal, or no number, still fails);
* the same quantity is still scored like for like, and does not fail there (if it does, the
  definition is not the whole difference): for Optiland's own analyses by another row of
  the table, for the focal length and the divergence of collimated light by Zemax's own rays.

An analysis that means the same thing as Zemax's stays scored, however it is called:
``FieldCurvature``, and the afocal wavefront, whose sign contradicts Optiland's own default.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import ANOTHER_VIEW, DEFINITION, DETAIL_MARK, ORDER, with_detail

# Optiland's own analysis: the start of the label of the row that scores the same quantity with
# Zemax's definition.
LIKE_FOR_LIKE = {
    "RMS spot against field, RmsSpotSizeVsField as it comes": (
        "RMS spot against field, from Optiland's rays"
    ),
    "RMS wavefront against field, RmsWavefrontErrorVsField as it comes": (
        "RMS wavefront against field, from Optiland's OPD"
    ),
    "Strehl ratio, FFTPSF as it comes": "Strehl ratio, FFTPSF, glass absorption",
}
# Every row that scores again, its own way, a quantity another row of the same tool scores: that
# row's label (its start). Shown, not counted, where it adds no failure (``another_view``; #225,
# WP5). LIKE_FOR_LIKE's are among them.
OPTILAND_VIEWS = LIKE_FOR_LIKE | {
    "Field curvature, FieldCurvature as it comes": "Field curvature, from Optiland's rays",
    "Afocal: OPD of every ray, afocal=True as it comes": "Afocal: OPD of every ray, sign turned",
    "Afocal: Zernike coefficients, afocal=True as it comes": (
        "Afocal: Zernike coefficients, sign turned"
    ),
}
# RayCrafter's MTF of every wavelength, compared only where the design has one wavelength, so
# with the same Zemax curve as its one-wavelength row (``compare_raycrafter.compare_fields``).
RAYCRAFTER_VIEWS = {
    "MTF plot (all wavelengths)": "MTF plot (one wavelength)",
    "Curved image, as in the file: MTF plot (all wavelengths)": (
        "Curved image, as in the file: MTF plot (one wavelength)"
    ),
}
ANOTHER_VIEW_NOTE = 'Another view of the row "{}", which is counted: shown, not counted. '
EXPLAINED = ("match", "partial")  # what the like-for-like row must come to
# How such a row's note starts; a note that blames a fault instead leaves the row scored.
DIFFERENT_MEANING = "A different meaning"

# Starts the note of a row that stays scored because its like-for-like row fails too.
NOT_ALL = "Only part of the difference is a different meaning: the like-for-like row fails too. "

PARENT_FOCAL_LENGTH = (
    "A different definition: Zemax gives the parent parabola's focal length, RayCrafter the "
    "reflected one, which is what Zemax's own chief ray shows"
)

# The divergence of the light leaving an afocal system (evaluation #270): the rows that are
# scored against Zemax's operand, and the start of each one's like-for-like row, which applies
# RayCrafter's definition to Zemax's own rays (``raycrafter_image_rows.same_rays_row``).
DIVERGENCE_LABELS = (
    "Divergence of the leaving light, every field",
    "Divergence of the leaving light, fields with no ray stopped",
    "Extra fields: divergence of the leaving light",
)
SAME_RAYS_SUFFIX = ", RayCrafter's definition on Zemax's own rays"
# The note of such a row, saying how the definitions differ ({} is what is left of the difference
# once Zemax's number is taken over to RayCrafter's definition, ``definition_leftover``).
DIVERGENCE_DEFINITION = (
    "A different definition: Zemax takes the RMS of each ray's projected angles atan(L/N) and "
    "atan(M/N) about their mean, RayCrafter the RMS angle to the mean direction, which counts "
    "sideways spread about 1/cos(theta) smaller off axis. On Zemax's own rays the two "
    "definitions differ by the same amount, to within {} (evaluation #270)"
)

# Starts the note of a divergence row that stays scored because the definitions do not account for
# all of the difference ({} is what is left, ``definition_leftover``).
DIVERGENCE_NOT_ALL = (
    "Only part of the difference is a different definition: taken over to RayCrafter's "
    "definition on Zemax's own rays, Zemax's number is still {} off. "
)

# The galvo scan's RMS wavefront (evaluation #269): RayCrafter's equivalent beams take the
# reference sphere about the image of the galvo, where the beam pivots; the file's STOP is the
# last lens surface, so Zemax's is about that surface's image. The like-for-like row is Zemax's
# run with its stop moved onto the galvo (``zemax_run_raycrafter.galvo_rows``).
GALVO_WAVEFRONT_LABEL = "Galvo scan: RMS wavefront"
STOP_ON_GALVO_LABEL = "Galvo scan, Zemax's stop moved to the galvo: RMS wavefront"
GALVO_WAVEFRONT_DEFINITION = (
    "A different definition: RayCrafter's reference sphere is about the image of the galvo, "
    "where the beam pivots; the file's stop is the last lens surface, so Zemax's sphere is "
    "about its image. With Zemax's stop moved to the galvo, Zemax gives RayCrafter's numbers "
    "to within {} waves (evaluation #269)"
)
# Starts the note of that row where the like-for-like row is not a match ({} is its difference).
GALVO_WAVEFRONT_NOT_ALL = (
    "Only part of the difference is the reference sphere: with Zemax's stop moved to the galvo, "
    "Zemax is still {} waves from RayCrafter. "
)

# The Zernike terms of light that leaves collimated (evaluation #5): RayCrafter measures the
# wavefront from a plane; Zemax, on a file without "Afocal Image Space", from a sphere centred on
# the image. The like-for-like row is Zemax's run of the same file with only that setting ticked,
# which takes a plane too (``same_quantities.raycrafter_system``, only where RayCrafter says that
# it took a plane, at every field).
ZERNIKE_LABEL = "Zernike terms Z2 to Z21 (Zernike Standard)"
ZERNIKE_AFOCAL_LABEL = "Zernike terms Z2 to Z21, Zemax's Afocal Image Space ticked"
ZERNIKE_PLANE_DEFINITION = (
    "A different definition: the light leaves collimated, and RayCrafter measures its wavefront "
    "from a plane, Zemax, in the file as written, from a sphere centred on the image. With "
    "Zemax's Afocal Image Space ticked, which takes a plane, all terms agree to within {} waves "
    "(evaluation #5)"
)
# Starts the note of that row where the like-for-like row is not a match ({} is its difference).
ZERNIKE_PLANE_NOT_ALL = (
    "Only part of the difference is the reference: with Zemax's Afocal Image Space ticked, which "
    "takes a plane as RayCrafter does, the terms are still {} waves apart. "
)


def set_aside(entry: dict) -> dict:
    """The row with the status "different definition" in place of its verdict."""
    return entry | {"result": DEFINITION}


def optiland_definitions(rows: list[dict]) -> list[dict]:
    """Optiland's rows, with its own analyses that define a quantity differently set aside
    where the like-for-like row is in the table and does not fail."""
    explained = [entry["label"] for entry in rows if entry["result"] in EXPLAINED]

    def differs(entry: dict) -> bool:
        partner = LIKE_FOR_LIKE.get(entry["label"])
        return bool(
            partner
            and DIFFERENT_MEANING in entry["note"]
            and math.isfinite(entry.get("delta", math.nan))
            and any(label.startswith(partner) for label in explained)
        )

    failing = [entry["label"] for entry in rows if entry["result"] == "fail"]

    def judged(entry: dict) -> dict:
        if differs(entry):
            return set_aside(entry)
        partner = LIKE_FOR_LIKE.get(entry["label"])
        if (
            partner
            and DIFFERENT_MEANING in entry["note"]
            and any(label.startswith(partner) for label in failing)
        ):
            return entry | {"note": NOT_ALL + entry["note"]}
        return entry

    return another_view([judged(entry) for entry in rows], OPTILAND_VIEWS)


def another_view(rows: list[dict], views: dict[str, str]) -> list[dict]:
    """The rows, with each that scores again a quantity its partner row scores (``views``:
    label to the start of the partner's label) shown but not counted, where it adds no
    failure: it is no worse than its partner (evaluation #225, WP5).

    One error is then counted once, in the like-for-like row. A row worse than its partner
    stays counted, as a fault only it shows would otherwise leave the counts (the afocal
    sign of ``afocal=True``, issue 29); so does a row whose partner is not in the table, and
    one already set aside as a different definition.
    """
    results = {entry["label"]: entry["result"] for entry in rows}

    def judged(entry: dict) -> dict:
        partner = views.get(entry["label"])
        if not partner or entry["result"] not in ORDER:
            return entry
        found = [label for label in results if label.startswith(partner)]
        partner_results = [results[label] for label in found if results[label] in ORDER]
        if not partner_results or ORDER[entry["result"]] > max(ORDER[r] for r in partner_results):
            return entry
        note = entry["note"].removeprefix(NOT_ALL)
        return entry | {"result": ANOTHER_VIEW, "note": ANOTHER_VIEW_NOTE.format(found[0]) + note}

    return [judged(entry) for entry in rows]


def focal_lengths_from_rays_mm(folder: Path) -> list[float]:
    """The focal length each off-axis field of a Zemax run implies, from its chief ray.

    For an object at infinity it is the chief ray's height at the image over the tangent of the
    field angle; for collimated light from an object height, that height over the tangent of the
    angle the chief ray leaves at. Empty where neither applies (axis only, or a finite image of
    a finite object).
    """
    path = folder / "fields.csv"
    if not path.exists():
        return []
    afocal = json.loads((folder / "system.json").read_text(encoding="utf-8")).get(
        "afocal_image_space", False
    )
    found = []
    for field in zemax.read_table(path):
        if field.get("field_y_deg") and not afocal:
            slope = math.tan(math.radians(field["field_y_deg"]))
            found.append(abs(field["chief_y_mm"] / slope))
        elif field.get("field_y_mm") and afocal and field["chief_m"]:
            found.append(abs(field["field_y_mm"] * field["chief_n"] / field["chief_m"]))
    return [value for value in found if math.isfinite(value)]


def raycrafter_definitions(rows: list[dict], first_order: dict, folder: Path) -> list[dict]:
    """RayCrafter's rows, with a failing focal length set aside where Zemax's own rays give
    RayCrafter's number and not the one Zemax reports.

    Parameters
    ----------
    rows : list of dict
        The verdict rows.
    first_order : dict
        ``effective_focal_length_mm`` and maybe ``f_number``, each with ``raycrafter`` and
        ``zemax``.
    folder : pathlib.Path
        The Zemax output of the system (``fields.csv``, ``system.json``).
    """
    if "effective_focal_length_mm" not in first_order:
        return rows
    implied = focal_lengths_from_rays_mm(folder)
    limit = tolerances.scale_of(tolerances.FIRST_ORDER) / 100
    ours = abs(first_order["effective_focal_length_mm"]["raycrafter"])
    reported = abs(first_order["effective_focal_length_mm"]["zemax"])

    def near(value: float, reference: float) -> bool:
        return abs(value / reference - 1) <= limit

    explained = bool(implied) and all(
        near(ours, value) and not near(reported, value) for value in implied
    )
    if explained and "f_number" in first_order:
        # The f-number is the focal length over the beam: it must differ by the same factor.
        f_number = first_order["f_number"]
        explained = near(f_number["raycrafter"] / f_number["zemax"], ours / reported)
    if not explained:
        return rows
    values = ", ".join(f"{value:.4g}" for value in implied)
    note = f"{PARENT_FOCAL_LENGTH} ({values} mm)"
    return [
        set_aside(entry) | {"note": with_detail(note, entry["note"].replace(DETAIL_MARK, ". "))}
        if entry["label"].startswith("Focal length") and entry["result"] == "fail"
        else entry
        for entry in rows
    ]


def divergence_definitions(rows: list[dict]) -> list[dict]:
    """RayCrafter's divergence rows of collimated light, with a row that is not a match set aside
    as a different definition where its like-for-like row does not fail and the definition
    accounts for the whole difference (evaluation #270).

    The like-for-like row applies RayCrafter's definition to Zemax's own rays (and RayCrafter's at
    the same pupil points), so it differs from Zemax only by the rays. It does not show that the
    definition is the whole difference: that is its ``definition_leftover``, what is left once
    Zemax's operand is taken over to RayCrafter's definition by the two definitions' ratio on
    Zemax's own rays, which must be within a match (``tolerances.RMS_SPOT``). If the like-for-like
    row fails, or the leftover is larger, the row stays scored and its note says that only part of
    the difference is a different meaning. A row that matches, or has no like-for-like row or no
    leftover (an older analysis), is left as it is.
    """
    by_label = {entry["label"]: entry for entry in rows}

    def judged(entry: dict) -> dict:
        if entry["result"] not in ("partial", "fail") or entry["label"] not in DIVERGENCE_LABELS:
            return entry
        partner = by_label.get(entry["label"] + SAME_RAYS_SUFFIX)
        if partner is None or partner["result"] not in ORDER:
            return entry
        leftover = partner.get("definition_leftover")
        if leftover is None:
            return entry
        if partner["result"] == "fail":
            return entry | {"note": NOT_ALL + entry["note"]}
        if leftover > tolerances.match_limit(tolerances.RMS_SPOT):
            return entry | {"note": DIVERGENCE_NOT_ALL.format(f"{leftover:.2g} %") + entry["note"]}
        note = DIVERGENCE_DEFINITION.format(f"{leftover:.1g} %")
        detail = entry["note"].replace(DETAIL_MARK, ". ")
        return set_aside(entry) | {"note": with_detail(note, detail)}

    return [judged(entry) for entry in rows]


def galvo_wavefront(rows: list[dict]) -> list[dict]:
    """RayCrafter's rows, with the galvo scan's RMS wavefront set aside as a different definition
    where its like-for-like row, against Zemax's run with the stop on the galvo, is a match
    (evaluation #269).

    The two programs trace the same rays (the RMS spot row matches); only the stop that each
    reference sphere is taken about differs. The like-for-like row's difference is what the
    definition leaves unexplained, so it must be within a match (``tolerances.RMS_WAVEFRONT``)
    for the definition to be the whole difference. If it is not, the row stays scored and its
    note says so. A row that matches, or has no like-for-like row, is left as it is.
    """
    by_label = {entry["label"]: entry for entry in rows}
    partner = by_label.get(STOP_ON_GALVO_LABEL)

    def judged(entry: dict) -> dict:
        if (
            entry["label"] != GALVO_WAVEFRONT_LABEL
            or entry["result"] not in ("partial", "fail")
            or partner is None
            or not math.isfinite(partner.get("delta", math.nan))
        ):
            return entry
        leftover = f"{partner['delta']:.2g}"
        if partner["result"] != "match":
            return entry | {"note": GALVO_WAVEFRONT_NOT_ALL.format(leftover) + entry["note"]}
        note = GALVO_WAVEFRONT_DEFINITION.format(leftover)
        detail = entry["note"].replace(DETAIL_MARK, ". ")
        return set_aside(entry) | {"note": with_detail(note, detail)}

    return [judged(entry) for entry in rows]


def collimated_zernike(rows: list[dict]) -> list[dict]:
    """RayCrafter's rows, with the Zernike terms of collimated light set aside as a different
    definition where its like-for-like row, against Zemax's run with "Afocal Image Space"
    ticked, is a match (evaluation #5).

    Zemax's two runs are of the same file and differ in that setting only, so the like-for-like
    row's difference is what the reference (a plane or a sphere) leaves unexplained. It must be
    within a match (``tolerances.ZERNIKE``) for the reference to be the whole difference. If it is
    not, the row stays scored and its note says so. A row that matches, or has no like-for-like
    row, is left as it is.
    """
    partner = next((entry for entry in rows if entry["label"] == ZERNIKE_AFOCAL_LABEL), None)

    def judged(entry: dict) -> dict:
        if (
            entry["label"] != ZERNIKE_LABEL
            or entry["result"] not in ("partial", "fail")
            or partner is None
            or not math.isfinite(entry.get("delta", math.nan))
            or not math.isfinite(partner.get("delta", math.nan))
        ):
            return entry
        leftover = f"{partner['delta']:.1g}"
        if partner["result"] != "match":
            return entry | {"note": ZERNIKE_PLANE_NOT_ALL.format(leftover) + entry["note"]}
        note = ZERNIKE_PLANE_DEFINITION.format(leftover)
        detail = entry["note"].replace(DETAIL_MARK, ". ")
        return set_aside(entry) | {"note": with_detail(note, detail)}

    return [judged(entry) for entry in rows]
