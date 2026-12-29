"""The Diesel2p's MTF, Strehl ratio and RMS wavefront worked out from a plain ray trace, beside
Zemax's and RayCrafter's: what makes the two differ where they do.

All of it is of the Diesel2p with an evenly lit 8 mm beam, as exported and run in Zemax on 2026-12-27
(``EVEN_BEAM``). The design has had a Gaussian beam since 2026-12-29, whose own run this does not read.

The rays are ``zmx_plain_trace``'s, of the exported file, so nothing here is RayCrafter's or
Zemax's. In the "plane wave" numbers each ray stands for a plane wave, whose phase is the ray's path
to the foot of the perpendicular from the chief ray's point; the MTF is that pupil laid over itself.

- **MTF at rest.** RayCrafter sums the light from the exit pupil's sphere, 0.79 mm from the image,
  and lies up to 0.010 above the plane waves' MTF; with that sphere moved away (``summed_from``) it
  goes to it. Zemax's FFT and Huygens MTFs are nearer to it. But plane waves are not the exact answer
  either: they put the beam's sharp edge at the lenses, and it is at the source plane, 100 mm in
  front of the first galvo. With the edge carried from there by diffraction (``diffracted_mtf``) the
  MTF is 0.03 higher still, so RayCrafter's is the nearest of the three (raycrafter #601).
- **Strehl ratio of the side positions.** Zemax reports the highest pixel of its Huygens PSF, and
  the PSF's peak lies between two pixels (``zemax_pixels_differ``).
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
from evaluation_tools.from_raycrafter import diffracted_stop
from evaluation_tools.from_raycrafter.scan_configurations import put_scanners_at_rest
from evaluation_tools.from_raycrafter.spot_convergence import pupil_quadrature
from evaluation_tools.from_raycrafter.zmx_plain_trace import in_configuration, read_file, trace
from evaluation_tools.from_zemax import zemax_reference as zemax

FOLDER = REPO_ROOT / "designs" / "from_raycrafter" / "diesel2p"
# The run with an evenly lit 8 mm beam (WHY_KEPT.md there): the design has a Gaussian beam since
EVEN_BEAM = FOLDER / "superseded" / "43b3ba85_1fad9cf0"
CONFIGURATIONS = EVEN_BEAM / "Zemax_reference_output" / "as_exported_configurations"
WAVELENGTH_MM = 0.91e-3
BEAM_RADIUS_MM = 4.0
AT_REST, SIDES = 5, (2, 4, 6, 8)  # configurations; no ray is stopped in these
PIXEL_MM = 0.25e-3  # of Zemax's Huygens PSF
EXIT_PUPIL_MM = 0.7922  # behind the image; Zemax lists it divided by the index, 0.5943
ZEMAX_EXIT_PUPIL_MM = 0.5943
FAR_MM = 1e5
OVERLAP_POINTS = 200
LENSES_PASS_MM = 4.9  # the largest height of a ray along the axis that gets through every opening
PIXELS_EACH_WAY = 6  # of Zemax's PSF compared, from the chief ray's point
WAVE_CHECK = "wave_check.json"


class Pupil(NamedTuple):
    """One scan position's light at the image: each ray's transverse optical cosines (index
    times cosine), its phase (mm) as a plane wave, and its share of the light."""

    cosines: np.ndarray
    phase_mm: np.ndarray
    weight: np.ndarray


def traced_pupil(configuration: int, sphere_mm: float | None = None) -> Pupil:
    """The pupil of a scan position where no ray is stopped, the first ray the chief ray. With
    ``sphere_mm`` the phases are those on a sphere that far behind the image (in front if
    negative) and not the plane waves'."""
    file = read_file((EVEN_BEAM / "diesel2p.zmx").read_text(encoding="utf-8"))
    x, y, weight = (np.concatenate([[0.0], each]) for each in pupil_quadrature())
    rays = trace(in_configuration(file, configuration), BEAM_RADIUS_MM * x, BEAM_RADIUS_MM * y)
    from_chief = rays.points - rays.points[0]
    along = np.sum(from_chief * rays.directions, axis=1)
    phase_mm = rays.path_mm - rays.index * along
    if sphere_mm is not None:
        to_side = np.sqrt(along**2 - np.sum(from_chief**2, axis=1) + sphere_mm**2)
        phase_mm = phase_mm + rays.index * math.copysign(1.0, sphere_mm) * to_side
    return Pupil(rays.index * rays.directions[:, :2], phase_mm - phase_mm[0], weight)


def plane_wave_mtf(frequencies_per_mm: np.ndarray) -> np.ndarray:
    """The MTF at rest of the rays' plane waves: the pupil, even in the cosines and round, laid over itself."""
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


def _on_axis_rays(height_mm: np.ndarray, angle_rad: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """At rest: the optical cosine at the image, and the phase there (waves) as a plane wave, of rays
    that leave the source plane at these heights along x, at an angle to the axis."""
    file = read_file((EVEN_BEAM / "diesel2p.zmx").read_text(encoding="utf-8"))
    directions = np.tile([math.sin(angle_rad), 0.0, math.cos(angle_rad)], (len(height_mm), 1))
    rays = trace(
        in_configuration(file, AT_REST), height_mm, np.zeros_like(height_mm), directions=directions
    )
    path_mm = rays.path_mm + height_mm * math.sin(angle_rad)  # from one wavefront
    path_mm = path_mm - rays.index * np.sum(rays.points * rays.directions, axis=1)
    return rays.index * rays.directions[:, 0], path_mm / WAVELENGTH_MM


class LensAsAPlane(NamedTuple):
    """The lenses as what they do to the light at their front focal plane (``diffracted_stop``)."""

    front_focus_mm: float  # behind the source plane
    cosine_at: np.polynomial.Polynomial  # over the height, of the height squared
    waves_at: np.polynomial.Polynomial  # of the height squared
    cosines_differ: float  # of rays at an angle, from ``cosine_at``, as a share of the NA
    waves_differ: float  # and from ``waves_at``


def lens_as_a_plane(angle_rad: float = 4e-3) -> LensAsAPlane:
    """The front focal plane, the direction and phase of the light at each height there, and how
    far rays at ``angle_rad`` (the steepest of the edge's fringes) are from both."""
    height_mm = np.linspace(0.0, LENSES_PASS_MM, 500)
    cosines, waves = _on_axis_rays(height_mm)
    polynomial = np.polynomial.Polynomial
    cosine_at = polynomial.fit(height_mm[1:] ** 2, cosines[1:] / height_mm[1:], 10)
    waves_at = polynomial.fit(height_mm**2, waves - waves[0], 14)

    middle, _ = _on_axis_rays(np.zeros(1), angle_rad)
    front_focus_mm = float(np.interp(abs(middle[0]), np.abs(cosines), height_mm)) / angle_rad
    start_mm = np.linspace(-BEAM_RADIUS_MM, BEAM_RADIUS_MM, 41)
    tilted, tilted_waves = _on_axis_rays(start_mm, angle_rad)
    at_plane_mm = start_mm + front_focus_mm * angle_rad
    left = tilted_waves - waves_at(at_plane_mm**2)
    left = left - np.polyval(np.polyfit(tilted, left, 1), tilted)  # the image has moved sideways
    return LensAsAPlane(
        front_focus_mm,
        cosine_at,
        waves_at,
        float(np.abs(tilted - at_plane_mm * cosine_at(at_plane_mm**2)).max() / _edge_cosine()),
        float(np.abs(left).max()),
    )


def diffracted_mtf(frequencies_per_mm: np.ndarray, lens: LensAsAPlane) -> np.ndarray:
    """The MTF at rest with the beam's edge sharp at the source plane, where the file has the stop,
    and carried from there by diffraction (``diffracted_stop``)."""
    return diffracted_stop.mtf(
        frequencies_per_mm,
        BEAM_RADIUS_MM,
        lens.front_focus_mm,
        WAVELENGTH_MM,
        LENSES_PASS_MM,
        lambda height_mm: np.abs(height_mm * lens.cosine_at(height_mm**2)),
        lambda height_mm: lens.waves_at(height_mm**2),
    )


def _edge_cosine() -> float:
    """The optical cosine (the NA) of the ray at the beam's edge, at rest."""
    file = read_file((EVEN_BEAM / "diesel2p.zmx").read_text(encoding="utf-8"))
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


def zemax_pixels_differ(configuration: int, reversed_sphere: bool = False) -> dict[str, float]:
    """The PSF at the pixels of Zemax's round the chief ray's point: its highest, and its largest
    difference from Zemax's. With ``reversed_sphere`` the rays' phases are those on the exit pupil's
    sphere turned to the other side of the image, as Zemax's Huygens PSF has it wherever it reports
    a positive exit pupil position (evaluation #84), as here."""
    folder = CONFIGURATIONS / f"configuration_{configuration}" / "field_+0_deg"
    theirs = zemax.grid(folder / "huygens_psf_grid.csv")
    middle = len(theirs) // 2
    around = slice(middle - PIXELS_EACH_WAY, middle + PIXELS_EACH_WAY + 1)
    steps = PIXEL_MM * np.arange(-PIXELS_EACH_WAY, PIXELS_EACH_WAY + 1)
    places = np.array([(x, y) for y in steps for x in steps])
    pupil = traced_pupil(configuration, -EXIT_PUPIL_MM if reversed_sphere else None)
    ours = intensity(pupil, places)
    return {
        "strehl": float(ours.max()),
        "worst_difference": float(np.abs(ours - theirs[around, around].ravel()).max()),
    }


def rms_wavefront(configuration: int, radius_mm: float) -> float:
    """RMS wavefront (waves), tilt taken away, on a sphere about the chief ray's point that
    crosses the axis ``radius_mm`` behind the image."""
    file = read_file((EVEN_BEAM / "diesel2p.zmx").read_text(encoding="utf-8"))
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
    bench.load_project(EVEN_BEAM / "diesel2p.raycrafter")
    put_scanners_at_rest(bench)
    if summed_from_mm is None:
        return np.asarray(compute_mtf(bench.state(), 0, frequencies=frequencies_per_mm).tangential)
    with mock.patch.object(wavefront, "summed_radius_mm", lambda *_, **__: -summed_from_mm):
        return np.asarray(compute_mtf(bench.state(), 0, frequencies=frequencies_per_mm).tangential)


def mtf_results() -> dict:
    """At rest: each MTF's difference where it is largest over 20 to 1120 cycles/mm, from that of
    the rays' plane waves and from that with the beam's edge carried by diffraction."""
    folder = CONFIGURATIONS / f"configuration_{AT_REST}" / "field_+0_deg"
    frequencies = np.arange(20.0, 1140.0, 20.0)
    lens = lens_as_a_plane()
    plane_waves, diffracted = plane_wave_mtf(frequencies), diffracted_mtf(frequencies, lens)

    def differences(curve: np.ndarray) -> dict[str, float]:
        """Where they are largest, with their sign."""
        return {
            name: float((curve - right)[np.abs(curve - right).argmax()])
            for name, right in (("plane_waves", plane_waves), ("diffracted_stop", diffracted))
        }

    found = {
        "mtf_ends_at_per_mm": 2 * _edge_cosine() / WAVELENGTH_MM,
        "front_focus_behind_source_mm": lens.front_focus_mm,
        "lens_as_a_plane_waves_differ": lens.waves_differ,
        "lens_as_a_plane_cosines_differ": lens.cosines_differ,
        "plane_waves": differences(plane_waves),
    }
    for name in ("fft_mtf", "huygens_mtf"):
        curve = zemax.curves(folder / f"{name}_curves.csv")["Tangential"]
        found[f"zemax_{name}"] = differences(np.interp(frequencies, *curve))
    found["raycrafter_summed_from_mm"] = {
        f"{radius_mm or EXIT_PUPIL_MM:g}": differences(raycrafter_mtf(frequencies, radius_mm))
        for radius_mm in (None, 2.0, 5.0, 20.0, 1000.0)
    }
    return found


def position_results() -> list[dict]:
    """At rest and in the side positions: Strehl ratio and RMS wavefront (waves), each program's
    and the plain trace's."""
    scanning = Bench(empty=True)
    scanning.load_project(EVEN_BEAM / "diesel2p.raycrafter")  # its fields are the configurations
    numbers = {
        int(entry["configuration"]): entry
        for entry in zemax.read_table(CONFIGURATIONS / "configurations.csv")
    }
    found = []
    for number in (AT_REST, *SIDES):
        peak, _ = strehl_ratios(traced_pupil(number))
        psf = CONFIGURATIONS / f"configuration_{number}" / "field_+0_deg" / "huygens_psf.txt"
        found.append(
            {
                "configuration": number,
                "strehl_plane_waves_at_the_peak": peak,
                "zemaxs_pixels_differ": zemax_pixels_differ(number),
                "zemaxs_pixels_differ_sphere_reversed": zemax_pixels_differ(number, True),
                "strehl_zemax": zemax.huygens_strehl(psf),
                "strehl_raycrafter": float(scanning.psf(number - 1).strehl),
                "rms_wavefront_traced_by_sphere_mm": {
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
        "differences from two worked out from a plain ray trace, and Strehl ratios and RMS "
        "wavefronts (waves)",
        "exit_pupil_behind_image_mm": EXIT_PUPIL_MM,
        "mtf_at_rest": mtf_results(),
        "positions": position_results(),
    }
    text = json.dumps(results, indent=1)
    (FOLDER / "raycrafter_analysis" / WAVE_CHECK).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
