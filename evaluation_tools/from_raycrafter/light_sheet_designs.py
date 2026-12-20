"""A cylinder's line focus, by Zemax's Physical Optics Propagation and by RayCrafter (raycrafter
#439): is RayCrafter's light-sheet profile right?

RayCrafter gives a light sheet's profile across its line focus, along the light
(``raycrafter.core.light_sheet``): each ray of a fan through the pupil's centre is a plane wave,
summed (Debye's integral in one dimension). Zemax's POP carries the wave itself through the
system, so it relies on nothing RayCrafter does. Each file of ``PLANES_MM`` is the design's own
export with the image plane moved along the light by that much (its last thickness changed); POP
runs on each (``zemax_light_sheet.py``), and ``compare`` sets beside its irradiance across the
sheet, through the middle of the beam, RayCrafter's profile at the same plane
(``light_sheet.profile_at``).

The design is ``cylinder_pcx``: NA 0.1 across the sheet, enough spherical aberration that the
waist (3.4 um FWHM) is 0.16 mm before the image plane and a third wider than a perfect focus's.
The planes run from 0.3 mm before the image to 0.1 mm past it, through the waist and the two
ends of the sheet's length. Zemax's Top Hat is round (``pop_comparison``: its power is that of a
circle); RayCrafter's profile is that of the pupil's central column. Through the middle of a
round beam the two differ by under 0.05% in width and 0.0015 of the peak (a paraxial sum, as
the beam is near field along the sheet), well inside the tolerances.

Passes: at each plane, the profile (each to its peak) within ``PROFILE_TOLERANCE`` of
RayCrafter's everywhere across; the FWHM and the 1/e^2 width within RayCrafter's widths at those
levels give or take ``PROFILE_TOLERANCE``, widened by ``WIDTH_SHARE`` (a width is between the
outermost crossings, so where a side lobe nears the level it is only as well set as the
profile: RayCrafter's 1/e^2 width goes 13.6, 6.05, 7.49 um over 0.08 mm); and POP's grid at least
``FEWEST_PIXELS_ACROSS`` pixels across the FWHM.

Run (after a Zemax run with ``--only light_sheet``)::

    uv run python -m evaluation_tools.from_raycrafter.light_sheet_designs
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.zemax_text import join_surfaces, split_surfaces

DESIGN = "cylinder_pcx"
DESIGN_DIR = REPO_ROOT / "designs" / "from_raycrafter" / DESIGN
FOLDER = "light_sheet"  # beside the design's own file, and the Zemax output's folder
OUTPUT = f"Zemax_reference_output/{FOLDER}"
LAST_SURFACE = 3  # the surface whose thickness reaches the image plane
# Where the image plane is put, from where it is in the design (mm): through the waist and the
# two ends of the sheet's length (RayCrafter's: -0.207, -0.160 and -0.082 mm).
PLANES_MM = (-0.30, -0.20, -0.16, -0.12, -0.08, 0.0, 0.10)
SAMPLING = 2048
# POP's array at the lens (mm). At the line focus its grid is wavelength x distance / width:
# 0.27 um here, 12 pixels across the waist's FWHM.
ARRAY_WIDTH_MM = 100.0
WIDTH_SHARE = 0.01
PROFILE_TOLERANCE = 0.02
FEWEST_PIXELS_ACROSS = 6
HALF_WINDOW_UM = 60.0  # across the sheet, each way: the light at 0.3 mm is 30 um from the axis


def relative_path(plane_mm: float) -> str:
    """The file of a plane, relative to the design's folder: ``light_sheet/image_m0.160.zmx``."""
    sign = "m" if plane_mm < 0 else "p"
    return f"{FOLDER}/image_{sign}{abs(plane_mm):.3f}.zmx"


def with_image_moved(text: str, plane_mm: float) -> str:
    """The design's text with its last thickness, the one reaching the image, longer by
    ``plane_mm``."""
    head, surfaces, tail = split_surfaces(text)
    block = surfaces[LAST_SURFACE]
    match = re.search(r"(?m)^(\s+DISZ )(\S+)", block)
    if match is None:
        raise ValueError(f"surface {LAST_SURFACE} has no thickness")
    thickness_mm = float(match.group(2)) + plane_mm
    surfaces[LAST_SURFACE] = block[: match.start(2)] + repr(thickness_mm) + block[match.end(2) :]
    return join_surfaces(head, surfaces, tail)


def write_files(design_dir: Path = DESIGN_DIR) -> list[str]:
    """Write ``light_sheet/image_<plane>.zmx`` for each of ``PLANES_MM``; return their paths
    relative to the design's folder (the ``files`` of the settings)."""
    text = (design_dir / f"{DESIGN}.zmx").read_text(encoding="utf-8")
    (design_dir / FOLDER).mkdir(exist_ok=True)
    written = []
    for plane_mm in PLANES_MM:
        relative = relative_path(plane_mm)
        (design_dir / relative).write_text(
            with_image_moved(text, plane_mm), encoding="utf-8", newline="\n"
        )
        written.append(relative)
    return written


def read_irradiance(path: Path) -> tuple[dict[str, Any], np.ndarray]:
    """A POP irradiance file (``zemax_pop.write_irradiance``): its header and its grid."""
    header: dict[str, Any] = {}
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("# "):
                key, value = line[2:].rstrip("\n").split(": ", 1)
                header[key] = value
            elif line.strip():
                rows.append([float(value) for value in line.split(",")])
    return header, np.array(rows)


def profile_across(header: dict[str, Any], grid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """POP's irradiance across the sheet through the middle of the beam: offsets (um) from the
    axis and the irradiance, its peak 1.

    The thin direction is whichever of the grid's two that the light is narrower along through
    its peak; the line is taken through the middle of the other (the sheet's middle, on the
    axis). Rows are y and columns x (``nx``, ``ny`` of the header); ``min_*`` and ``d*`` place
    the pixels.
    """
    from raycrafter.core.light_sheet import full_width

    peak_row, peak_column = np.unravel_index(int(np.argmax(grid)), grid.shape)
    along_rows = grid[:, peak_column]  # varying with the row: across y
    along_columns = grid[peak_row, :]
    y_mm = float(header["min_y_mm"]) + float(header["dy_mm"]) * np.arange(grid.shape[0])
    x_mm = float(header["min_x_mm"]) + float(header["dx_mm"]) * np.arange(grid.shape[1])
    width_y = full_width(y_mm, along_rows, 0.5)
    width_x = full_width(x_mm, along_columns, 0.5)
    if not width_x < width_y:  # thin across y (NaN: the light fills the grid along x)
        middle = int(np.argmin(np.abs(x_mm)))
        values, offsets_mm = grid[:, middle], y_mm
    else:
        middle = int(np.argmin(np.abs(y_mm)))
        values, offsets_mm = grid[middle, :], x_mm
    return offsets_mm * 1000.0, values / values.max()


def raycrafter_profile(plane_mm: float, design_dir: Path = DESIGN_DIR):
    """RayCrafter's profile across the sheet at a plane (um, peak 1), of the design's field 0."""
    from raycrafter import Bench
    from raycrafter.core.light_sheet import profile_at

    bench = Bench(empty=True)
    bench.load_project(design_dir / f"{DESIGN}.raycrafter")
    state = bench.state()
    state.selected_field_index = 0
    return profile_at(state, plane_mm, HALF_WINDOW_UM)


def compare(design_dir: Path = DESIGN_DIR) -> list[dict[str, Any]]:
    """For each plane: both FWHM and 1/e^2 widths, the largest difference between the profiles,
    POP's pixels across RayCrafter's FWHM, and whether each passes.

    Where POP was also run at a finer sampling (``light_sheet/sampling_<n>/``, the step's
    ``sampling_check``), ``pop_spread`` is the largest difference between its two profiles, and
    ``zemax_unsure`` says whether that is more than the profile's tolerance: POP has then not
    settled, and cannot judge RayCrafter's profile there (on the first run it moved by 0.035 at
    two planes away from the waist, where an exact integral, raycrafter #439, sided with neither
    of its samplings)."""
    from raycrafter.core.light_sheet import full_width

    results = []
    for plane_mm in PLANES_MM:
        relative = relative_path(plane_mm)
        stem = Path(relative).stem
        header, grid = read_irradiance(design_dir / OUTPUT / f"{stem}_irradiance.csv.gz")
        pop_um, pop = profile_across(header, grid)
        ours_um, ours = raycrafter_profile(plane_mm, design_dir)
        on_ours = np.interp(ours_um, pop_um, pop, left=np.nan, right=np.nan)
        widths = {}
        for name, level in (("fwhm_um", 0.5), ("e2_width_um", np.exp(-2.0))):
            zemax = full_width(pop_um, pop, level)
            raycrafter = full_width(ours_um, ours, level)
            # A width is as well set as the profile: where a side lobe is near the level, the
            # outermost crossing jumps. So the band is RayCrafter's widths at the level give or
            # take the profile's tolerance, widened by WIDTH_SHARE.
            narrowest = full_width(ours_um, ours, level + PROFILE_TOLERANCE)
            widest = full_width(ours_um, ours, level - PROFILE_TOLERANCE)
            low, high = (1.0 - WIDTH_SHARE) * narrowest, (1.0 + WIDTH_SHARE) * widest
            widths[name] = {
                "zemax": zemax,
                "raycrafter": raycrafter,
                "band": [low, high],
                "passes": bool(low <= zemax <= high),
            }
        worst = float(np.nanmax(np.abs(on_ours - ours))) if np.isfinite(on_ours).any() else np.nan
        spread = pop_spread(design_dir, stem, ours_um, on_ours)
        pixel_um = float(np.median(np.diff(pop_um)))
        pixels_across = widths["fwhm_um"]["raycrafter"] / pixel_um
        results.append(
            {
                "file": relative,
                "plane_mm": plane_mm,
                **widths,
                "profile_worst_difference": worst,
                "profile_passes": bool(worst <= PROFILE_TOLERANCE),
                "pop_pixel_um": pixel_um,
                "pop_pixels_across_fwhm": pixels_across,
                "sampling_passes": bool(pixels_across >= FEWEST_PIXELS_ACROSS),
                "pop_spread": spread,
                "zemax_unsure": bool(spread > PROFILE_TOLERANCE),
            }
        )
    return results


def pop_spread(design_dir: Path, stem: str, ours_um: np.ndarray, pop_on_ours: np.ndarray) -> float:
    """The largest difference between POP's profile and that of its finer sampling, on
    RayCrafter's points; NaN if it was not run finer."""
    finer = sorted((design_dir / OUTPUT).glob(f"sampling_*/{stem}_irradiance.csv.gz"))
    if not finer:
        return float("nan")
    header, grid = read_irradiance(finer[-1])
    finer_um, finer_profile = profile_across(header, grid)
    on_ours = np.interp(ours_um, finer_um, finer_profile, left=np.nan, right=np.nan)
    return float(np.nanmax(np.abs(on_ours - pop_on_ours)))


def main() -> int:
    """With ``--write``: write the files and print the settings to put in the design's
    ``zemax_analyses.json``. Otherwise print the comparison."""
    if "--write" in sys.argv:
        files = write_files()
        settings = {"files": files, "sampling": SAMPLING, "array_width_mm": ARRAY_WIDTH_MM}
        print(json.dumps(settings, indent=1))
        return 0
    for result in compare():
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
