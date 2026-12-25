"""Zemax's Huygens PSFs of ``immersion_object_under_coverslip`` out of focus against the numbers
predicted before the run (raycrafter #558), and against RayCrafter.

The exit pupil lies 1.4 mm from the image there. The step ``huygens_defocus``
(``from_zemax/zemax_huygens_defocus.py``) asks Zemax for the PSF in focus and 1, -1 and 2 mm from
it, three ways. RayCrafter's fix is confirmed if the two ways that do not use the sphere of that
pupil, ``planar`` and ``stop_on_lens``, give the predicted values and RayCrafter is near the
second. ``auto`` decides nothing: it shows what Zemax's own sphere gives there.

In the run of 2026-12-25 the two deciding ways gave the same grids to 2e-5, so they count as one method
(the design's ``zemax_analyses.md``).

The value compared is the largest of the PSF's grid (Zemax scales it so that a perfect lens has 1;
its text prints the Strehl ratio to three decimals only). Run on any machine after the step::

    uv run python -m evaluation_tools.from_raycrafter.huygens_defocus_check
"""

from __future__ import annotations

import sys

import numpy as np

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_huygens_defocus import defocus_name

DESIGN = REPO_ROOT / "designs" / "from_raycrafter" / "immersion_object_under_coverslip"
FOLDER = DESIGN / "Zemax_reference_output" / "huygens_defocus"
# The largest value of the PSF (a perfect lens has 1) by defocus in mm. ``planar`` and
# ``stop_on_lens`` are a diffraction sum over the lens's own rays (raycrafter #558, the review of
# 2026-12-25, worked out again at the pin bf6feb80); ``auto`` is that sum on the exit pupil's sphere.
PREDICTED = {
    "stop_on_lens": {0: 0.960, 1: 0.257, -1: 0.082, 2: 0.041},
    "planar": {0: 0.960, 1: 0.243, -1: 0.083, 2: 0.045},
    "auto": {0: 0.964, 1: 0.011, -1: 0.214, 2: 0.004},
}
DECIDING = ("stop_on_lens", "planar")
PREDICTION_TOLERANCE = 0.005  # before the fix RayCrafter was 0.25 off at +1 mm, 0.13 at -1 mm
RAYCRAFTER_TOLERANCE = 0.01  # the design's own limit for the Strehl ratio (zemax_analyses.md)


def raycrafter_peaks() -> dict[int, float]:
    """RayCrafter's largest PSF value at each defocus, on Zemax's 0.5 um grid."""
    from raycrafter import Bench

    bench = Bench.from_project(DESIGN / f"{DESIGN.name}.raycrafter")
    in_focus_mm = bench.image_z_mm
    peaks = {}
    for defocus_mm in PREDICTED["stop_on_lens"]:
        bench.set_image_z(in_focus_mm + defocus_mm)
        peaks[defocus_mm] = float(np.nanmax(bench.psf(0, pixel_um=0.5).intensity))
    return peaks


def verdicts(
    found: dict[str, dict[int, float]], raycrafter: dict[int, float]
) -> list[tuple[str, int, float, float, float, bool | None]]:
    """One row a variant and defocus: Zemax's value, the prediction, RayCrafter's, and whether it
    passes (None for ``auto``, which decides nothing)."""
    rows = []
    for variant, predicted in PREDICTED.items():
        for defocus_mm, expected in predicted.items():
            value = found[variant][defocus_mm]
            passed: bool | None = None
            if variant in DECIDING:
                passed = abs(value - expected) <= PREDICTION_TOLERANCE
            if variant == "stop_on_lens":
                near = abs(value - raycrafter[defocus_mm]) <= RAYCRAFTER_TOLERANCE
                passed = passed and near
            rows.append((variant, defocus_mm, value, expected, raycrafter[defocus_mm], passed))
    return rows


def main() -> int:
    """Print every value beside its prediction; return 1 if one fails or there is no run."""
    paths = {
        variant: {each: FOLDER / variant / f"{defocus_name(each)}_grid.csv" for each in predicted}
        for variant, predicted in PREDICTED.items()
    }
    missing = [
        str(path.relative_to(FOLDER))
        for each in paths.values()
        for path in each.values()
        if not path.exists()
    ]
    if missing:
        print(f"Zemax's huygens_defocus step has not written: {', '.join(missing)}")
        return 1
    found = {
        variant: {each: float(np.nanmax(zemax.grid(path))) for each, path in distances.items()}
        for variant, distances in paths.items()
    }
    rows = verdicts(found, raycrafter_peaks())
    print("variant        defocus   Zemax   predicted   RayCrafter")
    for variant, defocus_mm, value, expected, ours, passed in rows:
        word = {None: "", True: "PASS", False: "FAIL"}[passed]
        print(
            f"{variant:13s} {defocus_mm:+4d} mm  {value:.4f}   {expected:.3f}       {ours:.4f}  {word}"
        )
    return int(any(passed is False for *_, passed in rows))


if __name__ == "__main__":
    sys.exit(main())
