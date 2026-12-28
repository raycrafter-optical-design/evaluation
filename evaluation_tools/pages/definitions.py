"""Rows where a tool and Zemax define the quantity differently: shown, with the difference and the
reason, but not counted as match, partial or fail (evaluation #225).

A row is only set aside here if it passes checks, so that this cannot hide a failure:

* its note says how the definitions differ (not that a fault is the cause);
* the tool gave a number (a refusal, or no number, still fails);
* the same quantity is still scored like for like, and does not fail there (if it does, the
  definition is not the whole difference): for Optiland's own analyses by another row of
  the table, for the focal length and the divergence of collimated light by Zemax's own rays, for
  the f-number and the Zernike terms by RayCrafter's definition applied to Zemax's own output,
  for the rays of a telecentric cone by RayCrafter's own rays launched at Zemax's angles, for the
  parts behind a tilted plate by RayCrafter's bench with them where Zemax's output has them.

An analysis that means the same thing as Zemax's stays scored, however it is called:
``FieldCurvature``, and the afocal wavefront, whose sign contradicts Optiland's own default.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from evaluation_tools.from_zemax import zemax_beam
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import (
    ANOTHER_VIEW,
    DEFINITION,
    DETAIL_MARK,
    ORDER,
    detail_of,
    first_order_row,
    row,
    summary_of,
    with_detail,
)
from evaluation_tools.pages.zernike_section import zernike_rows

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

# The galvo scan of a file whose axis carries on through a tilted plate's back face (raycrafter
# #425): the parts behind the plate are to the side of where RayCrafter centres them. The
# like-for-like rows are RayCrafter's bench with those parts moved to where Zemax's own output has
# them (``from_zemax/tilted_plate_axis.py``). The wavefront has a second difference, the phase an
# ideal lens adds (raycrafter #510), so its row also takes Zemax's rule for that.
AUTHORED_GALVO = "As authored: galvo scan"
PLACED_CHIEF_LABEL = "Galvo scan, parts behind the tilted plate placed as in Zemax"
PLACED_WAVEFRONT_LABEL = "Galvo scan, parts placed and ideal lens's phase as in Zemax"
PLATE_LIKE_FOR_LIKE = {
    f"{AUTHORED_GALVO}: {quantity}": f"{placed}: {quantity}"
    for quantity, placed in (
        ("distance of the chief ray from the axis", PLACED_CHIEF_LABEL),
        ("where the chief ray lands (x and y)", PLACED_CHIEF_LABEL),
        ("RMS wavefront", PLACED_WAVEFRONT_LABEL),
    )
}
PLATE_CHIEF_DEFINITION = (
    "The lens behind the tilted plate is not in the same place. The Zemax file's centre line "
    "steps {offset} mm sideways at the plate, and the lens and image are centred on the new line. "
    "RayCrafter keeps them on the line in front of the plate, as in a cage or tube. With them moved to "
    "Zemax's place, the difference is {leftover} (raycrafter #425)"
)
PLATE_WAVEFRONT_DEFINITION = (
    "Two choices differ. The ideal lens is {offset} mm to the side of Zemax's (raycrafter #425), "
    "and Zemax has its own rule for the phase such a lens adds (raycrafter #510). With both as in "
    "Zemax, the difference is {leftover}. With the place alone it is still {place_alone} waves"
)
# Starts the note of such a row where the like-for-like row is not a match ({} is its difference).
PLATE_NOT_ALL = (
    "Only part of the difference is how the programs define it: like for like it is {}. "
)

# The rays of a telecentric cone, from a tissue phantom's emitter: RayCrafter spreads them evenly in
# the sine of their angle, Zemax in the tangent, so the same pupil point is not the same ray. Each
# row here is scored again with RayCrafter's rays launched at Zemax's angles
# (``from_raycrafter/tissue_cones.same_rays``): the label with ``SAME_CONE_SUFFIX``.
SAME_CONE_SUFFIX = ", RayCrafter's rays at Zemax's angles"
CONE_LABELS = (
    "Rays at the image, ray by ray: position",
    "Rays at the image, ray by ray: slope",
    "Ray fans, tangential and sagittal",
    "RMS spot against focus, every field",
    "RMS spot against focus, fields with no ray stopped",
)
CONE_DEFINITION = (
    "A different definition: in a telecentric cone RayCrafter spreads the rays evenly in the sine "
    "of their angle, Zemax in the tangent. With RayCrafter's rays launched at Zemax's angles the "
    "difference is {}"
)
# Starts the note of such a row where the like-for-like row is not a match ({} is its difference).
CONE_NOT_ALL = (
    "Only part of the difference is how the cone is filled: with RayCrafter's rays launched at "
    "Zemax's angles it is still {}. "
)
# The same where that row is a match but does not account for this one ({} says why:
# ``tissue_cone_rows.why_not_explained``, the like-for-like row's ``not_explained``).
CONE_NOT_EXPLAINED = "Not only how the cone is filled: {}. "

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

# The f-number (evaluation #225): Zemax divides the focal length by its whole entrance pupil (or
# gives the angle of the outermost ray), RayCrafter by the beam that gets through. The row the two
# numbers share is split where RayCrafter's is shown to be its definition on Zemax's own output
# (``from_zemax/zemax_beam.py``): the focal length stays counted, and so does the f-number, like for
# like.
FOCAL_LENGTH_AND_F_NUMBER = "Focal length and f-number"
FOCAL_LENGTH = "Focal length"
F_NUMBER = "f-number"
F_NUMBER_LIKE_FOR_LIKE = "f-number, RayCrafter's definition on Zemax's own data"
# The visible note of the f-number row, by the kind of beam ({pupil} and {beam}: the two widths
# in mm, {focal} the focal length in mm, {theirs} and {ours} the two f-numbers, {percent} how far
# apart they are).
F_NUMBER_DEFINITIONS = {
    zemax_beam.GAUSSIAN: (
        "The f-number is the focal length over the beam's width, and the programs take different "
        "widths for the same beam. A laser beam has no hard edge, so the file given to Zemax lets it "
        "through an opening {ratio} times its width. Zemax divides by that opening ({focal} / "
        "{pupil} mm = {theirs}), RayCrafter by the beam's own 1/e² width ({focal} / {beam} mm = "
        "{ours}). The {percent} % is only this choice of width"
    ),
    zemax_beam.CUT: (
        "Same focal length, but apertures cut the beam. Zemax still divides the focal length by "
        "the beam as it was set ({focal} / {pupil} mm = {theirs}). RayCrafter divides it by the "
        "light that gets through, as a circle of the same area ({focal} / {beam} mm = {expected})"
    ),
    zemax_beam.FILLED_STOP: (
        "Same focal length and same stop, but the width of the beam that fills it is worked out "
        "differently. Zemax uses the simplified (paraxial) lens formula: {focal} / {pupil} mm = "
        "{theirs}. RayCrafter uses the width that real rays need: {focal} / {beam} mm = {ours}. "
        "Zemax's own real rays need that width too"
    ),
}
F_NUMBER_WORKING_DEFINITION = (
    "Same focal length and same beam. Zemax's Working F/# ({theirs}) comes from the angle of the "
    "outermost ray at the image. RayCrafter's f-number is the focal length over the width of the "
    "beam ({focal} / {beam} mm = {ours}). Zemax's own rays have that width too"
)
F_NUMBER_NOTE_DETAIL = (
    "Both numbers in the brackets are Zemax's: its focal length, and the beam's width {how}. "
    "Zemax's printed f-number is what its own definition gives, to rounding."
)
WIDTH_FROM = {
    zemax_beam.GAUSSIAN: (
        "at 1/e² (14 %) of the intensity in its middle, from the apodization factor in the file it "
        "traced"
    ),
    zemax_beam.CUT: (
        "from its own rays, taken back through the apertures of the file it saved to find the edge "
        "of the light between them"
    ),
    zemax_beam.FILLED_STOP: "from its outermost real ray at the first surface",
}
F_NUMBER_LIKE_FOR_LIKE_NOTE = (
    "RayCrafter's f-number ({ours}) against its own definition worked out from Zemax's output "
    "alone ({expected}): the difference is what the different definition leaves unexplained"
)
# Starts the note of the row that stays counted because the definition is not the whole difference.
F_NUMBER_NOT_ALL = (
    "Only part of the difference is a different definition (Zemax divides by {pupil} mm, its "
    "whole entrance pupil, RayCrafter by the light that gets through): with RayCrafter's "
    "definition, Zemax's own data give {expected}, and RayCrafter's {ours} is still {leftover} % "
    "off. "
)

# The Zernike terms of a Gaussian beam (evaluation #303): Zemax fits them over its whole entrance
# pupil, RayCrafter over the beam's 1/e² circle.
ZERNIKE_SAME_CIRCLE_LABEL = "Zernike terms Z2 to Z21, Zemax's taken over to RayCrafter's circle"
ZERNIKE_CIRCLE_DEFINITION = (
    "Same wavefront, described inside two different circles. Zernike terms give a wavefront's "
    "shape inside a circle, so a wider circle gives other numbers. Zemax's circle is the whole "
    "{pupil} mm opening in the file it was given, RayCrafter's the laser beam's own 1/e² width, "
    "{beam} mm. Inside the same circle, all terms agree to within {leftover} waves (evaluation #303)"
)
ZERNIKE_SAME_CIRCLE_NOTE = (
    "The same comparison on one circle, RayCrafter's: Zemax's printed terms describe one "
    "wavefront, which is read inside the smaller circle and fitted again there"
)
# Starts the note of that row where the like-for-like row is not a match ({} is its difference).
ZERNIKE_CIRCLE_NOT_ALL = (
    "Only part of the difference is the size of the circle: taken over to RayCrafter's circle, "
    "Zemax's terms are still {} waves apart. "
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


def tilted_plate_axis(rows: list[dict]) -> list[dict]:
    """RayCrafter's rows, with those of a galvo scan behind a tilted plate set aside as a different
    definition where the like-for-like row, RayCrafter's parts placed as Zemax has them, is a
    match (raycrafter #425, #510).

    The parts are moved by the distance Zemax's own surfaces give, not by the difference, so
    whatever else is wrong with a ray stays in the like-for-like row. Each quantity is judged by
    its own: if that is not a match, the row stays scored and its note says so. A row that fails
    outright (a ray that one program blocks and the other does not) is no matter of definition and
    stays a Fail. A row that matches, or has no like-for-like row, is left as it is.
    """
    by_label = {entry["label"]: entry for entry in rows}

    def judged(entry: dict) -> dict:
        partner = by_label.get(PLATE_LIKE_FOR_LIKE.get(entry["label"]))
        if (
            partner is None
            or entry["result"] not in ("partial", "fail")
            or math.isinf(entry.get("fail_ratio", 0.0))
            or not math.isfinite(entry.get("delta", math.nan))
            or not math.isfinite(partner.get("delta", math.nan))
        ):
            return entry
        if partner["result"] != "match":
            return entry | {"note": PLATE_NOT_ALL.format(partner["difference"]) + entry["note"]}
        text = (
            PLATE_WAVEFRONT_DEFINITION
            if partner["label"].startswith(PLACED_WAVEFRONT_LABEL)
            else PLATE_CHIEF_DEFINITION
        )
        note = text.format(leftover=partner["difference"], **partner["placed"])
        return set_aside(entry) | {
            "note": with_detail(note, entry["note"].replace(DETAIL_MARK, ". "))
        }

    return [judged(entry) for entry in rows]


def telecentric_cones(rows: list[dict]) -> list[dict]:
    """RayCrafter's rows, with those of a telecentric cone's rays (``CONE_LABELS``) set aside as a
    different definition where the like-for-like row, RayCrafter's rays at Zemax's own angles, is
    a match.

    The like-for-like row's difference is what the spread of the rays leaves unexplained, so it
    must be within a match for the spread to be the whole difference. Nor may one program stop a
    ray the other lets through there, and the rays it launches must give RayCrafter's own numbers
    if spread as RayCrafter spreads them (``not_explained``). If any of this fails, the row stays
    scored and its note says so. A row that matches, or has no like-for-like row, is left as it is.
    """
    by_label = {entry["label"]: entry for entry in rows}

    def judged(entry: dict) -> dict:
        partner = by_label.get(entry["label"] + SAME_CONE_SUFFIX)
        if (
            entry["label"] not in CONE_LABELS
            or entry["result"] not in ("partial", "fail")
            or partner is None
            or not math.isfinite(entry.get("delta", math.nan))
            or not math.isfinite(partner.get("delta", math.nan))
        ):
            return entry
        if partner["result"] != "match":
            return entry | {"note": CONE_NOT_ALL.format(partner["difference"]) + entry["note"]}
        if partner.get("not_explained"):
            why = CONE_NOT_EXPLAINED.format(partner["not_explained"])
            return entry | {"note": why + entry["note"]}
        note = CONE_DEFINITION.format(partner["difference"])
        detail = entry["note"].replace(DETAIL_MARK, ". ")
        return set_aside(entry) | {"note": with_detail(note, detail) if detail else note}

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


def replaced(rows: list[dict], label: str, instead: list[dict]) -> list[dict]:
    """The rows, with others in the place of the one with this label."""
    return [new for entry in rows for new in (instead if entry["label"] == label else [entry])]


def f_number_definition(rows: list[dict], first_order: dict, folder: Path) -> list[dict]:
    """RayCrafter's rows, with an f-number that differs from Zemax's only by definition set aside,
    and the focal length and the f-number, like for like, counted in rows of their own.

    It is set aside only if Zemax's printed number is what Zemax's definition gives on Zemax's own
    numbers, and RayCrafter's is what RayCrafter's definition gives on Zemax's own output
    (``zemax_beam.raycrafter_definition_beam``): to within a match (``tolerances.FIRST_ORDER``,
    0.01 %), as nothing but rounding should be left. If more is left, the shared row stays counted,
    its note says so, and the like-for-like row is another view of it.

    A row that matches, or whose f-number Zemax's output cannot show, is left as it is.

    Parameters
    ----------
    rows : list of dict
        The verdict rows.
    first_order : dict
        ``effective_focal_length_mm`` and maybe ``f_number``, each with ``raycrafter`` and
        ``zemax`` (``f_number`` maybe with ``zemax_basis``: "image_space" or "working").
    folder : pathlib.Path
        The Zemax output of the system.
    """
    shared = next((each for each in rows if each["label"] == FOCAL_LENGTH_AND_F_NUMBER), None)
    pair = first_order.get("f_number")
    if shared is None or shared["result"] not in ("partial", "fail") or not pair:
        return rows
    ours, theirs = pair["raycrafter"], pair["zemax"]
    if ours is None or not math.isfinite(ours):
        return rows
    basis = pair.get("zemax_basis", "image_space")
    match = tolerances.match_limit(tolerances.FIRST_ORDER)  # %
    try:
        beam = zemax_beam.raycrafter_definition_beam(folder)
        misprint = 100 * zemax_beam.zemax_f_number_is_as_defined(folder, theirs, basis)
    except zemax_beam.NotKnown:
        return rows
    if misprint > match:
        return rows

    leftover = 100 * abs(ours / beam.f_number - 1)
    values = {
        "focal": f"{beam.focal_length_mm:.5g}",
        "pupil": f"{beam.pupil_diameter_mm:.5g}",
        "beam": f"{beam.diameter_mm:.5g}",
        "ratio": f"{beam.pupil_diameter_mm / beam.diameter_mm:.3g}",
        "theirs": f"{theirs:.5g}",
        "ours": f"{ours:.5g}",
        "expected": f"{beam.f_number:.5g}",
        "leftover": f"{leftover:.2g}",
        "percent": f"{100 * abs(ours / theirs - 1):.3g}",
    }
    like_for_like = row(
        F_NUMBER_LIKE_FOR_LIKE,
        leftover,
        tolerances.FIRST_ORDER,
        F_NUMBER_LIKE_FOR_LIKE_NOTE.format(**values),
    )
    if leftover > match:
        detail = shared["note"].replace(DETAIL_MARK, ". ")
        note = with_detail(F_NUMBER_NOT_ALL.format(**values).strip(), detail)
        kept = replaced(rows, FOCAL_LENGTH_AND_F_NUMBER, [shared | {"note": note}, like_for_like])
        return another_view(kept, {F_NUMBER_LIKE_FOR_LIKE: FOCAL_LENGTH_AND_F_NUMBER})

    text = F_NUMBER_WORKING_DEFINITION if basis == "working" else F_NUMBER_DEFINITIONS[beam.kind]
    how = F_NUMBER_NOTE_DETAIL.format(how=WIDTH_FROM[beam.kind])
    focal = first_order["effective_focal_length_mm"]
    return replaced(
        rows,
        FOCAL_LENGTH_AND_F_NUMBER,
        [
            first_order_row(
                FOCAL_LENGTH,
                {"effective_focal_length_mm": ([focal["raycrafter"]], [focal["zemax"]])},
            ),
            set_aside(row(F_NUMBER, 100 * abs(ours / theirs - 1), tolerances.FIRST_ORDER))
            | {"note": with_detail(text.format(**values), how)},
            like_for_like,
        ],
    )


def gaussian_zernike(rows: list[dict], entries: list[dict] | None, reference: Path) -> list[dict]:
    """RayCrafter's rows, with the Zernike terms of a Gaussian beam set aside as a different
    definition where Zemax's own terms, taken over to RayCrafter's circle, match RayCrafter's
    (evaluation #303).

    The size of the circle is read from the file Zemax traced (its apodization factor), never
    from RayCrafter. The like-for-like row's difference is what the size of the circle leaves
    unexplained, so it must be within a match (``tolerances.ZERNIKE``). If it is not, the row
    stays counted and its note says so. A row that matches, or a field with no Gaussian beam wider
    than RayCrafter's circle, is left as it is.

    Parameters
    ----------
    rows : list of dict
        The verdict rows.
    entries : list of dict or None
        ``results["zernike"]`` (``from_raycrafter/zernike_comparison.py``).
    reference : pathlib.Path
        The design's ``Zemax_reference_output``.
    """
    own = next((entry for entry in rows if entry["label"] == ZERNIKE_LABEL), None)
    compared = [entry for entry in entries or [] if "declined" not in entry]
    if own is None or own["result"] not in ("partial", "fail") or not compared:
        return rows
    same_circle, beam = [], None
    for entry in compared:
        listing = reference / entry["source"]
        try:
            beam = zemax_beam.raycrafter_definition_beam(listing.parent.parent)
        except zemax_beam.NotKnown:
            return rows
        if beam.kind != zemax_beam.GAUSSIAN:
            return rows
        radius = beam.diameter_mm / beam.pupil_diameter_mm
        coefficients = zemax.zernike_coefficients(listing)
        theirs = zemax_beam.zernike_on_smaller_circle(coefficients, radius)
        theirs = theirs[: len(entry["raycrafter_waves"])]
        differences = np.abs(np.asarray(entry["raycrafter_waves"]) - theirs)[1:]  # not piston
        same_circle.append(
            entry
            | {
                "zemax_waves": theirs.tolist(),
                "worst_difference_waves": float(differences.max()),
                "worst_term": int(np.argmax(differences)) + 2,
            }
        )
    partner = zernike_rows(same_circle, ZERNIKE_SAME_CIRCLE_LABEL)[0]
    found = f"{ZERNIKE_SAME_CIRCLE_NOTE}. {summary_of(partner['note'])}"
    partner["note"] = with_detail(found, detail_of(partner["note"]))
    leftover = f"{partner['delta']:.2g}"
    if partner["result"] != "match":
        kept = own | {"note": ZERNIKE_CIRCLE_NOT_ALL.format(leftover) + own["note"]}
        rows = replaced(rows, ZERNIKE_LABEL, [kept, partner])
        return another_view(rows, {ZERNIKE_SAME_CIRCLE_LABEL: ZERNIKE_LABEL})
    note = ZERNIKE_CIRCLE_DEFINITION.format(
        pupil=f"{beam.pupil_diameter_mm:.4g}",
        beam=f"{beam.diameter_mm:.4g}",
        leftover=leftover,
    )
    detail = own["note"].replace(DETAIL_MARK, ". ")
    aside = set_aside(own) | {"note": with_detail(note, detail)}
    return replaced(rows, ZERNIKE_LABEL, [aside, partner])
