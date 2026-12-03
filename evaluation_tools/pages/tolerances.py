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
    """

    match: float
    partial: float
    unit: str
    reason: str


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
PUPIL_PATTERN_SHARE = Tolerance(
    3,
    10,
    "% points",
    "The share of each program's own pupil pattern that gets through (127 points against Zemax's "
    "331): sampling an opening's edge moves it by a few points of 127, about 1% each; 10% is an "
    "aperture that one program has and the other lacks.",
)

# ------------------------------------------------------------- spots and focus ---
RMS_SPOT = Tolerance(
    0.1, 2, "%", "Pupil sampling alone moves an RMS spot by about 0.1%; 2% is visible on a plot."
)
RMS_SPOT_THROUGH_FOCUS = Tolerance(
    0.1, 2, "% of the largest", "As RMS_SPOT, relative to the largest spot so that focus counts."
)
BEST_FOCUS = Tolerance(1e-4, 1e-3, "mm", "0.1 µm is within the focus steps Zemax is asked for.")
FIRST_ORDER = Tolerance(
    1e-4, 0.1, "%", "Paraxial quantities have no sampling error; only rounding should differ."
)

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
LIGHT_THROUGH = Tolerance(
    0.01, 0.05, "", "Share of the light through, from sampled rays: 1% is sampling."
)

# Zemax writes infinity as a large number (an exit pupil of a telecentric system: diameter 3e9,
# position 1e10 mm); beyond this, and infinite in the tool, the two agree.
ZEMAX_INFINITY = 1e8
# An exit pupil this close to the image (mm) in both tools is at it: the ratio of two such
# lengths means nothing.
PUPIL_AT_IMAGE_MM = 1e-3

# Where Zemax's RMS spot operand and Zemax's own rays differ by more than this share, the operand
# is not used to score a tool: both numbers are Zemax's, so neither can be the reference.
ZEMAX_SELF_AGREEMENT = 0.1
