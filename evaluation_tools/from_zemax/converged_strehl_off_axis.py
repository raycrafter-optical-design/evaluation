"""The Strehl ratio converged from Zemax's own OPD at an off-axis field, where guards allow it
(evaluation #275; raycrafter #465, its finding and independent review).

The reason is the on-axis one (``converged_strehl.py``, evaluation #287): Zemax's Huygens PSF is
summed over a pupil grid whose outer half spacing is left out. Off the axis the wavefront is
steepest at the rim, so the Huygens Strehl ratio is 0.004 to 0.014 high on the refractors. The
wavefront is not round there, so it is taken from Zemax's Zernike fit, not from its fans.

From Zemax's committed output only (no RayCrafter):

* the wavefront W: the 37 terms of ``zernike_standard.txt``, waves, over the whole pupil;
* the direction u of each wavelet: every ray of ``rays_at_image.csv`` is followed to the
  exit-pupil reference sphere (centre: the chief ray's image point; radius: from the exit pupil
  position of ``fields.csv``), and a polynomial in the pupil coordinates is fitted to them. Where
  the light leaves collimated the PSF is over angle, and the ray's place across the beam takes
  the place of u;
* the PSF at a point r of the image: ``|sum A exp(-2 pi i W) exp(+2 pi i n u.r / wavelength)|²``
  over ``(sum A)²``, by quadrature over the pupil. A is the file's apodization, uniform
  otherwise, and n the index of the image surface's own medium, in which Zemax gives the rays;
* the Strehl ratio: the brightest of Zemax's own Huygens pixels, as Zemax and RayCrafter read it,
  and, beside it, the peak between the pixels.

A wrong reference would be worse than an unconverged one, so the value is given only where five
guards hold (``GUARDS`` below, each limit with its reason), else ``zemax_converged_not_computed``
says why and the page keeps Zemax's Huygens figure. The third is the strongest: the same sum, on
the pupil grid #287 found, must give Zemax's whole Huygens PSF back with no free parameter.
Zemax's Auto setting sums its rays either over the reference sphere or over a plane (#288), so
either of the two sums may give it back (``planar_sum``); the converged value is the sphere's
in both cases. The guard cannot see the outer half spacing, which that grid leaves out; there the
Zernike fit was checked against the OPD of Zemax's own rays, 60 or more of them on the rim
(within 1e-4 waves on 37 of the 40 fields, 5e-3 at most, on Cousa;
``tests/test_unit/test_converged_strehl_off_axis.py``).
Zemax's Wavefront Map is no check off the axis: it is drawn in the shape of the exit pupil, so its
points are not pupil coordinates (twinkle_scan_lens at 11 deg: x is 1.0037 times larger, which
makes 0.0024 waves; with that put right it is the Zernike fit to 5e-8).

Guard (c) counts every ray the same, as Zemax's Huygens PSF does. The converged value itself
conserves the light: each part of the pupil counts by sqrt(J) of the reference sphere
(``pupil_weight.py``, raycrafter #580, #583); the value with every ray the same is kept beside it.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

import numpy as np
from numpy.polynomial import legendre
from scipy.optimize import minimize

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.converged_strehl import (
    amplitude_of,
    field_row,
    huygens_wavelength_um,
    system_description,
)
from evaluation_tools.from_zemax.pupil_weight import Directions, wavelet_directions

# GUARDS (raycrafter #465's review; the numbers are of every off-axis field here, 2026-12-25).
# (a) No ray of the field stopped or lost. The sum is over the whole pupil, and Zemax's output does
#     not say where a rim cuts it: on cut fields the full-pupil value is up to 0.42 from Zemax's.
# (b) Zemax's own RMS fit error (waves). The one refractor above it (refractor_achromat_12in_f4,
#     4.2e-3) has a value 0.0024 from that of a better fit, so 1e-3 is worth about 0.0006, an
#     eighth of the 0.005 match limit.
ZERNIKE_FIT_WAVES = 1e-3
# (c) The rule gives Zemax's Huygens grid back, summed over the reference sphere or, as Zemax may
#     (#288), over a plane (``planar_sum``): the RMS over the grid, as a share of its peak, and
#     the peak itself (a Strehl ratio). On the refractors the rule leaves 2e-5 to 6e-5, and the
#     rival rules (the rim kept, or a whole spacing left out) 5e-4 to 2e-3, so 3e-4 tells them
#     apart; on every accepted field the rule is nearer than both. The peak is what is scored:
#     1e-3 is a fifth of the match limit and Zemax's last printed digit.
GRID_RMS_OF_PEAK = 3e-4
GRID_PEAK = 1e-3
# (d) The largest over the smallest J = |d u / d(px, py)|. Zemax's PSF gives every ray the same
#     weight, the converged value and RayCrafter sqrt(J): below 1.05 they are at most 0.0016 apart
#     (asphere_AL2550G, spread 1.04), a third of the match limit. Above it the weight decides:
#     fold_SMOD45 (2.9 to 3.2) moves by up to 0.008 and SMOD4.5 by 0.038, so a difference of
#     RayCrafter's could not be told from the weight's (raycrafter #199).
DENSITY_SPREAD = 1.05
# (e) No ideal lens (Zemax's Paraxial surface) in the design. Off its axis the phase Zemax adds at
#     one does not fit the directions of Zemax's own rays (raycrafter #510), so its OPD is no
#     referee: on fold_SMOD45 at 10 deg it gives 0.305, the phase that fits its rays 0.354, and
#     RayCrafter 0.354 (raycrafter #199). Guard (c) cannot see this, as Zemax's Huygens PSF is
#     summed from the same OPD. On the axis the two phases are the same, so no guard is needed.
IDEAL_LENS = "Paraxial"

FEWEST_RAYS = 60  # it has 45 terms
RADII, ANGLES = 60, 128  # quadrature; 110 x 220 moves no accepted value by more than 1e-13
CHUNK = 12000  # pupil points summed at once, to bound the memory

Wave = Callable[[np.ndarray, np.ndarray], np.ndarray]


def zernike_term(noll: int) -> tuple[int, int, str]:
    """The radial order n, the azimuthal order m and the kind ("cos", "sin", or "" for m = 0) of
    Zemax's Standard Zernike term ``noll`` (1 is piston), Noll's order."""
    n = math.ceil((math.sqrt(8 * noll + 1) - 3) / 2)
    place = noll - n * (n + 1) // 2 - 1
    m = [m for m in range(n % 2, n + 1, 2) for _ in range(1 if m == 0 else 2)][place]
    return n, m, "" if m == 0 else ("cos" if noll % 2 == 0 else "sin")


def zernike_wave(coefficients: np.ndarray) -> Wave:
    """W(px, py) in waves from Zemax's Standard Zernike coefficients (waves)."""

    def wave(px: np.ndarray, py: np.ndarray) -> np.ndarray:
        rho, angle = np.hypot(px, py), np.arctan2(py, px)
        total = np.zeros_like(rho)
        for noll, coefficient in enumerate(coefficients, start=1):
            if coefficient == 0:
                continue
            n, m, kind = zernike_term(noll)
            radial = sum(
                (-1) ** s
                * math.factorial(n - s)
                / (
                    math.factorial(s)
                    * math.factorial((n + m) // 2 - s)
                    * math.factorial((n - m) // 2 - s)
                )
                * rho ** (n - 2 * s)
                for s in range((n - m) // 2 + 1)
            )
            turn = {"": 1.0, "cos": np.cos(m * angle), "sin": np.sin(m * angle)}[kind]
            scale = math.sqrt((n + 1) * (1 if m == 0 else 2))
            total = total + coefficient * scale * radial * turn
        return total

    return wave


@dataclass
class HuygensGrid:
    """Zemax's Huygens PSF: its values, its pixels' places (mm, or radians for an angle), and how
    many points its pupil grid has across."""

    values: np.ndarray
    x: np.ndarray
    y: np.ndarray
    pupil_points: int

    @classmethod
    def read(cls, details: Path) -> HuygensGrid:
        """From ``huygens_psf_grid.csv`` and the header of ``huygens_psf.txt`` (um or mr)."""
        text = (details / "huygens_psf.txt").read_text(encoding="utf-8")

        def numbers(pattern: str) -> list[float]:
            return [float(value) for value in re.search(pattern, text).groups()]

        values = zemax.grid(details / "huygens_psf_grid.csv")
        (width,) = numbers(r"Data area is ([\d.]+) by")
        (pupil_points,) = numbers(r"Pupil grid size: (\d+)")
        centre_x, centre_y = numbers(r"Center point is: (\d+), (\d+)")  # the chief ray, from 1
        step = width / values.shape[1] * 1e-3
        x = (np.arange(values.shape[1]) + 1 - centre_x) * step
        y = (np.arange(values.shape[0]) + 1 - centre_y) * step
        return cls(values, x, y, int(pupil_points))


def psf(
    points: tuple[np.ndarray, np.ndarray, np.ndarray],
    wave: Wave,
    directions: Directions,
    wavelength_mm: float,
    x: np.ndarray,
    y: np.ndarray,
) -> np.ndarray:
    """The PSF (1 at a perfect peak) on the grid of ``x`` and ``y``, rows in y, summed over the
    pupil points (px, py, weight); ``wavelength_mm`` is the one in the image's medium."""
    px, py, weight = points
    field = np.zeros((y.size, x.size), dtype=complex)
    for start in range(0, px.size, CHUNK):
        part = slice(start, start + CHUNK)
        towards = directions(px[part], py[part])
        source = weight[part] * np.exp(-2j * np.pi * wave(px[part], py[part]))
        rows = np.exp(2j * np.pi / wavelength_mm * np.outer(y, towards[:, 1]))
        columns = np.exp(2j * np.pi / wavelength_mm * np.outer(x, towards[:, 0]))
        field += (rows * source) @ columns.T
    return np.abs(field) ** 2 / np.sum(weight) ** 2


def zemax_pupil_grid(size: int) -> tuple[np.ndarray, np.ndarray]:
    """The points Zemax's Huygens PSF sums over (#287): spacing 1 / (size/2 - 1) of the pupil's
    radius, without those within half a spacing of the rim."""
    step = 1.0 / (size / 2 - 1)
    x, y = np.meshgrid(*[(np.arange(size) - size // 2) * step] * 2)
    inside = np.hypot(x, y) <= 1.0 - step / 2 + 1e-12
    return x[inside], y[inside]


def planar_sum(
    rays: list[dict], field: dict, system: dict, wave: Wave, wavelength_um: float
) -> tuple[Wave, Directions]:
    """The wavefront and directions of Zemax's "planar" Huygens integral (evaluation #288), for
    light that comes to a focus.

    Each ray is a plane wave along its own direction d from the place Q where it meets the image,
    so its phase at the chief ray's image point C is the optical path to Q less n d.(Q - C). The
    Zernike wavefront holds the path to S, where the ray crosses the reference sphere, a distance t
    before Q along the light. So the planar wavefront (waves) is W - n (t - t_chief - d.(Q - C)) /
    wavelength, which uses only Zemax's rays.

    Parameters
    ----------
    rays, field, system
        As for ``pupil_weight.on_reference_sphere``.
    wave : callable
        W(px, py) on the reference sphere, waves.
    wavelength_um : float
        The wavelength in vacuum.
    """

    def columns(*names: str) -> np.ndarray:
        return np.array([[ray[name] for name in names] for ray in rays])

    chief = np.array([field[f"chief_{axis}"] for axis in "lmn"])
    from_chief = columns("X", "Y", "Z") - [field[f"chief_{axis}_mm"] for axis in "xyz"]
    direction = columns("L", "M", "N")
    px, py = columns("px", "py").T
    exit_pupil_mm = field["exit_pupil_position_mm"]
    radius = abs(exit_pupil_mm / chief[2])
    side = -math.copysign(1.0, exit_pupil_mm * chief[2])
    # t as in ``on_reference_sphere``; the chief ray's own is side x radius
    middle = np.sum(from_chief * direction, axis=1)
    root = np.sqrt(np.maximum(middle**2 - np.sum(from_chief**2, axis=1) + radius**2, 0.0))
    extra_mm = side * (root - radius)  # t - t_chief - d.(Q - C)
    # After an odd number of mirrors Zemax gives the rays' cosines turned against the light
    mirrors = sum(surface["material"] == "MIRROR" for surface in zemax.traced_surfaces(system))
    along_light = (-1) ** mirrors
    index = abs(system["surfaces"][-1]["index"])
    extra_waves = along_light * index * extra_mm / (wavelength_um * 1e-3)
    extra = Directions.fit(px, py, np.column_stack([extra_waves, extra_waves]))

    def planar_wave(at_x: np.ndarray, at_y: np.ndarray) -> np.ndarray:
        return wave(at_x, at_y) - extra(at_x, at_y)[:, 0]

    return planar_wave, Directions.fit(px, py, along_light * direction[:, :2])


def quadrature() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points and weights over the whole pupil: Gauss-Legendre in rho², even in angle."""
    nodes, weights = legendre.leggauss(RADII)
    angles = (np.arange(ANGLES) + 0.5) * 2 * np.pi / ANGLES
    rho, angle = np.meshgrid(np.sqrt((nodes + 1) / 2), angles, indexing="ij")
    return (
        (rho * np.cos(angle)).ravel(),
        (rho * np.sin(angle)).ravel(),
        np.repeat(weights, ANGLES),
    )


def zernike_header(path: Path, name: str) -> float:
    """A number of a ``zernike_standard.txt``'s header, e.g. "RMS fit error"."""
    text = path.read_text(encoding="utf-8")
    return float(re.search(rf"{name}\s*:\s*([\d.]+)", text).group(1))


@lru_cache(maxsize=None)
def converged_off_axis_strehl(details: Path) -> dict:
    """The Strehl ratio converged from Zemax's own OPD at an off-axis field, or why there is none.

    Parameters
    ----------
    details : pathlib.Path
        The field's folder of Zemax analyses (``field_+0p5_deg``), with ``huygens_psf.txt``,
        ``huygens_psf_grid.csv`` and ``zernike_standard.txt``; its parent holds ``fields.csv``,
        ``rays_at_image.csv`` and ``system.json``.

    Returns
    -------
    dict
        ``zemax_converged_strehl`` (on Zemax's pixels), ``zemax_converged_peak`` (between them),
        ``zemax_converged_even_weight`` (on the pixels, every ray counted the same),
        ``zemax_converged_grid_sum`` (which sum gave Zemax's PSF back: "spherical" or "planar")
        and the guards' numbers: ``zemax_converged_fit_waves``, ``zemax_converged_grid_rms``,
        ``zemax_converged_grid_peak_off`` and ``zemax_converged_density_spread``. Where a guard
        refuses: ``zemax_converged_not_computed`` (the reason) and ``zemax_converged_refused_by``
        (it in two or three words). ``zemax_converged_off_axis`` is True in both.
    """

    def refused(by: str, reason: str) -> dict:
        return {
            "zemax_converged_off_axis": True,
            "zemax_converged_not_computed": reason,
            "zemax_converged_refused_by": by,
        }

    zernike_path = details / "zernike_standard.txt"
    needed = [
        details / "huygens_psf.txt",
        details / "huygens_psf_grid.csv",
        zernike_path,
        details.parent / "fields.csv",
        details.parent / "rays_at_image.csv",
    ]
    system = system_description(details)
    if system is None or not all(path.exists() for path in needed):
        return refused("no Zernike fit or rays", "Zemax's run has not every file it needs")
    if any(surface["type"].startswith(IDEAL_LENS) for surface in system["surfaces"]):  # guard (e)
        return refused(
            "ideal lens",
            "the design has an ideal lens, and off its axis the phase Zemax adds there does not "
            "fit its own rays (raycrafter #510)",
        )
    wavelength_um = huygens_wavelength_um(details / "huygens_psf.txt")
    if wavelength_um is None:
        return refused("many wavelengths", "Zemax's Huygens PSF is not of one wavelength")
    primary_um = next(
        (each["wavelength"] for each in system["wavelengths_um"] if each["primary"]), math.nan
    )
    for of_what, value in (
        ("Zernike fit", zernike_header(zernike_path, "Wavelength")),
        ("rays", primary_um),
    ):
        if not math.isclose(value, wavelength_um, abs_tol=1e-4):
            return refused(
                "another wavelength", f"Zemax's {of_what} are not at its Huygens PSF's wavelength"
            )
    field = field_row(details)
    if field is None:
        return refused("no field", "fields.csv has no row for this field")
    rays = [
        ray
        for ray in zemax.read_table(details.parent / "rays_at_image.csv")
        if ray["field"] == field["field"]
    ]
    stopped = sum(ray["vignetteCode"] != 0 or ray["ErrorCode"] != 0 for ray in rays)
    if stopped:  # guard (a)
        return refused(
            "rays stopped",
            f"{stopped} of Zemax's {len(rays)} rays are stopped or lost there, and its output "
            "does not say where the rim cuts the pupil",
        )
    if len(rays) < FEWEST_RAYS:
        return refused("too few rays", f"Zemax traced only {len(rays)} rays there")
    fit_error = zernike_header(zernike_path, "RMS fit error")
    if fit_error > ZERNIKE_FIT_WAVES:  # guard (b)
        return refused(
            "poor Zernike fit",
            f"Zemax's Zernike fit is {fit_error:.1e} waves RMS from its wavefront, over "
            f"{ZERNIKE_FIT_WAVES:g}",
        )
    try:
        amplitude = amplitude_of(system)
        amplitude(np.array([0.5]))
    except ValueError as error:  # a Gaussian apodization whose factor the run did not record
        return refused("unknown apodization", str(error))
    px, py, weight = quadrature()
    even_points = (px, py, weight * amplitude(np.hypot(px, py)))
    directions = wavelet_directions(rays, field, system)
    spread = directions.density_spread(px, py)
    if not spread <= DENSITY_SPREAD:  # guard (d)
        return refused(
            "uneven pupil",
            f"the pupil's density varies {spread:.2f} times over it, over {DENSITY_SPREAD:g}: "
            "how the rays are weighed would decide (raycrafter #236)",
        )
    wave = zernike_wave(zemax.zernike_coefficients(zernike_path))
    huygens = HuygensGrid.read(details)
    wavelength_mm = wavelength_um * 1e-3 / abs(system["surfaces"][-1]["index"])
    grid_x, grid_y = zemax_pupil_grid(huygens.pupil_points)
    grid_points = (grid_x, grid_y, amplitude(np.hypot(grid_x, grid_y)))
    zemax_peak = float(huygens.values.max())

    def off_zemax(of_wave: Wave, towards: Directions) -> tuple[float, float]:
        """How far a sum on Zemax's pupil grid is from its PSF: the RMS over the grid as a share
        of the peak, and the peak's difference."""
        rule = psf(grid_points, of_wave, towards, wavelength_mm, huygens.x, huygens.y)
        rms = float(np.sqrt(np.mean((rule - huygens.values) ** 2))) / zemax_peak
        return rms, float(rule.max()) - zemax_peak

    def gives_back(rms: float, off: float) -> bool:
        return rms <= GRID_RMS_OF_PEAK and abs(off) <= GRID_PEAK

    grid_sum = "spherical"
    grid_rms, peak_off = off_zemax(wave, directions)
    misses = f"over the reference sphere RMS {grid_rms:.1e} of the peak, peak {peak_off:+.4f} off"
    # Collimated light has no plane apart from its "sphere"
    if not gives_back(grid_rms, peak_off) and not system.get("afocal_image_space"):
        grid_sum = "planar"
        grid_rms, peak_off = off_zemax(*planar_sum(rays, field, system, wave, wavelength_um))
        misses += f"; over a plane RMS {grid_rms:.1e}, peak {peak_off:+.4f} off"
    if not gives_back(grid_rms, peak_off):  # guard (c)
        return refused(
            "its PSF not reproduced",
            "the same sum on Zemax's own pupil grid does not give its Huygens PSF back: "
            f"{misses} (limits {GRID_RMS_OF_PEAK:g} and {GRID_PEAK:g})",
        )
    points = (px, py, even_points[2] * directions.weight(px, py))
    converged = psf(points, wave, directions, wavelength_mm, huygens.x, huygens.y)
    every_ray_the_same = psf(even_points, wave, directions, wavelength_mm, huygens.x, huygens.y)
    row, column = np.unravel_index(np.argmax(converged), converged.shape)
    start = np.array([huygens.x[column], huygens.y[row]])
    pixel = float(huygens.x[1] - huygens.x[0])
    between = minimize(
        lambda place: (
            -psf(points, wave, directions, wavelength_mm, place[:1] * pixel, place[1:] * pixel)[
                0, 0
            ]
        ),
        start / pixel,
        method="Nelder-Mead",
        options={"xatol": 1e-3, "fatol": 1e-9},
    )
    on_pixels = float(converged[row, column])
    return {
        "zemax_converged_off_axis": True,
        "zemax_converged_strehl": on_pixels,
        "zemax_converged_peak": max(on_pixels, float(-between.fun)),
        "zemax_converged_even_weight": float(every_ray_the_same.max()),
        "zemax_converged_rim_spread": 0.0,  # nothing cuts the pupil: guard (a)
        "zemax_converged_fit_waves": fit_error,
        "zemax_converged_grid_sum": grid_sum,
        "zemax_converged_grid_rms": grid_rms,
        "zemax_converged_grid_peak_off": peak_off,
        "zemax_converged_density_spread": spread,
    }
