"""The on-axis Strehl ratio converged from Zemax's own OPD (evaluation #287, #288).

Zemax's Huygens Strehl ratio is not converged: its pupil grid stops half a spacing short of the
rim (#287), and where its Auto setting picks a "planar" integral it is not the OPD on the exit-pupil
reference sphere (#288). Both were reproduced, with Zemax's whole Huygens PSF, and confirmed by
Zemax runs. The operator decided (2026-12-24) that the on-axis Strehl rows are scored against the
Strehl ratio converged from Zemax's own OPD, with Zemax's Huygens figure shown beside it.

This module works that number out from Zemax's committed output only (no RayCrafter):

* the wavefront: Zemax's tangential and sagittal OPD fans (``opd_fan_curves.csv``, waves, on its
  reference sphere), which on the axis of a design of revolution are the same even function of
  the pupil radius. An even polynomial is fitted to them;
* the rim of the light: where Zemax's Wavefront Map (``wavefront_map_grid.csv``) has light. Its
  grid is the one #287 found, points ``k / (N/2 - 1)`` with the rim points kept, so the rim lies
  between the farthest point with light and the nearest without; the middle is taken (the full
  pupil, 1, where it is uncut), and how far the Strehl ratio moves between the two is kept;
* the amplitude: the file's apodization (``system.json``), uniform over Zemax's normalised pupil
  otherwise, times sqrt(J) of the reference sphere, which conserves the light
  (``pupil_weight.py``; raycrafter #580, #583). Zemax's own Strehl ratios count every ray the same; that
  value is kept beside it (``zemax_converged_even_weight``);
* the Strehl ratio: the largest value of the radial diffraction integral

      S(v) = |∫ A(ρ) exp(2πi W(ρ)) J0(v ρ) ρ dρ|² / (∫ A(ρ) ρ dρ)²,

  over v (dimensionless), worked out by Gauss-Legendre quadrature over ρ from 0 to the rim. The
  largest value, as Zemax and RayCrafter read a Strehl ratio (their largest pixel): far from
  focus it is on a ring, not at the centre (#288). v is searched over the geometric spot,
  ``2π max |dW/dρ|``, and a little beyond.

The number is given only where the checks hold, else the reason (``not_computed``): one
wavelength in Zemax's Huygens PSF and an OPD fan at it; both fans, and both halves of each, the
same (the field is round the axis); Zemax's Wavefront Map, at every point with light, the fitted
fan (so the wavefront has no other term); its light a centred disc; and every ray Zemax traced
at the field (``rays_at_image.csv``) either through or stopped by an aperture, none it could not
trace (``ErrorCode``): where rays are lost, the edge of the light is where Zemax's trace breaks
down, not a rim its OPD describes (evaluation #294). These are the guards proposed for the
off-axis fields on raycrafter #465, as they apply on the axis: a field cut by a round aperture is
still a centred disc, whose rim is integrated to; Zemax's fit to its wavefront is checked by its
own map. Nothing here decides a verdict: ``pages/diffraction_rows.py`` does.
"""

from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Callable

import numpy as np
from numpy.polynomial import legendre
from scipy.special import j0

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.pupil_weight import RadialWeight

# The fans and their halves agree to this (waves) on a field round the axis: Zemax prints the fan
# to about 1e-15 waves, and the four halves of an on-axis fan agree to 1e-9 or better wherever
# the design is a body of revolution; a decentred or cylindrical design differs by far more.
FAN_SYMMETRY_WAVES = 1e-6
# The even polynomial (in rho^2, to rho^24) fits the fan to this (waves), else the fan is not
# smooth enough to integrate (a step at a cut rim): 1e-4 waves changes a Strehl ratio by at most
# about 2 pi x 1e-4 x 2, under 0.002 of the 0.005 match limit.
FIT_WAVES = 1e-4
FIT_DEGREE = 12
# Zemax's Wavefront Map agrees with the fitted fan to this (waves) at every point with light,
# after its piston: 0.001 waves of another term would move a Strehl ratio by under (2 pi 0.001)^2,
# 4e-5 (the limit raycrafter #465's review set on Zemax's Zernike fit). A larger departure means
# the wavefront is not the fan's alone (a decentred part). On every on-axis folder with a value
# the departure is at most 1.4e-6 waves (2026-12-25).
MAP_WAVES = 1e-3
# The polynomial for the sphere's directions fits them to this share of the largest: the weight is
# then good to about 1e-3, and a Strehl ratio to far less.
WEIGHT_FIT = 1e-4
QUADRATURE_POINTS = 1000
SEARCH_POINTS = 800


def radial_strehl(
    wave_waves: Callable[[np.ndarray], np.ndarray],
    rim: float = 1.0,
    amplitude: Callable[[np.ndarray], np.ndarray] | None = None,
    points: int = QUADRATURE_POINTS,
) -> dict[str, float]:
    """The Strehl ratio of a wavefront of revolution, converged by quadrature.

    Parameters
    ----------
    wave_waves : callable
        W(ρ), waves, for ρ in pupil radii (the full pupil's radius is 1).
    rim : float
        Where the light ends, in pupil radii (1 for an uncut pupil; less where a rim cuts it).
    amplitude : callable, optional
        A(ρ), the amplitude across the pupil (the apodization); uniform if None.
    points : int
        Gauss-Legendre nodes over 0 to ``rim``.

    Returns
    -------
    dict
        ``strehl`` (the largest value of S(v), as a Strehl ratio is read), ``at_centre`` (S(0))
        and ``peak_v`` (where the largest is, in the dimensionless v of the module docstring; 0
        where it is at the centre).
    """
    nodes, weights = legendre.leggauss(points)
    rho = (nodes + 1.0) * rim / 2.0
    weights = weights * rim / 2.0
    amplitude_values = np.ones_like(rho) if amplitude is None else np.asarray(amplitude(rho))
    wave = np.asarray(wave_waves(rho), dtype=float)
    field = weights * rho * amplitude_values * np.exp(2j * np.pi * wave)
    norm = float(np.sum(weights * rho * amplitude_values)) ** 2

    def strehl_at(v: np.ndarray) -> np.ndarray:
        return np.abs(j0(np.outer(v, rho)) @ field) ** 2 / norm

    at_centre = float(strehl_at(np.array([0.0]))[0])
    slope = np.gradient(wave, rho)  # waves per pupil radius
    reach = 2.0 * np.pi * float(np.max(np.abs(slope))) + 4.0 * np.pi
    grid = np.linspace(0.0, reach, SEARCH_POINTS)
    values = strehl_at(grid)
    best = int(np.argmax(values))
    peak, peak_v = float(values[best]), float(grid[best])
    if best > 0:  # refine about the grid's best point
        fine = np.linspace(grid[best - 1], grid[min(best + 1, grid.size - 1)], 201)
        fine_values = strehl_at(fine)
        peak, peak_v = float(fine_values.max()), float(fine[int(np.argmax(fine_values))])
    if peak <= at_centre:
        peak, peak_v = at_centre, 0.0
    return {"strehl": peak, "at_centre": at_centre, "peak_v": peak_v}


def zemax_map_coordinates(size: int) -> np.ndarray:
    """The pupil coordinate of each row or column of Zemax's Wavefront Map of ``size`` points:
    ``k / (size/2 - 1)``, k from ``-size/2`` (the grid #287 found; the rim points are kept)."""
    return (np.arange(size) - size // 2) / (size / 2 - 1)


def huygens_wavelength_um(path: Path) -> float | None:
    """The one wavelength of a ``huygens_psf.txt`` ("0.5200 µm at 0.0000 mm."), or None where it
    lists more than one (a polychromatic PSF)."""
    found = re.findall(r"([\d.]+)\s*µm at", path.read_text(encoding="utf-8"))
    return float(found[0]) if len(found) == 1 else None


def _same_wavelength(curve_name: str, wavelength_um: float) -> bool:
    """Whether a fan curve ("Tangential: 0.587562") is at the wavelength the Huygens PSF prints
    to four decimals (0.5876); a curve with no wavelength in its name is not."""
    try:
        curve_um = float(curve_name.split(":")[1])
    except (IndexError, ValueError):
        return False
    return math.isclose(curve_um, wavelength_um, abs_tol=6e-5)


def fan_halves(path: Path, wavelength_um: float) -> list[tuple[np.ndarray, np.ndarray]] | None:
    """The four halves (ρ ≥ 0, W) of the tangential and sagittal OPD fans at a wavelength, the
    negative halves turned over; None if the file has no fan at that wavelength."""
    halves = []
    curves = zemax.curves(path)
    for kind in ("Tangential", "Sagittal"):
        curve = next(
            (
                values
                for name, values in curves.items()
                if name.startswith(kind) and _same_wavelength(name, wavelength_um)
            ),
            None,
        )
        if curve is None:
            return None
        x, w = curve
        for side in (1.0, -1.0):
            keep = side * x >= -1e-12
            order = np.argsort(side * x[keep])
            halves.append((np.abs(x[keep][order]), w[keep][order]))
    return halves


def fan_disagreement(halves: list[tuple[np.ndarray, np.ndarray]]) -> float:
    """The largest difference (waves) between the four halves at the radii where two have light."""
    first_rho, first_w = halves[0]
    largest = 0.0
    for rho, w in halves[1:]:
        if rho.shape != first_rho.shape or not np.allclose(rho, first_rho, atol=1e-9):
            return math.inf
        both = np.isfinite(w) & np.isfinite(first_w)
        if both.any():
            largest = max(largest, float(np.max(np.abs(w[both] - first_w[both]))))
    return largest


def rim_of_light(map_grid: np.ndarray) -> tuple[float, float] | None:
    """Where the light of Zemax's Wavefront Map ends, as (farthest radius with light, nearest
    radius without), in pupil radii; None unless the light is a centred disc (every point inside
    the farthest lit radius lit), e.g. not for an obscured or a square pupil.

    The points on the pupil's own rim (radius 1 to 1e-9) are left out of the test: Zemax lights
    them or not by rounding (a folded design loses two of its 3001), and the pupil ends there.
    Where the light reaches the pupil's rim the result is (at most 1, more than 1).
    """
    if map_grid.shape[0] != map_grid.shape[1]:
        return None
    coordinate = zemax_map_coordinates(map_grid.shape[0])
    x, y = np.meshgrid(coordinate, coordinate)
    radius = np.hypot(x, y)
    lit = np.isfinite(map_grid)
    on_rim = np.abs(radius - 1.0) < 1e-9
    if not (lit & ~on_rim).any():
        return None
    farthest_lit = float(radius[lit & ~on_rim].max())
    dark = radius[~lit & ~on_rim]
    nearest_dark = float(dark.min()) if dark.size else math.inf
    if nearest_dark <= farthest_lit:
        return None
    return farthest_lit, nearest_dark


def rays_zemax_could_not_trace(details: Path) -> int | None:
    """How many of Zemax's rays at the on-axis field (``rays_at_image.csv`` beside the field's
    folder, the rows whose field point is 0, 0) carry an ``ErrorCode``: rays it could not trace
    (a missed surface, total internal reflection), not rays an aperture stops. None where there
    is no such file."""
    path = details.parent / "rays_at_image.csv"
    if not path.exists():
        return None
    rows = zemax.read_table(path)
    if not rows:
        return None
    # the field point's columns are field_x_deg / field_y_deg or field_x_mm / field_y_mm
    x_key = next(key for key in rows[0] if key.startswith("field_x"))
    y_key = next(key for key in rows[0] if key.startswith("field_y"))
    on_axis = [row for row in rows if row[x_key] == 0 and row[y_key] == 0]
    return sum(1 for row in on_axis if row["ErrorCode"] != 0)


def rays_through(details: Path) -> list[dict]:
    """The rays of the on-axis field that reach the image, of ``rays_at_image.csv`` beside the
    field's folder; none where there is no such file."""
    path = details.parent / "rays_at_image.csv"
    field = field_row(details)
    if field is None or not path.exists():
        return []
    return [
        ray
        for ray in zemax.read_table(path)
        if ray["field"] == field["field"] and ray["ErrorCode"] == 0 and ray["vignetteCode"] == 0
    ]


def system_description(details: Path) -> dict | None:
    """The run's ``system.json``: beside the field's folder, or one folder up (a configuration's
    folder); None if there is none."""
    for folder in (details.parent, details.parent.parent):
        if (folder / "system.json").exists():
            return json.loads((folder / "system.json").read_text(encoding="utf-8"))
    return None


def amplitude_of(description: dict) -> Callable[[np.ndarray], np.ndarray]:
    """The amplitude across Zemax's normalised pupil: the square root of
    ``zemax_reference.apodization_intensity`` (exp(-G ρ²) for a Gaussian of factor G)."""
    return lambda rho: np.sqrt(zemax.apodization_intensity(description, rho, np.zeros_like(rho)))


def field_row(details: Path) -> dict | None:
    """The row of ``fields.csv`` a field's folder is of; None if there is none."""
    if not (details.parent / "fields.csv").exists():
        return None
    unit = details.name.rsplit("_", 1)[1]
    for row in zemax.read_table(details.parent / "fields.csv"):
        label = zemax.angle_label(row.get(f"field_y_{unit}", math.nan))
        if details.name == f"field_{label}_{unit}":
            return row
    return None


@lru_cache(maxsize=None)
def converged_axial_strehl(details: Path) -> dict:
    """The Strehl ratio converged from Zemax's own OPD at an on-axis field, or why there is none.

    Parameters
    ----------
    details : pathlib.Path
        The field's folder of Zemax analyses (``field_+0_deg`` or ``field_+0_mm``), with
        ``huygens_psf.txt``, ``opd_fan_curves.csv`` and ``wavefront_map_grid.csv``; its parent
        holds ``system.json``, ``fields.csv`` and ``rays_at_image.csv``.

    Returns
    -------
    dict
        ``zemax_converged_strehl`` (the largest value of the converged PSF, a Strehl ratio),
        ``zemax_converged_even_weight`` (the same with every ray counted the same),
        ``zemax_converged_at_centre``, ``zemax_converged_rim`` (in pupil radii) and
        ``zemax_converged_fit_waves`` (the fit's largest residual); or ``zemax_converged_not_computed``,
        the reason, where a check fails (module docstring).
    """

    def refused(reason: str) -> dict:
        return {"zemax_converged_not_computed": reason}

    huygens = details / "huygens_psf.txt"
    fan_path = details / "opd_fan_curves.csv"
    map_path = details / "wavefront_map_grid.csv"
    if not details.name.startswith("field_+0_"):
        return refused("not on the axis")
    if not (huygens.exists() and fan_path.exists() and map_path.exists()):
        return refused("Zemax made no OPD fan or Wavefront Map at this field")
    wavelength = huygens_wavelength_um(huygens)
    if wavelength is None:
        return refused("Zemax's Huygens PSF is not of one wavelength")
    halves = fan_halves(fan_path, wavelength)
    if halves is None:
        return refused(f"Zemax's OPD fan has no curve at the Huygens PSF's {wavelength} um")
    if fan_disagreement(halves) > FAN_SYMMETRY_WAVES:
        return refused("the OPD fans are not the same in every direction: not round the axis")
    map_grid = zemax.grid(map_path)
    rim_bounds = rim_of_light(map_grid)
    if rim_bounds is None:
        return refused("the light of Zemax's Wavefront Map is not a centred disc")
    farthest_lit, nearest_dark = rim_bounds
    # The rim is between the two; where the light reaches the pupil's own rim, it is that, 1.
    rims = (1.0, 1.0) if nearest_dark > 1.0 else (farthest_lit, nearest_dark)
    rim = sum(rims) / 2
    rho = np.concatenate([half[0] for half in halves])
    wave = np.concatenate([half[1] for half in halves])
    keep = np.isfinite(wave) & (rho <= rims[1] + 1e-9)
    if keep.sum() < 2 * FIT_DEGREE:
        return refused("too few points of the OPD fan have light")
    fit = legendre.Legendre.fit(rho[keep] ** 2, wave[keep], FIT_DEGREE, domain=[0.0, rims[1] ** 2])
    residual = float(np.max(np.abs(fit(rho[keep] ** 2) - wave[keep])))
    if residual > FIT_WAVES:
        return refused(f"an even polynomial fits the OPD fan only to {residual:.1e} waves")
    coordinate = zemax_map_coordinates(map_grid.shape[0])
    x, y = np.meshgrid(coordinate, coordinate)
    lit = np.isfinite(map_grid)
    departure = map_grid[lit] - fit(np.hypot(x[lit], y[lit]) ** 2)
    departure -= np.mean(departure)  # the map's piston
    if float(np.max(np.abs(departure))) > MAP_WAVES:
        return refused(
            f"Zemax's Wavefront Map departs from its OPD fan by {np.max(np.abs(departure)):.1e} "
            "waves: the wavefront is not the fan's alone"
        )
    lost = rays_zemax_could_not_trace(details)
    if lost:
        return refused(
            f"Zemax could not trace {lost} of its rays at this field (ErrorCode): the edge of "
            "its light is not a rim its OPD describes (evaluation #294)"
        )
    description = system_description(details)
    if description is None:
        return refused("no system.json for this run")
    try:
        amplitude = amplitude_of(description)
        amplitude(np.array([0.5]))
    except ValueError as error:  # a Gaussian apodization whose factor the run did not record
        return refused(str(error))
    field, rays = field_row(details), rays_through(details)
    if field is None or len(rays) < FIT_DEGREE:
        return refused("Zemax's run has no rays at this field to weigh the pupil by")
    weight = RadialWeight.fit(rays, field, description)
    if weight.residual > WEIGHT_FIT:  # e.g. an off-axis parabola with a perfect wavefront
        return refused("the rays' places on the exit-pupil sphere are not round the axis")
    if np.min(weight.jacobian(np.linspace(0.0, rims[1], 200))) <= 0:
        return refused("the rays cross one another before the exit-pupil sphere")

    def strehl_to(each_rim: float) -> dict[str, float]:
        return radial_strehl(lambda r: fit(r**2), each_rim, lambda r: amplitude(r) * weight(r))

    result = strehl_to(rim)
    at_bounds = [strehl_to(each)["strehl"] for each in rims]
    return {
        "zemax_converged_strehl": result["strehl"],
        "zemax_converged_even_weight": radial_strehl(lambda r: fit(r**2), rim, amplitude)["strehl"],
        "zemax_converged_at_centre": result["at_centre"],
        "zemax_converged_rim": rim,
        # How far the Strehl ratio moves between the two bounds on the rim (0 for an uncut pupil):
        # the page uses the value only where this is small (pages/diffraction_rows.py).
        "zemax_converged_rim_spread": abs(at_bounds[0] - at_bounds[1]),
        "zemax_converged_fit_waves": residual,
    }
