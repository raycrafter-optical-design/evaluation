"""The Diesel2p's MTF, Strehl ratio and RMS wavefront worked out from a plain ray trace, beside
Zemax's and RayCrafter's: which of the two is off where they differ, and why.

The rays are ``zmx_plain_trace``'s, of the exported file, so nothing here is RayCrafter's or
Zemax's. Each ray stands for a plane wave (NA 0.52, about 180 Fresnel zones at the exit pupil: the
light at the focus is the sum of the rays' plane waves), and its phase is the ray's path to the
foot of the perpendicular from the chief ray's point. The MTF is that pupil laid over itself.

- **MTF at rest.** Zemax's FFT and Huygens MTFs are both nearer to it than RayCrafter's, which
  lies up to 0.010 too high. RayCrafter sums the light from the exit pupil's sphere, 0.79 mm from
  the image. ``summed_from`` moves that sphere away, and RayCrafter's MTF goes to the exact one.
- **Strehl ratio of the side positions.** Zemax reports the highest pixel of its Huygens PSF, and
  the PSF's peak lies between two pixels.
- **RMS wavefront of the side positions.** It depends on the reference sphere's radius here.

Run from the repository root (about a minute)::

    uv run python -m evaluation_tools.from_raycrafter.diesel2p_wave_check
"""

from __future__ import annotations

import json
import math
from typing import NamedTuple
from unittest import mock

import numpy as np
from raycrafter import Bench
from raycrafter.core import wavefront
from raycrafter.core.mtf import compute_mtf
from scipy.optimize import minimize

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.scan_configurations import put_scanners_at_rest
from evaluation_tools.from_raycrafter.spot_convergence import pupil_quadrature
from evaluation_tools.from_raycrafter.zmx_plain_trace import in_configuration, read_file, trace
from evaluation_tools.from_zemax import zemax_reference as zemax

FOLDER = REPO_ROOT / "designs" / "from_raycrafter" / "diesel2p"
CONFIGURATIONS = FOLDER / "Zemax_reference_output" / "as_exported_configurations"
WAVELENGTH_MM = 0.91e-3
BEAM_RADIUS_MM = 4.0
AT_REST, SIDES = 5, (2, 4, 6, 8)  # configurations; no ray is stopped in these
PIXEL_MM = 0.25e-3  # of Zemax's Huygens PSF
EXIT_PUPIL_MM = 0.7922  # behind the image; Zemax lists it divided by the index, 0.5943
ZEMAX_EXIT_PUPIL_MM = 0.5943
FAR_MM = 1e5
OVERLAP_POINTS = 200
WAVE_CHECK = "wave_check.json"


class Pupil(NamedTuple):
    """One scan position's light at the image: each ray's transverse optical cosines (index
    times cosine), its phase (mm) as a plane wave, and its share of the light."""

    cosines: np.ndarray
    phase_mm: np.ndarray
    weight: np.ndarray


def traced_pupil(configuration: int) -> Pupil:
    """The pupil of a scan position where no ray is stopped, the first ray the chief ray."""
    file = read_file((FOLDER / "diesel2p.zmx").read_text(encoding="utf-8"))
    x, y, weight = (np.concatenate([[0.0], each]) for each in pupil_quadrature())
    rays = trace(in_configuration(file, configuration), BEAM_RADIUS_MM * x, BEAM_RADIUS_MM * y)
    from_chief = rays.points - rays.points[0]
    phase_mm = rays.path_mm - rays.index * np.sum(from_chief * rays.directions, axis=1)
    return Pupil(rays.index * rays.directions[:, :2], phase_mm - phase_mm[0], weight)


def exact_mtf(frequencies_per_mm: np.ndarray) -> np.ndarray:
    """The MTF at rest: the pupil, even in the cosines and round, laid over itself."""
    pupil = traced_pupil(AT_REST)
    radius = np.hypot(*pupil.cosines.T)
    edge = _edge_cosine()
    phase = np.polynomial.Polynomial.fit((radius / edge) ** 2, pupil.phase_mm / WAVELENGTH_MM, 9)
    nodes, weights = np.polynomial.legendre.leggauss(OVERLAP_POINTS)

    def overlap(frequency: float) -> float:
        """The part of the pupil common to it and itself shifted, with the phases' difference."""
        half_shift = frequency * WAVELENGTH_MM / (2.0 * edge)
        if half_shift >= 1.0:
            return 0.0
        height = math.sqrt(1.0 - half_shift**2) * nodes[:, None]
        half_width = np.sqrt(1.0 - height**2) - half_shift
        across = half_width * nodes[None, :]
        share = math.sqrt(1.0 - half_shift**2) * weights[:, None] * half_width * weights[None, :]
        turned = phase((across + half_shift) ** 2 + height**2) - phase(
            (across - half_shift) ** 2 + height**2
        )
        return float(abs(np.sum(share * np.exp(2j * np.pi * turned))) / math.pi)

    return np.array([overlap(each) for each in np.atleast_1d(frequencies_per_mm)])


def _edge_cosine() -> float:
    """The optical cosine (the NA) of the ray at the beam's edge, at rest."""
    file = read_file((FOLDER / "diesel2p.zmx").read_text(encoding="utf-8"))
    edge = trace(
        in_configuration(file, AT_REST), np.array([0.0, BEAM_RADIUS_MM]), np.array([0.0, 0.0])
    )
    return float(edge.index * np.hypot(*edge.directions[1, :2]))


def intensity(pupil: Pupil, places_mm: np.ndarray) -> np.ndarray:
    """The PSF at ``(m, 2)`` places from the chief ray's point, 1 at a perfect focus."""
    phase_mm = pupil.phase_mm[:, None] + pupil.cosines @ np.asarray(places_mm).T
    return np.abs(pupil.weight @ np.exp(2j * np.pi * phase_mm / WAVELENGTH_MM)) ** 2


def strehl_ratios(pupil: Pupil) -> tuple[float, float]:
    """The PSF's peak, and its highest value on Zemax's pixels (one of them at the chief ray)."""
    steps = PIXEL_MM * np.arange(-8, 9)
    pixels = np.array([(x, y) for x in steps for y in steps])
    values = intensity(pupil, pixels)
    found = minimize(
        lambda place: -intensity(pupil, place[None])[0],
        pixels[values.argmax()],
        method="Nelder-Mead",
        options={"xatol": 1e-7, "fatol": 1e-9},
    )
    return float(-found.fun), float(values.max())


def rms_wavefront(configuration: int, radius_mm: float) -> float:
    """RMS wavefront (waves), tilt taken away, on a sphere about the chief ray's point that
    crosses the axis ``radius_mm`` behind the image."""
    file = read_file((FOLDER / "diesel2p.zmx").read_text(encoding="utf-8"))
    x, y, weight = (np.concatenate([[0.0], each]) for each in pupil_quadrature())
    rays = trace(in_configuration(file, configuration), BEAM_RADIUS_MM * x, BEAM_RADIUS_MM * y)
    from_chief = rays.points - rays.points[0]
    along = np.sum(from_chief * rays.directions, axis=1)
    to_sphere = -along + np.sqrt(along**2 - np.sum(from_chief**2, axis=1) + radius_mm**2)
    waves = (rays.path_mm + rays.index * to_sphere) / WAVELENGTH_MM
    terms = np.column_stack([np.ones_like(x), x, y]) * np.sqrt(weight)[:, None]
    values = (waves - waves[0]) * np.sqrt(weight)
    left = values - terms @ np.linalg.lstsq(terms, values, rcond=None)[0]
    return float(np.sqrt(np.sum(left**2)))


def raycrafter_mtf(frequencies_per_mm: np.ndarray, summed_from_mm: float | None) -> np.ndarray:
    """RayCrafter's MTF at rest; with ``summed_from_mm``, its light summed from a sphere that far
    behind the image instead of the exit pupil's (a test of the cause, not a way to use it)."""
    bench = Bench(empty=True)
    bench.load_project(FOLDER / "diesel2p.raycrafter")
    put_scanners_at_rest(bench)
    if summed_from_mm is None:
        return np.asarray(compute_mtf(bench.state(), 0, frequencies=frequencies_per_mm).tangential)
    with mock.patch.object(wavefront, "summed_radius_mm", lambda *_, **__: -summed_from_mm):
        return np.asarray(compute_mtf(bench.state(), 0, frequencies=frequencies_per_mm).tangential)


def mtf_results() -> dict:
    """At rest: each MTF's largest difference from the exact one, over 20 to 1120 cycles/mm."""
    folder = CONFIGURATIONS / f"configuration_{AT_REST}" / "field_+0_deg"
    frequencies = np.arange(20.0, 1140.0, 20.0)
    exact = exact_mtf(frequencies)
    found = {"exact_mtf_ends_at_per_mm": 2 * _edge_cosine() / WAVELENGTH_MM}
    for name in ("fft_mtf", "huygens_mtf"):
        curve = zemax.curves(folder / f"{name}_curves.csv")["Tangential"]
        found[f"zemax_{name}"] = float(np.abs(np.interp(frequencies, *curve) - exact).max())
    found["raycrafter_summed_from_mm"] = {
        f"{radius_mm or EXIT_PUPIL_MM:g}": float(
            np.abs(raycrafter_mtf(frequencies, radius_mm) - exact).max()
        )
        for radius_mm in (None, 2.0, 5.0, 20.0, 1000.0)
    }
    return found


def position_results() -> list[dict]:
    """At rest and in the side positions: Strehl ratio and RMS wavefront (waves), each program's
    and the plain trace's."""
    scanning = Bench(empty=True)
    scanning.load_project(FOLDER / "diesel2p.raycrafter")  # its fields are the configurations
    numbers = {
        int(entry["configuration"]): entry
        for entry in zemax.read_table(CONFIGURATIONS / "configurations.csv")
    }
    found = []
    for number in (AT_REST, *SIDES):
        peak, on_pixels = strehl_ratios(traced_pupil(number))
        psf = CONFIGURATIONS / f"configuration_{number}" / "field_+0_deg" / "huygens_psf.txt"
        found.append(
            {
                "configuration": number,
                "strehl_exact_at_the_peak": peak,
                "strehl_exact_on_zemaxs_pixels": on_pixels,
                "strehl_zemax": zemax.huygens_strehl(psf),
                "strehl_raycrafter": float(scanning.psf(number - 1).strehl),
                "rms_wavefront_exact_by_sphere_mm": {
                    f"{radius_mm:g}": rms_wavefront(number, radius_mm)
                    for radius_mm in (FAR_MM, EXIT_PUPIL_MM, ZEMAX_EXIT_PUPIL_MM)
                },
                "rms_wavefront_zemax": float(numbers[number]["rms_wavefront_centroid_waves"]),
            }
        )
    return found


def main() -> None:
    """Write the comparisons to the design's ``raycrafter_analysis/wave_check.json``."""
    results = {
        "_what": "evaluation_tools/from_raycrafter/diesel2p_wave_check.py: the MTFs' largest "
        "differences from that of a plain ray trace, and Strehl ratios and RMS wavefronts (waves)",
        "exit_pupil_behind_image_mm": EXIT_PUPIL_MM,
        "mtf_at_rest": mtf_results(),
        "positions": position_results(),
    }
    text = json.dumps(results, indent=1)
    (FOLDER / "raycrafter_analysis" / WAVE_CHECK).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
