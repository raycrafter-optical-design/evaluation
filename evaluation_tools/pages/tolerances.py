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
# The phase RayCrafter gives each ray against Zemax's OPD of the same ray (the ideal-lens probe,
# raycrafter #217). Tangential fans are path-independent through an ideal lens, so what is left is
# the polynomial RayCrafter fits to the arriving slopes (raycrafter #233): 1e-5 waves where the
# light is little aberrated (SMOD4.5) and 3e-4 where it carries 18 waves of spherical aberration
# (the probe at 10 deg: 0.0026, 0.0005 and 0.00028 waves with the degree limited to 10, 12 and the
# 16 RayCrafter allows, so it is the fit's convergence, falling with the degree; RayCrafter's own
# fit tolerance, SLOPE_TOLERANCE_MM 1e-7 mm, is 2e-4 waves). The match limit was 1e-4, set before
# that fit existed; it is now lambda/1000, the rounding level of the RMS wavefront rows, which
# the fit stays under. The sagittal fan and all rays carry 0.02 waves at
# SMOD4.5's 10 deg and 0.03 to 0.24 in the probe (the path, not the fit).
OPD_PER_RAY_TANGENTIAL = Tolerance(
    1e-3,
    2e-2,
    "waves",
    "A fan in the plane of the field is path-independent through an ideal lens, so what is left "
    "is RayCrafter's polynomial fit of the arriving slopes (raycrafter #233): up to 3e-4 waves "
    "for 18 waves of spherical aberration at the probe's 10 deg, under lambda/1000, the rounding "
    "level used for the RMS wavefront. The path itself is tested by the sagittal and all-ray rows.",
)
OPD_PER_RAY = Tolerance(
    5e-3,
    2e-2,
    "waves",
    "The per-ray phase of the sagittal fan and of all rays, where the path through an ideal lens "
    "matters: 0.02 waves is what SMOD4.5 leaves at 10 deg (raycrafter #217).",
)
# Zemax's FFT MTF takes the pupil index as linear in the direction cosine (evaluation #86). Where
# its own rays say that is not so (residual above this), the FFT MTF is itself an approximation,
# and RayCrafter's MTF is compared with Zemax's Huygens MTF, which makes no such assumption, with
# the MTF tolerances below (no new tolerance). Only for a design without a Huygens MTF is a
# difference from the FFT MTF Partial, not Fail, as an interim rule (not applied where the field's
# Strehl ratio fails too, ``diffraction_rows.strehl_fails``). A fixed threshold on Zemax's own rays,
# not one that grows with the departure.
PUPIL_MAPPING_UNEVEN = 0.005
# Strehl ratio: where Zemax's reported exit pupil position is positive, its Huygens PSF is read as
# summed over the reference sphere of the opposite sign (evaluation #84) if RayCrafter's PSF with
# that sphere reversed reproduces Zemax's grid better than with the right sign by this factor
# (seen: 10 to 30), and to within STREHL_SIGN_GRID_AGREES of the largest difference over the grid.
STREHL_SIGN_RATIO = 3.0
STREHL_SIGN_GRID_AGREES = 0.01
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
