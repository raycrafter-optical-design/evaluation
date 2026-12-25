"""The MTF worked out from Zemax's own saved rays, where guards allow it: the reference of an MTF
row in place of Zemax's Huygens or FFT MTF (evaluation #265, whose review set the guards; #312,
#263, #275; the operator's decision of 2026-12-25).

Zemax's two MTFs are up to 0.01 from the MTF of the wavefront its own rays carry, on designs where
RayCrafter is within 0.001 of it. The same is done for the Strehl ratio (``converged_strehl.py``).

From Zemax's committed output only. Nothing here uses RayCrafter or Optiland; the frequencies are
the caller's, and the value at one does not depend on the others:

* **the pupil**: every ray of ``rays_at_image.csv`` is followed to the exit-pupil reference sphere
  (``pupil_weight.on_reference_sphere``; centre: the chief ray's image point), which gives the
  direction (l, m) in which its light reaches the image; polynomials in (l, m) go through the rays'
  OPD and pupil coordinates;
* **the brightness**: the light is conserved, so a part of the pupil dl dm holds the light of the
  part dpx dpy of the entrance pupil it comes from: an amplitude ``J^-1/2``, J being
  ``|d(l, m) / d(px, py)|``, times the file's apodization. That is the light through the image
  plane to 1e-5 (raycrafter #199's review), and the weight of the Strehl ratio's reference;
* **the edges**: from the apertures of the file Zemax saved (``zemax_light.py``);
* **the MTF**: the overlap of that pupil with itself, integrated between its edges
  (``pupil_overlap.py``), over the light.

A wrong reference would be worse than Zemax's own, so a field has one only where the guards below
hold; else ``not_computed`` says why, and Zemax's own MTF stays the reference. No guard looks at
RayCrafter's curve or at a verdict. Not seen by any of them, and in neither program: the
diffraction at a rim that is not the stop (raycrafter #581). This MTF, like both programs', takes
each edge as sharp on the reference sphere.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.converged_strehl import (
    amplitude_of,
    field_row,
    system_description,
)
from evaluation_tools.from_zemax.converged_strehl_off_axis import IDEAL_LENS
from evaluation_tools.from_zemax.pupil_overlap import Fineness, Polynomials, Pupil
from evaluation_tools.from_zemax.pupil_weight import on_reference_sphere
from evaluation_tools.from_zemax.zemax_light import Light, NotFollowed, only_clear_apertures

MATCH_LIMIT = 0.005  # of an MTF (``pages/tolerances.MTF.match``; a test holds the two together)

# GUARDS. Numbers are of every field with an MTF here, 2026-12-25.
#
# The image is flat, Zemax could trace every ray, and its MTF is of the rays' own wavelength.
# (Evaluation #265, guard 3: on conic_image_paraboloid_r4's curved image the value was 0.040 off.)
#
# No ideal lens (Zemax's Paraxial surface) off the axis: the phase Zemax adds there does not fit
# its own rays (raycrafter #510). On the axis it does, and there the value was held against a
# diffraction integral that uses no reference sphere, to 0.0004 (evaluation #266).
#
# The light (guard 2). The way back from the image must reach one source: a spread of directions
# (radians) or places (mm) at the object. On the designs it is 1e-15 to 5e-7, and 0.04 or more
# where the way back takes a wrong turn (a 90 degree parabola). Every ray Zemax stopped must be
# stopped, and no other, but for rays within EDGE_MM of an edge, which rounding decides; and so
# must every point of Zemax's Wavefront Map further than one of its cells from an edge.
SOURCE_SPREAD = 1e-5
EDGE_MM = 1e-5
#
# The wavefront (guard 3). The slope of the polynomial through the OPD must give each ray's miss
# at the image: RMS within 1 % of the RMS spot, the review's limit, as 1 % of the slope is 1 % of
# the frequency at which an aberrated MTF falls. A perfect lens's RMS spot is rounding error, so
# below 1 % of the Airy radius a miss is nothing: such a slope is 0.006 waves over the pupil's
# radius. The largest here is 2e-3 of the larger of the two.
SHARE_OF_SPOT = 0.01
SHARE_OF_AIRY = 0.01
#
# The weight (guard 4). With every ray counted the same, as Zemax does, the curve must stay within
# the match limit of this one: else the choice of weight could make or unmake a match by itself.
WEIGHT_DECIDES = MATCH_LIMIT
#
# Not far from focus (raycrafter #440's review). There the MTF ripples between one compared
# frequency and the next, so points that agree say nothing of the curve between them: on two such
# fields a curve right at each of its points was 0.5 to 0.6 wrong between them. A spot of width w
# makes ripples of 1/w cycles/mm, so w times the step must be at most 1. The step is a hundredth of
# the cutoff, as the curves compared are laid out.
STEPS_TO_CUTOFF = 100
RIPPLES_PER_STEP = 1.0
# The reference sphere is taken as flat over the spot. What that leaves out, in waves at the
# farthest ray, moved the MTF by 0.0010 where it was 0.061 (oap_stop_pivot_MPD129, #440's review),
# so 0.02 is worth about 0.0003.
SPHERE_BEND_WAVES = 0.02
# The light is geometrical up to the exit pupil, which fails for one close to the image: at a
# Fresnel number of 3 a value moved by 0.005 with the plane its edge was sharp in
# (immersion_object_under_coverslip, PR #327). Taken to fall as 1 / the number, 30 is worth 0.0005.
FRESNEL_NUMBER = 30.0
#
# Its own convergence: the same value with half as many points again and polynomials two degrees
# higher must be within a tenth of the match limit.
CONVERGED_TO = MATCH_LIMIT / 10

DEGREE = 12  # of the polynomials
FINER_DEGREE = 14
FEWEST_RAYS = 300  # the finer polynomials have 120 terms
FINENESS = Fineness()
FINER = Fineness(lines=600, points=108, scan=1301)
CHECKED_EVERY = 5  # of the frequencies, for the convergence
BEYOND_RIM = 1.02  # pupil radii; past it no ray is followed back, as the pupil ends at 1


class Refused(Exception):
    """A guard refuses: a few words for the row, and the reason in full."""

    def __init__(self, by: str, reason: str) -> None:
        super().__init__(reason)
        self.by, self.reason = by, reason


@dataclass
class FieldRays:
    """One field of a Zemax run: its rays, column by column, and where their light goes."""

    system: dict
    row: dict
    columns: dict[str, np.ndarray]
    stopped: np.ndarray
    directions: np.ndarray  # (l, m) on the reference sphere, from the chief ray's
    wavelength_mm: float  # in the image's medium

    @property
    def misses(self) -> np.ndarray:
        """Where each ray meets the image, from the chief ray (mm)."""
        return np.column_stack(
            [
                self.columns["X"] - self.row["chief_x_mm"],
                self.columns["Y"] - self.row["chief_y_mm"],
            ]
        )

    @property
    def cone(self) -> float:
        """The largest (l, m): the numerical aperture in the image's medium, over its index."""
        return float(np.hypot(*self.directions.T).max())


def mtf_wavelength_um(path: Path) -> float | None:
    """The one wavelength of a ``*_mtf.txt`` ("Data for 0.5500 µm."), None where it has a range."""
    found = re.search(r"Data for ([\d.]+)\s*µm", path.read_text(encoding="utf-8"))
    return float(found.group(1)) if found else None


@lru_cache(maxsize=2)
def _rays_of_run(path: Path) -> dict[float, list[dict]]:
    """The rows of a ``rays_at_image.csv``, by field (some have 60 000)."""
    fields: dict[float, list[dict]] = {}
    for ray in zemax.read_table(path):
        fields.setdefault(ray["field"], []).append(ray)
    return fields


def field_rays(details: Path) -> FieldRays:
    """The rays of a field's folder, refused where the file cannot serve."""
    system, row = system_description(details), field_row(details)
    path = details.parent / "rays_at_image.csv"
    if system is None or row is None or not path.exists():
        raise Refused("no rays", "Zemax's run has no rays at this field")
    image = system["surfaces"][-1]
    if system.get("afocal_image_space"):
        raise Refused("collimated light", "the light leaves collimated")
    if image["radius_mm"] or not image["type"].startswith("Standard"):
        raise Refused("curved image", "the image surface is not flat")
    on_axis = all(row[key] == 0 for key in row if re.match(r"field_[xy]_", key))
    if not on_axis and any(each["type"].startswith(IDEAL_LENS) for each in system["surfaces"]):
        raise Refused(
            "ideal lens",
            "the design has an ideal lens, and off its axis the phase Zemax adds there does not "
            "fit its own rays (raycrafter #510)",
        )
    primary = next(each["wavelength"] for each in system["wavelengths_um"] if each["primary"])
    for name in ("fft_mtf.txt", "huygens_mtf.txt"):
        listing = details / name
        if listing.exists():
            of = mtf_wavelength_um(listing)
            if of is None or not math.isclose(of, primary, abs_tol=6e-5):
                raise Refused("another wavelength", "Zemax's MTF is not of its rays' wavelength")
    rays = _rays_of_run(path).get(row["field"], [])
    if len(rays) < FEWEST_RAYS:
        raise Refused("too few rays", f"Zemax traced only {len(rays)} rays there")
    columns = {
        name: np.array([ray[name] for ray in rays])
        for name in ("px", "py", "X", "Y", "L", "M", "N", "opd", "ErrorCode", "vignetteCode")
    }
    lost = int(np.sum(columns["ErrorCode"] != 0))
    if lost:
        raise Refused("rays lost", f"Zemax could not trace {lost} of its {len(rays)} rays there")
    sphere = on_reference_sphere(rays, row, system)[:, :2]
    if not np.isfinite(sphere).all() or not np.isfinite(columns["opd"]).all():
        raise Refused("rays without data", "Zemax gives no numbers for the rays it stopped")
    chief = np.argmin(np.hypot(columns["px"], columns["py"]))
    return FieldRays(
        system=system,
        row=row,
        columns=columns,
        stopped=columns["vignetteCode"] != 0,
        directions=sphere - sphere[chief],
        wavelength_mm=primary * 1e-3 / abs(image["index"]),
    )


def _apertures(rays: FieldRays, details: Path) -> Light | None:
    """The system's apertures, checked by the way back to the source; None where they cannot be
    followed but no ray is stopped and nothing but clear apertures stands in the way."""
    try:
        light = Light.read(details.parent / "saved_by_zemax.zmx", rays.system)
        points = np.column_stack([rays.columns["X"], rays.columns["Y"], 0 * rays.columns["X"]])
        directions = np.column_stack([rays.columns[name] for name in "LMN"])
        object_mm = rays.system["surfaces"][0]["thickness_mm"]
        with np.errstate(all="ignore"):
            spread = light.source_spread(
                points, directions, math.inf if object_mm is None else object_mm
            )
        if not spread <= SOURCE_SPREAD:
            raise NotFollowed("its rays, taken back, do not come from one source")
        gaps = light.back(points, directions)[0]
    except (NotFollowed, FileNotFoundError) as error:
        if rays.stopped.any() or not only_clear_apertures(rays.system):
            why = "no saved file" if isinstance(error, FileNotFoundError) else str(error)
            raise Refused(
                "edges not known", f"the edges of its light cannot be read from its file ({why})"
            ) from error
        return None
    wrong = int(np.sum(((gaps > 0) == rays.stopped) & (np.abs(gaps) > EDGE_MM)))
    if wrong:
        raise Refused(
            "edges not reproduced",
            f"{wrong} of Zemax's {gaps.size} rays are not stopped as its saved apertures say",
        )
    return light


def _pupil(rays: FieldRays, light: Light | None, degree: int) -> tuple[Pupil, np.ndarray]:
    """The pupil in (l, m), its amplitudes J^-1/2 (the light conserved) and J^-1 (every ray the
    same), and how far each ray's miss is from the slope of the OPD (mm)."""
    px, py = rays.columns["px"], rays.columns["py"]
    in_l, in_m = rays.directions.T
    at_image = np.column_stack([rays.columns[name] for name in ("X", "Y", "L", "M", "N")])
    forward = Polynomials.fit(px, py, np.column_stack([in_l, in_m, at_image]), degree)
    by_x, by_y = forward.slopes(px, py)
    jacobian = by_x[:, 0] * by_y[:, 1] - by_x[:, 1] * by_y[:, 0]
    if jacobian.min() * jacobian.max() <= 0:
        raise Refused("a folded pupil", "its rays cross before the exit-pupil sphere")
    density = np.abs(jacobian)
    try:
        amplitude = amplitude_of(rays.system)(np.hypot(px, py))
    except ValueError as error:  # a Gaussian apodization whose factor the run did not record
        raise Refused("unknown apodization", str(error)) from error
    terms = [rays.columns["opd"], amplitude / np.sqrt(density), amplitude / density]
    wave = Polynomials.fit(in_l, in_m, np.column_stack(terms), degree)
    back = Polynomials.fit(in_l, in_m, np.column_stack([px, py]), degree)
    along_l, along_m = wave.slopes(in_l, in_m)
    slope = np.column_stack([along_l[:, 0], along_m[:, 0]]) * rays.wavelength_mm

    def gap(at_l: np.ndarray, at_m: np.ndarray) -> np.ndarray:
        place = back(at_l, at_m)
        inside = 1.0 - np.hypot(*place.T)
        near = np.flatnonzero(inside > 1.0 - BEYOND_RIM)
        if light is not None and near.size:
            there = forward(*place[near].T)[:, 2:]
            points = np.column_stack([there[:, :2], np.zeros(near.size)])
            inside[near] = np.minimum(inside[near], light.back(points, there[:, 2:])[0])
        return inside

    margin = 0.03 * max(np.ptp(in_l), np.ptp(in_m))
    box = (
        in_l.min() - margin,
        in_l.max() + margin,
        in_m.min() - margin,
        in_m.max() + margin,
    )
    return Pupil(gap, wave, box), np.hypot(*(slope - rays.misses).T)


def _check_map(rays: FieldRays, light: Light | None, details: Path) -> None:
    """Every point of Zemax's Wavefront Map further than one of its cells from an edge must have
    light where the saved apertures let it through, and only there."""
    path = details / "wavefront_map_grid.csv"
    if light is None or not path.exists():
        return
    lit = np.isfinite(zemax.grid(path))
    size = lit.shape[0]
    place = (np.arange(size) - size // 2) / (size / 2 - 1)
    x, y = (each.ravel() for each in np.meshgrid(place, place))
    forward = Polynomials.fit(
        rays.columns["px"],
        rays.columns["py"],
        np.column_stack([rays.columns[name] for name in ("X", "Y", "L", "M", "N")]),
        DEGREE,
    )

    def passes(at_x: np.ndarray, at_y: np.ndarray) -> np.ndarray:
        found = np.hypot(at_x, at_y) < 1.0 - 1e-9  # a point on the rim is on an edge
        near = np.flatnonzero(found)
        there = forward(at_x[near], at_y[near])
        points = np.column_stack([there[:, :2], np.zeros(near.size)])
        found[near] = light.back(points, there[:, 2:])[0] > 0
        return found

    here = passes(x, y)
    settled = np.ones_like(here)
    cell = place[1] - place[0]
    for angle in np.arange(8) * np.pi / 4:
        settled &= passes(x + cell * np.cos(angle), y + cell * np.sin(angle)) == here
    wrong = int(np.sum(settled & (here != lit.ravel())))
    if wrong:
        raise Refused(
            "edges not reproduced",
            f"{wrong} points of Zemax's Wavefront Map are not lit as its saved apertures say",
        )


def _check_wavefront(rays: FieldRays, slope_misses: np.ndarray) -> dict[str, float]:
    """Guard 3 and the guards on the distance from focus; their numbers for the record."""
    misses = rays.misses
    spot_mm = float(np.sqrt(np.sum(np.var(misses, axis=0))))
    airy_mm = 0.61 * rays.wavelength_mm / rays.cone
    slope_mm = float(np.sqrt(np.mean(slope_misses**2)))
    limit_mm = max(SHARE_OF_SPOT * spot_mm, SHARE_OF_AIRY * airy_mm)
    if not slope_mm <= limit_mm:
        raise Refused(
            "OPD and rays differ",
            f"the slope of Zemax's OPD misses its own rays at the image by {1e3 * slope_mm:.2g} um "
            f"(limit {1e3 * limit_mm:.2g})",
        )
    step_per_mm = 2 * rays.cone / rays.wavelength_mm / STEPS_TO_CUTOFF
    ripples = float(np.ptp(misses[~rays.stopped], axis=0).max()) * step_per_mm
    if ripples > RIPPLES_PER_STEP:
        raise Refused(
            "far from focus",
            f"the MTF ripples {ripples:.1f} times between two compared frequencies",
        )
    radius_mm = abs(rays.row["exit_pupil_position_mm"] / rays.row["chief_n"])
    along = np.sum(rays.directions * misses, axis=1)
    bend = float(np.max(along**2)) / (2 * radius_mm * rays.wavelength_mm)
    if bend > SPHERE_BEND_WAVES:
        raise Refused(
            "far from focus", f"the reference sphere bends by {bend:.2g} waves over the spot"
        )
    fresnel = rays.cone**2 * radius_mm / rays.wavelength_mm
    if fresnel < FRESNEL_NUMBER:
        raise Refused(
            "exit pupil near the image", f"the exit pupil's Fresnel number is {fresnel:.2g}"
        )
    return {"slope_miss_of_limit": slope_mm / limit_mm, "ripples_per_step": ripples}


@dataclass
class Prepared:
    """A field whose guards all hold."""

    wavelength_mm: float
    pupil: Pupil
    numbers: dict[str, float]


def _check_value(rays: FieldRays, pupil: Pupil, finer: Pupil) -> dict[str, float]:
    """How far the curves move with every ray counted the same, and with everything finer, over a
    hundred steps to the cutoff: the same frequencies whatever the caller asks for."""
    shifts = 2 * rays.cone * np.arange(STEPS_TO_CUTOFF) / STEPS_TO_CUTOFF
    even, off = 0.0, 0.0
    for along_m in (True, False):
        found = pupil.mtf(along_m, shifts, FINENESS)
        again = finer.mtf(along_m, shifts[::CHECKED_EVERY], FINER)
        even = max(even, float(np.max(np.abs(found[:, 1] - found[:, 0]))))
        off = max(off, float(np.max(np.abs(again - found[::CHECKED_EVERY])[:, 0])))
    if not even <= WEIGHT_DECIDES:
        raise Refused(
            "the weight decides",
            f"counting every ray the same moves the MTF by {even:.4f}, more than the match limit "
            f"{MATCH_LIMIT:g}",
        )
    if not off <= CONVERGED_TO:
        raise Refused("not converged", f"the value is converged only to {off:.1e}")
    return {"converged_to": off, "every_ray_the_same": even}


@lru_cache(maxsize=2)
def _prepared(details: Path) -> Prepared | Refused:
    try:
        rays = field_rays(details)
        light = _apertures(rays, details)
        pupil, slope_misses = _pupil(rays, light, DEGREE)
        numbers = _check_wavefront(rays, slope_misses)
        _check_map(rays, light, details)
        numbers |= _check_value(rays, pupil, _pupil(rays, light, FINER_DEGREE)[0])
        return Prepared(rays.wavelength_mm, pupil, numbers)
    except Refused as refusal:
        return refusal


def exact_mtf(details: Path, frequencies_per_mm: np.ndarray) -> dict:
    """The MTF of Zemax's own rays at a field, or why there is none.

    Parameters
    ----------
    details : pathlib.Path
        The field's folder of Zemax analyses (``field_+0p5_deg``); its parent holds ``fields.csv``,
        ``rays_at_image.csv``, ``system.json`` and ``saved_by_zemax.zmx``.
    frequencies_per_mm : numpy.ndarray
        Cycles/mm on the image.

    Returns
    -------
    dict
        ``tangential`` and ``sagittal`` (arrays, at the frequencies) and the guards' numbers:
        ``converged_to`` (its own error), ``every_ray_the_same`` (how far that weight moves it),
        ``slope_miss_of_limit`` and ``ripples_per_step``; or ``not_computed`` (the reason) and
        ``refused_by`` (it in two or three words).
    """
    prepared = _prepared(details)
    if isinstance(prepared, Refused):
        return {"not_computed": prepared.reason, "refused_by": prepared.by}
    shifts = prepared.wavelength_mm * np.asarray(frequencies_per_mm, dtype=float)
    curves = {
        name: prepared.pupil.mtf(along_m, shifts, FINENESS)[:, 0]
        for name, along_m in (("tangential", True), ("sagittal", False))
    }
    return curves | prepared.numbers
