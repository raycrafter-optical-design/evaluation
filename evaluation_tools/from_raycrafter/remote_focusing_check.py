"""The three ``remote_focusing*`` designs against the numbers predicted before any Zemax run
(raycrafter #603): the gap behind the second lens at best focus, the RMS wavefront and the Strehl
ratio, at each position of the mirror.

Two kinds of numbers are compared with the predictions:

- **a plain ray trace of the exported file** (``zmx_plain_trace``), on any machine and before any
  Zemax run. It shares no code with RayCrafter or Optiland, and its glass indices are worked out
  here from the makers' formulas. It is not a Zemax result: a rule of Zemax's that is read wrongly
  in the export would be wrong in both;
- **Zemax's run**, once there is one: its Quick Focus, and its Huygens PSF at the smallest spot
  and at the least RMS wavefront (step ``huygens_defocus``), summed over the exit pupil's sphere
  (Zemax's own choice) and over a plane.

Run from the repository root (a few seconds)::

    uv run python -m evaluation_tools.from_raycrafter.remote_focusing_check
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np
from scipy.optimize import minimize_scalar

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.remote_focusing_designs import (
    BEAM_DIAMETER_MM,
    TO_WAVEFRONT_FOCUS_MM,
    WAVELENGTH_UM,
)
from evaluation_tools.from_raycrafter.zmx_plain_trace import in_configuration, read_file, trace
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_huygens_defocus import defocus_name

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
OUTPUT = "Zemax_reference_output"
# A sixth of the depth of focus (wavelength / NA^2, 6.4 um at f/1.3), and a third of the least
# that a file wrong in one place moved the focus (3.1 um, zemax_analyses.md, "a mistake")
GAP_TOLERANCE_MM = 1e-3
# A third of the least that such a file cost (0.015). Zemax's own Huygens PSF, on its grid of the
# pupil, has been up to 0.003 from the converged Strehl ratio (evaluation #287, the LSM54-1050)
STREHL_TOLERANCE = 0.005
RMS_TOLERANCE_WAVES = 1e-3  # the site's own limit for an RMS wavefront
PUPIL_POINTS = 40  # Gauss's, along the radius: more change nothing
SEARCH_MM = 0.01  # each best focus is well inside this of the image as exported


class Focus(NamedTuple):
    """The light at one best focus: the gap behind the last surface, RMS wavefront and Strehl
    ratio."""

    gap_mm: float
    rms_waves: float
    strehl: float


# RayCrafter's, written down on 2026-12-27, before any run: at the smallest spot, and at the least
# RMS wavefront.
PREDICTED = {
    "remote_focusing": (Focus(0.69791, 0.01272, 0.9936), Focus(0.69745, 0.00698, 0.9981)),
    "remote_focusing_mirror_0p60mm": (
        Focus(0.88634, 0.02858, 0.9688),
        Focus(0.88725, 0.01796, 0.9874),
    ),
    "remote_focusing_mirror_0p80mm": (
        Focus(0.48554, 0.03363, 0.9563),
        Focus(0.48673, 0.02046, 0.9838),
    ),
}

# n^2 = 1 + sum(B L^2 / (L^2 - C)), L in um: (B1, B2, B3, C1, C2, C3)
SELLMEIER = {
    "N-BK7": (1.03961212, 0.231792344, 1.01046945, 0.00600069867, 0.0200179144, 103.560653),
    "N-LAK22": (1.14229781, 0.535138441, 1.04088385, 0.00585778594, 0.0198546147, 100.834017),
    "N-SF6HT": (1.77931763, 0.338149866, 2.08734474, 0.0133714182, 0.0617533621, 174.01759),
    "SILICA": (0.6961663, 0.4079426, 0.8974794, 0.0684043**2, 0.1162414**2, 9.896161**2),
}
# n^2 = a0 + a1 L^2 + a2 L^-2 + a3 L^-4 + a4 L^-6 + a5 L^-8: LightPath's moulding glass
D_ZK3M = (2.481845, -0.01213254, 0.01179439, 0.000804573, -9.005814e-05, 4.898641e-06)


def refractive_index(glass: str) -> float:
    """The index of one of the file's glasses at the design's wavelength."""
    squared = WAVELENGTH_UM**2
    if glass == "D-ZK3M":
        powers = (0, 1, -1, -2, -3, -4)
        return math.sqrt(sum(a * squared**n for a, n in zip(D_ZK3M, powers, strict=True)))
    b1, b2, b3, c1, c2, c3 = SELLMEIER[glass]
    terms = ((b1, c1), (b2, c2), (b3, c3))
    return math.sqrt(1.0 + sum(b * squared / (squared - c) for b, c in terms))


def plain_trace_focuses(name: str) -> tuple[Focus, Focus]:
    """The smallest spot and the least RMS wavefront of a design's exported file, by the plain
    trace. The beam and the lenses are round and the source point is on the axis, so one radius of
    the pupil says all; the phase is each ray's as a plane wave (Zemax's plane reference)."""
    file = read_file((FROM_RAYCRAFTER / name / f"{name}.zmx").read_text(encoding="utf-8"))
    nodes, weights = np.polynomial.legendre.leggauss(PUPIL_POINTS)
    share = (nodes + 1.0) / 2.0  # of the beam's area
    height_mm = np.concatenate([[0.0], np.sqrt(share)]) * BEAM_DIAMETER_MM / 2.0
    surfaces = in_configuration(file, 1)
    rays = trace(surfaces, height_mm, np.zeros_like(height_mm), index_of=refractive_index)
    if not rays.through.all():
        raise ValueError(f"{name}: an opening stops part of the beam")
    exported_gap_mm = surfaces[-2].thickness
    weights = weights / weights.sum()
    slope = rays.directions[1:, 0] / rays.directions[1:, 2]
    path_mm = rays.path_mm - np.sum(rays.points * rays.directions, axis=1)

    def spot_mm(moved_mm: float) -> float:
        """The RMS spot radius with the image moved."""
        return math.sqrt(np.sum(weights * (rays.points[1:, 0] + moved_mm * slope) ** 2))

    def phase_waves(moved_mm: float) -> np.ndarray:
        """Each ray's phase about the image point, moved along the axis, less the mean."""
        phase = path_mm[1:] - path_mm[0] + moved_mm * (rays.directions[1:, 2] - 1.0)
        phase = phase * 1000.0 / WAVELENGTH_UM
        return phase - np.sum(weights * phase)

    def rms_waves(moved_mm: float) -> float:
        """The RMS wavefront with the image moved."""
        return math.sqrt(np.sum(weights * phase_waves(moved_mm) ** 2))

    found = []
    for measure in (spot_mm, rms_waves):
        moved_mm = minimize_scalar(
            measure, bounds=(-SEARCH_MM, SEARCH_MM), method="bounded", options={"xatol": 1e-8}
        ).x
        light = np.sum(weights * np.exp(2j * np.pi * phase_waves(moved_mm)))
        found.append(Focus(exported_gap_mm + moved_mm, rms_waves(moved_mm), abs(light) ** 2))
    return found[0], found[1]


def differences(found: Focus, predicted: Focus) -> list[tuple[str, float, float, bool]]:
    """Each number of a focus: what it is, its value, the predicted one, and whether it passes."""
    limits = (GAP_TOLERANCE_MM, RMS_TOLERANCE_WAVES, STREHL_TOLERANCE)
    return [
        (what, value, expected, abs(value - expected) <= limit)
        for what, value, expected, limit in zip(
            ("gap (mm)", "RMS (waves)", "Strehl"), found, predicted, limits, strict=True
        )
    ]


def zemax_rows(folder: Path, name: str) -> list[tuple[str, float, float, bool]]:
    """Zemax's numbers against the predictions, from a run's output folder: Quick Focus's gap, and
    the largest value of each Huygens PSF (a perfect lens has 1).

    Raises
    ------
    FileNotFoundError
        If the run lacks one of the files.
    """
    at_spot, at_wavefront = PREDICTED[name]
    focus = json.loads((folder / "as_exported_quick_focus" / "quick_focus.json").read_text())
    gap_mm = float(focus["thickness_after_mm"])
    passes = abs(gap_mm - at_spot.gap_mm) <= GAP_TOLERANCE_MM
    rows = [("Quick Focus, gap (mm)", gap_mm, at_spot.gap_mm, passes)]
    distances = {0: at_spot, TO_WAVEFRONT_FOCUS_MM[name]: at_wavefront}
    for variant in ("auto", "planar"):
        for defocus_mm, predicted in distances.items():
            path = folder / "huygens_defocus" / variant / f"{defocus_name(defocus_mm)}_grid.csv"
            strehl = float(np.nanmax(zemax.grid(path)))
            passes = abs(strehl - predicted.strehl) <= STREHL_TOLERANCE
            what = f"Strehl, {variant}, gap {predicted.gap_mm:.5f} mm"
            rows.append((what, strehl, predicted.strehl, passes))
    return rows


def main() -> int:
    """Print every number beside its prediction; 1 if one fails or Zemax has not been run."""
    failed = waiting = False
    for name, predicted in PREDICTED.items():
        print(name)
        rows = []
        for where, found, expected in zip(
            ("smallest spot", "least RMS wavefront"),
            plain_trace_focuses(name),
            predicted,
            strict=True,
        ):
            rows += [
                (f"plain trace, {where}, {what}", *rest)
                for what, *rest in differences(found, expected)
            ]
        folder = FROM_RAYCRAFTER / name / OUTPUT
        if (folder / "run.json").exists():
            rows += [(f"Zemax, {what}", *rest) for what, *rest in zemax_rows(folder, name)]
        else:
            waiting = True
        for what, value, expected, passes in rows:
            failed |= not passes
            print(f"  {what:50s} {value:9.5f} {expected:9.5f}  {'PASS' if passes else 'FAIL'}")
        if not (folder / "run.json").exists():
            print("  Zemax: not run yet")
    return int(failed or waiting)


if __name__ == "__main__":
    sys.exit(main())
