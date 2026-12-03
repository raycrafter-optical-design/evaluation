"""The tolerances of every verdict against our own Zemax run, each with its reason.

A verdict row is "match" when the largest difference from Zemax is within ``match``, "partial"
within ``partial``, and "fail" beyond (or when there is no number at all). The same tolerance is
used for a quantity on every page, so that a verdict means the same everywhere. Change one only
with a reason, and have the change reviewed (CLAUDE.md, "Review").

The rows of ``comparison.json`` (the older, per-design tables) carry their own tolerances.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tolerance:
    """How close to Zemax a quantity must be.

    Attributes
    ----------
    match, partial : float
        The largest difference that is a match, and the largest that is a partial match.
    unit : str
        The unit of the difference, as the page shows it.
    reason : str
        Why these numbers, for a reader who asks.
    floor : float
        A difference of at most this (in the unit of the values compared, not of ``unit``)
        counts as a match whatever its size relative to Zemax's value; 0 for none.
    fail_fraction : float
        The share of Zemax's own value that a difference may reach before it fails, if that is
        more than ``partial``: a row fails only beyond ``max(partial, fail_fraction * |Zemax|)``.
        The match threshold is unchanged. 0 for none.
    """

    match: float
    partial: float
    unit: str
    reason: str
    floor: float = 0.0
    fail_fraction: float = 0.0


# ----------------------------------------------------------- the system itself ---
GLASS_INDEX = Tolerance(
    1e-6, 1e-4, "", "Catalogues give indices to about 6 decimals; 1e-4 moves a focus visibly."
)
SURFACE_POSITION = Tolerance(
    1e-9, 1e-6, "mm", "The same numbers from the same file; anything above rounding is a mistake."
)
PRESCRIPTION_LENGTH = Tolerance(
    1e-9,
    1e-6,
    "mm",
    "The same numbers written and read back; anything above rounding is a mistake.",
)
PRESCRIPTION_CURVATURE = Tolerance(
    1e-12,
    1e-9,
    "",
    "Curvatures (1/mm) written and read back; anything above rounding is a mistake.",
)
ZEMAX_WARNINGS = Tolerance(
    0, 0, "warnings", "Any warning means Zemax read something other than what was meant."
)

# --------------------------------------------------------------------- rays ---
RAY_POSITION = Tolerance(
    1e-6,
    1e-3,
    "mm",
    "The same rays through the same surfaces: 1 nm is rounding, 1 µm is still far below a pixel.",
)
FIELD_ANGLE = Tolerance(
    1e-6,
    1e-3,
    "deg",
    "The beam angle a field given as an image height becomes; 1e-3 deg moves a 20 mm field by "
    "less than 1 µm at f = 50 mm.",
)
RAY_DIRECTION = Tolerance(
    1e-9, 1e-6, "", "Direction cosines of the same rays; anything above rounding is a mistake."
)
RAY_SLOPE = Tolerance(1e-8, 1e-5, "", "Slopes (dx/dz, dy/dz) of the same rays.")
BLOCKED_RAYS = Tolerance(
    0, 1, "%", "Every ray stopped by one tool and not the other is a real difference in apertures."
)
PUPIL_SHARE_OUTSIDE_BOUNDS = Tolerance(
    0.5,
    2,
    "% points",
    "RayCrafter's share of the light through (its vignetting analysis, rays weighed by area) "
    "against the range that Zemax's rings of rays allow: a hexapolar grid fixes a cut only to "
    "within a ring step, which is the difference between 1 % (100 rings) and 15 % (10 rings). "
    "The difference is how far RayCrafter's share lies outside that range, so any value inside "
    "it is a match. 0.5 points is the sampling of RayCrafter's own share (600 rays); 2 is a "
    "share that Zemax's grid does not allow (evaluation #59).",
)

# ------------------------------------------------------------- spots and focus ---
# Evaluation #65 (Rob's decision, 2026-12-03): RMS spot rows: differences under 15 nm count as a
# match whatever the percentage. immersion_ideal_lens_into_water: Zemax gives 9.3 nm for a lens
# that is ideal, RayCrafter 0; a percentage of two near-zero sizes says nothing. 15 nm is a
# thousandth of a wavelength of visible light, far below anything a spot is used for. The floor
# is in mm, the unit the spot rows compare in (``rows.spot_row``).
RMS_SPOT = Tolerance(
    0.1,
    2,
    "%",
    "Pupil sampling alone moves an RMS spot by about 0.1%; 2% is visible on a plot. A difference "
    "under 15 nm is a match whatever the percentage: of two spots that small, a percentage says "
    "nothing (evaluation #65).",
    floor=1.5e-5,
)
RMS_SPOT_THROUGH_FOCUS = Tolerance(
    0.1, 2, "% of the largest", "As RMS_SPOT, relative to the largest spot so that focus counts."
)
BEST_FOCUS = Tolerance(1e-4, 1e-3, "mm", "0.1 µm is within the focus steps Zemax is asked for.")
FIRST_ORDER = Tolerance(
    1e-4, 0.1, "%", "Paraxial quantities have no sampling error; only rounding should differ."
)
# Evaluation (Rob's decision, 2026-12-03): the f-number is a gross statistic of a system, and a
# difference in its second decimal place is acceptable as Partial. Every design, both tools. The
# match and relative partial thresholds are those of FIRST_ORDER; ``rows.first_order_row`` also
# scores the f-number Partial where its absolute difference is below this.
F_NUMBER_ABSOLUTE_PARTIAL = 0.01

CUT_BEAM_SIZE = Tolerance(
    1,
    2,
    "%",
    "Different rays in a small opening: Zemax's 10 rings through it give its size to 0.5%; 2% is "
    "visible on a plot.",
)
COLLIMATED_DIVERGENCE = Tolerance(
    1,
    50,
    "µrad",
    "Ideal lenses at the confocal gap leave no divergence; 1 µrad is rounding, and 50 µrad is a "
    "gap wrong by about 0.1 mm here.",
)

# ----------------------------------------------------------- wavefront and PSF ---
WAVES = Tolerance(
    1e-3, 1e-2, "waves", "λ/1000 is rounding; λ/100 is well below the λ/14 of a diffraction limit."
)
# Evaluation #74 (Rob's decision, 2026-12-03): the flat 0.01 waves failed wavefronts of tens of
# waves on differences of about 1 % (100mm_TL_biconvex: 0.21 waves of 23; asphere_Edmund67248_
# flipped: 1.1 of 72). Such wavefronts are sensitive to sampling and give no diffraction image
# anyway. A row now fails only beyond max(0.01 waves, 1 % of Zemax's value); the match threshold
# is unchanged, so those rows become Partial, not Match. One tolerance for the quantity, so
# Optiland's RMS wavefront rows use it too (``rows.wavefront_row``). OPD and Zernike rows keep WAVES.
RMS_WAVEFRONT = Tolerance(
    1e-3,
    1e-2,
    "waves",
    "λ/1000 is rounding. A row fails only beyond the larger of λ/100 and 1 % of Zemax's value: "
    "wavefronts of tens of waves are sensitive to sampling and give no diffraction image "
    "(evaluation #74).",
    fail_fraction=0.01,
)
STREHL = Tolerance(5e-3, 2e-2, "", "Zemax's Huygens PSF prints the Strehl ratio to 3 decimals.")
MTF = Tolerance(5e-3, 2e-2, "", "MTF curves are read off sampled grids; 0.02 is visible on a plot.")
MTF_CUTOFF = Tolerance(
    2,
    5,
    "%",
    "Zemax's curve fades into its tail, so its cutoff, interpolated to where the curve reaches "
    "nothing between two samples, is good to about 1 % (a frequency step is 0.5 %). A cutoff that "
    "is of the whole cone, not of the light a rim lets through, is out by tens of percent "
    "(raycrafter #142).",
)

# -------------------------------------------------------- distortion and field ---
DISTORTION = Tolerance(
    5e-3, 5e-2, "percentage points", "Zemax prints distortion to about 4 significant figures."
)
FIELD_CURVATURE = Tolerance(
    1e-2, 0.1, "mm", "Each tool finds the focus of a fan its own way; 10 µm is within that."
)
SEIDEL = Tolerance(1e-6, 1e-5, "mm", "Zemax prints Seidel coefficients to six decimals.")
# Zemax writes infinity as a large number (an exit pupil of a telecentric system: diameter 3e9,
# position 1e10 mm); beyond this, and infinite in the tool, the two agree.
ZEMAX_INFINITY = 1e8
# An exit pupil this close to the image (mm) in both tools is at it: the ratio of two such
# lengths means nothing.
PUPIL_AT_IMAGE_MM = 1e-3

# Where Zemax's RMS spot operand and Zemax's own rays differ by more than this share, the operand
# is not used to score a tool: both numbers are Zemax's, so neither can be the reference.
ZEMAX_SELF_AGREEMENT = 0.1
