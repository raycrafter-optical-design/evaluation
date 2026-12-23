"""The tolerances of every verdict against our own Zemax run, each with its reason.

Each quantity has a **scale S**: the smallest difference that matters (one you could measure in the
lab, or that could change which design you pick). Rob's decision on evaluation #160 (2026-12-06):

* **Match** when the largest difference from Zemax is within S / 100 (route a), or within
  ``match``, the two programs' numerical precision (route b, so no row that matched before gets
  worse), or is fully explained by a verified Zemax approximation (route c, ``pages/linear_mapping``).
* **Partial** within S.
* **Fail** beyond S, or when there is no number at all.
* **Zemax unsure** where Zemax's own two methods differ from each other by more than S for the
  row: Zemax cannot referee it (``pages/diffraction_rows``).

S is ``partial`` where a quantity has a fixed one; ``scale_rule`` names the two that depend on the
design (``"airy_radius"`` for ray positions, ``"depth_of_focus"`` for focus and axial positions),
worked out from Zemax's own working f-number and the wavelength (``working_conditions``), with
``partial`` as the fallback where a design has no such beam (an afocal system). A row that is
beyond ``match`` and not route (c) is also flagged "can be improved". The same tolerance is used
for a quantity on every page and for both tools, so that a verdict means the same everywhere.
Change one only with a reason, and have the change reviewed (CLAUDE.md, "Review").

The rows of ``comparison.json`` (the older, per-design tables) carry their own tolerances.
"""

from __future__ import annotations

import contextlib
import math
import sys
from collections.abc import Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Tolerance:
    """How close to Zemax a quantity must be.

    Attributes
    ----------
    match : float
        The two programs' numerical precision: a difference of at most this is a match (route b).
    partial : float
        S, the scale: the largest difference that is a partial match, and a match at S / 100
        (route a). For a quantity with a ``scale_rule`` it is only the fallback for a design
        where the rule cannot be worked out.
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
    scale_rule : str
        "" for a fixed S (``partial``), else how S follows the design: ``"airy_radius"`` (0.61 λ / NA,
        in mm) or ``"depth_of_focus"`` (λ / NA², in mm). Only for tolerances in mm.
    """

    match: float
    partial: float
    unit: str
    reason: str
    floor: float = 0.0
    fail_fraction: float = 0.0
    scale_rule: str = ""


@dataclass(frozen=True)
class WorkingConditions:
    """The beam a design is judged in, from Zemax's own numbers (evaluation #160).

    Attributes
    ----------
    wavelength_um : float
        The primary wavelength, in µm.
    f_number : float
        Zemax's working f-number (image space, real rays); the numerical aperture is
        1 / (2 f-number), which includes the index of the image space.
    """

    wavelength_um: float
    f_number: float

    @property
    def numerical_aperture(self) -> float:
        """The image-space numerical aperture, 1 / (2 f-number)."""
        return 1.0 / (2.0 * self.f_number)


_conditions: WorkingConditions | None = None


def usable_conditions(wavelength_um: object, f_number: object) -> WorkingConditions | None:
    """The conditions for a wavelength (µm) and Zemax's f-number, or None if either is missing,
    not a positive finite number (an afocal system has an infinite or zero f-number), beyond
    f/0.5 (a numerical aperture of 1 is not a beam), or 10000 or more (Zemax's working f-number
    of a collimated beam is 10000)."""
    try:
        wavelength, number = float(wavelength_um), abs(float(f_number))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(wavelength) and math.isfinite(number)) or wavelength <= 0:
        return None
    if number < 0.5 or number >= 1e4:
        return None
    return WorkingConditions(wavelength, number)


@contextlib.contextmanager
def working_conditions(conditions: WorkingConditions | None) -> Iterator[None]:
    """Judge the rows built inside the ``with`` block in these conditions (None: the fallback S)."""
    global _conditions
    saved = _conditions
    _conditions = conditions
    try:
        yield
    finally:
        _conditions = saved


def scale_of(tolerance: Tolerance) -> float:
    """S for a tolerance, in its unit: ``partial``, or the design's Airy radius or depth of focus
    (mm) where the tolerance has a ``scale_rule`` and ``working_conditions`` are set."""
    if not tolerance.scale_rule or _conditions is None:
        return tolerance.partial
    wavelength_mm = _conditions.wavelength_um * 1e-3
    numerical_aperture = _conditions.numerical_aperture
    if tolerance.scale_rule == "airy_radius":
        return 0.61 * wavelength_mm / numerical_aperture
    if tolerance.scale_rule == "depth_of_focus":
        return wavelength_mm / numerical_aperture**2
    raise ValueError(f"unknown scale rule {tolerance.scale_rule!r}")


def match_limit(tolerance: Tolerance) -> float:
    """The largest difference that is a Match: S / 100 (route a) or ``match`` (route b)."""
    return max(tolerance.match, scale_of(tolerance) / 100)


def partial_limit(tolerance: Tolerance) -> float:
    """The largest difference that is a Partial: S, but never less than the Match limit (where a
    design's S is below the numerical precision of its quantity there is no Partial)."""
    return max(scale_of(tolerance), match_limit(tolerance))


# ------------------------------------------------------- the severity of a Fail ---
# Evaluation #225, WP4 (Rob agreed, 2026-12-23): a Fail is a Discrepancy where its difference is
# at most SEVERITY_FACTOR times the row's fail limit S, and a Failure beyond that, or where the
# tool gives no number (or refuses the file) where Zemax gives one. The tier is a label on a Fail,
# never a new verdict: a Fail stays a Fail and is counted as one (``pages/severity.py``).
SEVERITY_FACTOR = 10.0
# A Strehl ratio or an MTF lies between 0 and 1, so its Fail cannot reach many times S: one
# that is more than BOUNDED_FAILURE off is a Failure whatever its ratio to S (Rob, 2026-12-23).
BOUNDED_FAILURE = 0.1
SEVERITY_REASON = (
    "S is the smallest difference that matters. A difference an order of magnitude past it is "
    "visible without careful measurement: obvious in a real system. Between S and ten times S it "
    "takes a careful measurement to see."
)


# ----------------------------------------------------------- the system itself ---
# Evaluation #160: for the quantities of the system itself (read back, not computed: glass index,
# surface positions, prescription, warnings) there is no physical yardstick, so today's limits are
# both route (b) and S.
GLASS_INDEX = Tolerance(
    1e-6,
    1e-4,
    "",
    "Catalogues give indices to about 6 decimals; 1e-4 moves a focus visibly. S is that 1e-4: "
    "no yardstick beyond it, so the limits are unchanged (evaluation #160).",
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
    "The same rays through the same surfaces: 1 nm is rounding. S is the Airy radius, "
    "0.61 λ / NA of the design (Zemax's working f-number and the wavelength): a smaller shift of "
    "a ray cannot be resolved (evaluation #160). 1 µm is the fallback for a beam with no NA.",
    scale_rule="airy_radius",
)
# A footprint diagram's ray limits and largest radius (raycrafter #238), as a share of the largest
# radius Zemax prints. Both programs find a limit from rays on a ring round the rim of the pupil, so
# it is that of the ring's rays, not of the rim's true extreme. RayCrafter's ring is 120 rays with a
# ray on each axis; Zemax's Footprint Diagram text does not say how many it uses. A ring of 60 or
# more rays (a hexapolar grid of 10 rings has 60 on its last) misses an extreme by at most
# 1 - cos(3 deg) = 0.14 % of the radius, so that is the Partial limit. Zemax prints seven
# significant figures (-6.521473E-03), so its rounding is far below the Match limit of 0.01 %: that
# is where the two rings pick the same extreme ray (a beam whose extreme lies on an axis, where both
# rings have a ray). S is that 0.15 %: it is the sampling of the ring, not a physical yardstick
# (evaluation #160).
FOOTPRINT_EXTENT = Tolerance(
    0.01,
    0.15,
    "% of the largest radius",
    "Zemax prints seven significant figures; 0.01 % is where both programs' rings of rays pick "
    "the same extreme ray. A ring of 60 rays or more round the rim misses a limit by at most "
    "1 - cos(3 deg) = 0.14 % of the radius, in either program.",
)
FIELD_ANGLE = Tolerance(
    1e-6,
    1e-3,
    "deg",
    "The beam angle a field given as an image height becomes; 1e-3 deg moves a 20 mm field by "
    "less than 1 µm at f = 50 mm. S is that 1e-3 deg: no yardstick beyond it (evaluation #160).",
)
RAY_DIRECTION = Tolerance(
    1e-9,
    1e-6,
    "",
    "Direction cosines of the same rays; anything above rounding is a mistake. S is 1e-6: no "
    "yardstick beyond rounding, limits unchanged (evaluation #160).",
)
RAY_SLOPE = Tolerance(
    1e-8,
    1e-5,
    "",
    "Slopes (dx/dz, dy/dz) of the same rays. S is 1e-5: no yardstick beyond rounding, limits "
    "unchanged (evaluation #160).",
)
BLOCKED_RAYS = Tolerance(
    0,
    1,
    "%",
    "Every ray stopped by one tool and not the other is a real difference in apertures. S is "
    "1 % of the rays: no yardstick beyond that, limits unchanged (evaluation #160).",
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
    "share that Zemax's grid does not allow (evaluation #59). S is that 2 points: a sampling "
    "limit, not a physical yardstick, limits unchanged (evaluation #160).",
)

# ------------------------------------------------------------- spots and focus ---
# Evaluation #65 (Rob's decision, 2026-12-03): RMS spot rows: differences under 15 nm count as a
# match whatever the percentage. immersion_ideal_lens_into_water: Zemax gives 9.3 nm for a lens
# that is ideal, RayCrafter 0; a percentage of two near-zero sizes says nothing. 15 nm is a
# thousandth of a wavelength of visible light, far below anything a spot is used for. The floor
# is in mm, the unit the spot rows compare in (``rows.spot_row``).
RMS_SPOT = Tolerance(
    0.1,
    10,
    "%",
    "Pupil sampling alone moves an RMS spot by about 0.1%. S is 10 % of the spot: about where an "
    "image looks different (evaluation #160; it was 2 %). A difference under 15 nm is a match "
    "whatever the percentage: of two spots that small, a percentage says nothing (evaluation #65).",
    floor=1.5e-5,
)
# The divergence of collimated light (an afocal image space), compared in urad: as RMS_SPOT, with
# a floor of 0.1 urad, a three-hundredth of the diffraction spread of the narrowest beam compared
# (lambda / D = 0.532 um / 16 mm, 33 urad: scanner_relay_4f_ideal). Of two divergences that small
# (an ideal relay gives 1e-10 urad in RayCrafter), a percentage is only rounding.
DIVERGENCE = Tolerance(
    0.1,
    10,
    "%",
    "As RMS_SPOT, for the RMS angle of collimated light; a difference under 0.1 urad is a match "
    "whatever the percentage: of two divergences that small, a percentage says nothing.",
    floor=0.1,
)
RMS_SPOT_THROUGH_FOCUS = Tolerance(
    0.1, 10, "% of the largest", "As RMS_SPOT, relative to the largest spot so that focus counts."
)
BEST_FOCUS = Tolerance(
    1e-4,
    1e-3,
    "mm",
    "0.1 µm is within the focus steps Zemax is asked for. S is the depth of focus, λ / NA² of the "
    "design (Zemax's working f-number and the wavelength): a smaller shift of focus cannot be "
    "seen (evaluation #160). 1 µm is the fallback for a beam with no NA.",
    scale_rule="depth_of_focus",
)
FIRST_ORDER = Tolerance(
    1e-4,
    1,
    "%",
    "Paraxial quantities have no sampling error; only rounding should differ. S is 1 %: no build "
    "choice turns on less (evaluation #160; it was 0.1 %).",
)
# Evaluation (Rob's decision, 2026-12-03): the f-number is a gross statistic of a system, and a
# difference in its second decimal place is acceptable as Partial. Every design, both tools. The
# match and relative partial thresholds are those of FIRST_ORDER; ``rows.first_order_row`` also
# scores the f-number Partial where its absolute difference is below this.
F_NUMBER_ABSOLUTE_PARTIAL = 0.01

# A light guide's throughput onto a detector (raycrafter #330), against a count of Zemax's own rays
# (``from_raycrafter/light_guide_throughput.py``). Rob's decision of 2026-12-13.
LIGHT_GUIDE_THROUGHPUT = Tolerance(
    0.5,
    2,
    "% points",
    "The share of the guide's light on the detector, RayCrafter's Light delivered against the "
    "share of Zemax's 262144 rays that land on it. Both have a sampling error of about 0.1 to "
    "0.3 points (Zemax's binomial one is 0.1), so 0.5 points is a difference no sampling "
    "explains. S is 2 points: a difference in throughput that size could be measured in the lab "
    "and could change which design you pick.",
)
# The share of the on-axis light a spider and its body let through (raycrafter #393, #418):
# RayCrafter's Bench.psf fraction_through against Zemax's count over a fine grid of rays
# (``from_zemax/zemax_spider.py``, 282762 rays, within 2e-5 of the closed form on the designs).
SPIDER_LIGHT_THROUGH = Tolerance(
    0.1,
    1,
    "%",
    "The share of the light through, relative. Zemax's count is good to about 0.002 %, so 0.1 % "
    "(the check asked of the spider designs) is a difference no sampling of Zemax's explains. "
    "S is 1 %: about what four 1 mm vanes take from a 200 mm beam, so a difference that size "
    "misstates the vanes' loss altogether.",
)
LIGHT_GUIDE_SAME_RAYS = Tolerance(
    0.1,
    1,
    "% of rays",
    "The same rays traced by both programs: the share whose fate (on the detector or not) "
    "differs. A ray that grazes an aperture or the detector's edge may fall on either side "
    "through rounding: 0.1 % of the rays is that. S is 1 %, as for rays stopped by an aperture "
    "(BLOCKED_RAYS): that many differing rays is not rounding, and can move the throughput by "
    "a point.",
)

CUT_BEAM_SIZE = Tolerance(
    1,
    10,
    "%",
    "Different rays in a small opening: Zemax's 10 rings through it give its size to 0.5%. S is "
    "10 % of the size, as for an RMS spot: about where an image looks different (evaluation #160; "
    "it was 2 %).",
)
COLLIMATED_DIVERGENCE = Tolerance(
    1,
    50,
    "µrad",
    "Ideal lenses at the confocal gap leave no divergence; 1 µrad is rounding, and 50 µrad is a "
    "gap wrong by about 0.1 mm here. S is that 50 µrad: no yardstick beyond it, limits unchanged "
    "(evaluation #160).",
)

# ----------------------------------------------------------- wavefront and PSF ---
# Evaluation #74 (Rob's decision, 2026-12-03): the flat 0.01 waves failed wavefronts of tens of
# waves on differences of about 1 % (100mm_TL_biconvex: 0.21 waves of 23; asphere_Edmund67248_
# flipped: 1.1 of 72). Such wavefronts are sensitive to sampling and give no diffraction image
# anyway. A row now fails only beyond max(0.01 waves, 1 % of Zemax's value); the match threshold
# is unchanged, so those rows become Partial, not Match. One tolerance for the quantity, so
# Optiland's RMS wavefront rows use it too (``rows.wavefront_row``). The Zernike rows of both tools
# have ZERNIKE and their per-ray OPD rows OPD_PER_RAY, the same rule against the field's largest
# term and its RMS OPD. (Until evaluation #225 Optiland's kept the flat 0.01 waves.)
RMS_WAVEFRONT = Tolerance(
    1e-3,
    1e-2,
    "waves",
    "λ/1000 is rounding. S is 0.01 waves, which moves the Strehl ratio by about 0.04 near the "
    "diffraction limit (evaluation #160), or 1 % of Zemax's value where that is larger: "
    "wavefronts of tens of waves are sensitive to sampling and give no diffraction image "
    "(evaluation #74).",
    fail_fraction=0.01,
)
# Raycrafter #504 (Rob's decision, 2026-12-22): a Zernike term is part of the wavefront, so its
# rows fail on the RMS wavefront's rule: beyond max(0.01 waves, 1 % of the largest of Zemax's terms
# Z2 to Z21 at that field). A share of each term would be meaningless for the small ones.
ZERNIKE = Tolerance(
    1e-3,
    1e-2,
    "waves",
    "λ/1000 is rounding. S is 0.01 waves, as for the RMS wavefront that the terms make up, or 1 % "
    "of the field's largest Zemax term where that is larger: wavefronts of tens of waves are "
    "sensitive to sampling and give no diffraction image (evaluation #74, raycrafter #504).",
    fail_fraction=0.01,
)
STREHL = Tolerance(
    5e-3,
    5e-2,
    "",
    "Zemax's Huygens PSF prints the Strehl ratio to 3 decimals. S is 0.05, about what a lab "
    "measurement can tell apart (evaluation #160; it was 0.02).",
)
MTF = Tolerance(
    5e-3,
    3e-2,
    "",
    "MTF curves are read off sampled grids. S is 0.03: a good MTF bench is accurate to about "
    "±0.02 (evaluation #160; it was 0.02).",
)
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
    "level used for the RMS wavefront. The path itself is tested by the sagittal and all-ray rows. "
    "S is 0.02 waves, the limit of the per-ray rows (a peak, not an RMS, so no tighter yardstick), "
    "or 1 % of Zemax's own RMS OPD where that is larger, as for the RMS wavefront (evaluation "
    "#160).",
    fail_fraction=0.01,
)
OPD_PER_RAY = Tolerance(
    5e-3,
    2e-2,
    "waves",
    "The per-ray phase of the sagittal fan and of all rays, where the path through an ideal lens "
    "matters: 0.02 waves is what SMOD4.5 leaves at 10 deg (raycrafter #217). S is that 0.02 "
    "(a peak, not an RMS, so no tighter yardstick), or 1 % of Zemax's own RMS OPD where that is "
    "larger, as for the RMS wavefront: an OPD of tens of waves gives no diffraction image "
    "(evaluation #160).",
    fail_fraction=0.01,
)
# Zemax's FFT MTF takes the pupil index as linear in the direction cosine (evaluation #86). Where
# its own rays say that is not so (residual above this), the FFT MTF is itself an approximation,
# and RayCrafter's MTF is compared with Zemax's Huygens MTF, which makes no such assumption, with
# the MTF tolerances below (no new tolerance). Only for a design without a Huygens MTF is a
# difference from the FFT MTF Partial, not Fail, as an interim rule (not applied where the field's
# Strehl ratio fails too, ``diffraction_rows.strehl_fails``). A fixed threshold on Zemax's own rays,
# not one that grows with the departure.
PUPIL_MAPPING_UNEVEN = 0.005
# Zemax's two MTF methods weight the pupil differently, in terms of J = d(L, M) / d(px, py), the
# area of direction-cosine space a unit of the pupil goes to: its FFT MTF gives the pupil index as
# linear in the cosines (a weight J^0), its Huygens MTF gives every ray the same amplitude (J^-1),
# and conservation of energy gives J^-1/2, which RayCrafter's MTF now follows (raycrafter #236).
# A correct RayCrafter therefore lies between the two Zemax curves, and where they are far apart
# no Zemax curve is a reference. The row is "not comparable" (shown with all three curves and the
# numbers, not scored) at a field where BOTH of these hold, RayCrafter lies between the two
# Zemax curves (within MTF_BAND_MARGIN of the band they span: outside it is scored as any difference),
# and the field's Strehl ratio does not fail (``diffraction_rows.strehl_fails``: the band can be
# 0.15 wide, so a wavefront error could leave RayCrafter's MTF inside it; the Strehl ratio sees it):
#  * MTF_METHODS_APART: Zemax's two MTFs differ by more than twice the MTF fail limit. A
#    RayCrafter halfway between them (the energy weighting is the geometric mean) is then outside
#    the limit of both, so a Fail against either says nothing about RayCrafter. Below it a
#    correct RayCrafter could still be within the limit of both, and the row is scored.
#  * PUPIL_DENSITY_SPREAD: the spread (largest over smallest J over the pupil, from Zemax's own
#    rays, ``zemax_reference.pupil_density_spread``) is above this, so that the weighting can
#    explain a gap of MTF_METHODS_APART. The one case where the weighting is shown to be the whole
#    cause is the SMOD objective's axis (ideal lens at NA 0.636; a J^-1 weighting reproduces
#    Zemax's Huygens MTF to 0.004, review of round 4): there the two methods differ by 0.146 at a
#    spread of 2.7, 0.145 per unit of the log of the spread. A gap of 0.04 then needs a spread of
#    exp(0.04 / 0.145) = 1.32; below 1.3 the weighting cannot be what separates the methods, and
#    the difference is RayCrafter's or another effect of Zemax's (the aspheres at 1 deg: spread
#    1.2, methods 0.04 to 0.11 apart, weighting explains about half), so those rows are scored.
# Evaluation #160 made MTF.partial the scale S (0.03, was 0.02); the rule that leaves a field "not
# comparable" keeps its old numbers, so that no field moves in or out of it.
MTF_BAND_MARGIN = 0.02
MTF_METHODS_APART = 2 * MTF_BAND_MARGIN
PUPIL_DENSITY_SPREAD = 1.3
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
    "(raycrafter #142). S is that 5 %: no yardstick beyond the cutoff's own precision, limits "
    "unchanged (evaluation #160).",
)

# -------------------------------------------------------- distortion and field ---
DISTORTION = Tolerance(
    5e-3,
    5e-2,
    "percentage points",
    "Zemax prints distortion to about 4 significant figures. S is 0.05 points: no yardstick "
    "beyond that, limits unchanged (evaluation #160).",
)
FIELD_CURVATURE = Tolerance(
    1e-2,
    0.1,
    "mm",
    "Each tool finds the focus of a fan its own way; 10 µm is within that. S is the depth of "
    "focus, λ / NA² of the design, as for the best focus (evaluation #160); 0.1 mm is the "
    "fallback for a beam with no NA.",
    scale_rule="depth_of_focus",
)
SEIDEL = Tolerance(
    1e-6,
    1e-5,
    "mm",
    "Zemax prints Seidel coefficients to six decimals. S is 1e-5: no yardstick beyond printed "
    "precision, limits unchanged (evaluation #160).",
)
# Raycrafter #232 (part 3), the limit Rob set for the Seidel coefficients of designs with an ideal
# lens: each term within 1 % or 1e-6 mm, whichever is larger. The difference is counted in units
# of that allowance (``seidel_ideal_comparison.difference_in_allowances``), so 1 is the limit.
SEIDEL_IDEAL = Tolerance(
    1.0,
    10,
    "x allowed",
    "Each Seidel term within 1 % or 1e-6 mm, whichever is larger (raycrafter #232): the "
    "difference is counted in those allowances, so 1 is a match. S is 10 allowances: no "
    "yardstick beyond that, limits unchanged (evaluation #160).",
)
# ------------------------------------------------------------------ a tilted plate ---
# Raycrafter #425 (stage 4), the limits Rob set for the check of a plate tilted in a converging
# beam. The widths are of a spot of a few micrometres, so they are compared as percentages; the
# floor is as for RMS_SPOT.
PLATE_SPOT = Tolerance(
    1.0,
    10,
    "%",
    "The RMS radius and the x and y widths of the spot of a tilted plate (raycrafter #425): within "
    "1 % is a match. Both tools trace Zemax's own pupil points, so they agree to 1e-4 % when the "
    "plate is the same; S is 10 %, as RMS_SPOT.",
    floor=1.5e-5,
)
PLATE_SHIFT = Tolerance(
    1e-3,
    1e-2,
    "mm",
    "The chief ray's landing point behind a tilted plate (raycrafter #425): within 1 µm is a "
    "match. The shift of a 2 mm plate at 45 degrees is 670 µm, so 1 µm is 0.15 % of it, and a "
    "sixth of an Airy radius at f/9. S is 10 µm, the width of the spot.",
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


# ------------------------------------------------ surrogates of black-box lenses ---
# Evaluation #33 (Rob's issue, 2026-12): a surrogate fitted to rays through a vendor's black box
# is not the same lens read from the same file, so rounding-level limits do not apply. #33 asks
# for ray metrics within 1e-4 mm and, for wave metrics, Strehl within 0.02 and RMS wavefront within
# 10 % or 0.01 waves (the M1 tolerances). The rows of a black-box page (``pages/blackbox_page.py``)
# use these in place of the shared ones while they are built (``overridden``); the other
# quantities keep the shared limits. Reviewed with the pull request that added them.
# Evaluation #160: the surrogate is judged on the same scale S as the other columns (the Airy
# radius for ray positions, 10 % for the spot); its #33 limits are its route (b), and where its
# own Partial limit is wider than the shared S (waves) that stays its S, so no Partial gets worse.
SURROGATE_WAVES = Tolerance(
    1e-2,
    2e-2,
    "waves",
    "Evaluation #33: wave metrics within 0.01 waves; 0.02 is the per-ray limit used elsewhere.",
)
SURROGATE = {
    "RAY_POSITION": Tolerance(
        1e-4,
        1e-3,
        "mm",
        "Evaluation #33: a surrogate must place rays within 0.1 µm of Zemax's. S is the Airy "
        "radius of the design, as for the other columns (evaluation #160); 1 µm is the "
        "fallback for a beam with no NA.",
        scale_rule="airy_radius",
    ),
    "RAY_DIRECTION": Tolerance(
        1e-6,
        1e-5,
        "",
        "Direction cosines: an error of 1e-6 moves a ray by 0.1 µm over 100 mm, the ray limit "
        "of evaluation #33.",
    ),
    "RAY_SLOPE": Tolerance(
        1e-6,
        1e-5,
        "",
        "Slopes (dx/dz, dy/dz) of a surrogate's rays, as its direction cosines (RAY_DIRECTION): "
        "an error of 1e-6 moves a ray by 0.1 µm over 100 mm, the ray limit of evaluation #33.",
    ),
    "SURFACE_POSITION": Tolerance(
        1e-6, 1e-3, "mm", "The surrogate's planes are placed from Zemax's surfaces: rounding."
    ),
    "ZERNIKE": SURROGATE_WAVES,
    "OPD_PER_RAY": SURROGATE_WAVES,
    "RMS_WAVEFRONT": Tolerance(
        1e-2,
        2e-2,
        "waves",
        "Evaluation #33: within 0.01 waves (or 10 % of Zemax's value, where larger, before it "
        "fails).",
        fail_fraction=0.1,
    ),
    "STREHL": Tolerance(
        2e-2,
        5e-2,
        "",
        "Evaluation #33: within 0.02 of Zemax's Huygens Strehl ratio.",
    ),
    "RMS_SPOT": Tolerance(
        0.1,
        10,
        "%",
        "As the shared RMS spot limit (S 10 %), with a floor of 0.1 µm, the ray limit of "
        "evaluation #33.",
        floor=1e-4,
    ),
}


@contextlib.contextmanager
def overridden(replacements: dict[str, Tolerance]) -> Iterator[None]:
    """Use ``replacements`` (name: tolerance) in place of this module's tolerances for a while.

    The row builders read ``tolerances.NAME`` when they run, so rows built inside the ``with``
    block use the replacements, and every other page keeps the shared ones.
    """
    module = sys.modules[__name__]
    saved = {name: getattr(module, name) for name in replacements}
    try:
        for name, tolerance in replacements.items():
            setattr(module, name, tolerance)
        yield
    finally:
        for name, tolerance in saved.items():
            setattr(module, name, tolerance)
