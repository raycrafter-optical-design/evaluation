"""The evidence for a Strehl ratio against Zemax's Huygens PSF (evaluation #84).

Zemax's Strehl ratio is the largest pixel of its Huygens PSF grid, and where its reported exit
pupil position is positive that PSF is summed over a reference sphere of the opposite sign to the
one of its own Wavefront Map and OPD (evaluation #84). This module reads RayCrafter's PSF on
Zemax's grid (``Bench.psf(pixel_um=)``), and gathers what the page shows for a field where the
two Zemax outputs disagree:

* RayCrafter's grid against Zemax's, with the reference sphere as it is and reversed (the sign
  test: ``reversed_reference_sphere`` flips the sign of the exit pupil distance RayCrafter's
  PSF uses, and nothing else; RayCrafter does the calculating);
* the Strehl ratio of Zemax's own Wavefront Map and the peak of its FFT PSF, where it has them;
* the other designs whose Wavefront Map is the same and whose Huygens Strehl ratio is not.

Nothing here decides a verdict: ``pages/strehl_rows.py`` does, from the numbers recorded.
"""

from __future__ import annotations

import math
import warnings
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

import numpy as np
from raycrafter import Bench
from raycrafter.core import pupil_wave, wavefront
from raycrafter.core.strehl_bound import is_known

from evaluation_tools.designs import DESIGN_KINDS, design_folders
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.converged_strehl import converged_axial_strehl
from evaluation_tools.from_zemax.converged_strehl_off_axis import converged_off_axis_strehl

SAME_MAP_WAVES = 1e-6  # two wavefront maps this close are one wavefront (Zemax prints 1e-12)


def strehl_bound_of(bound: Any) -> float | None:
    """RayCrafter's upper bound on a Strehl ratio too aberrated to work out (raycrafter #551),
    from the result's own field (``PsfResult.strehl_bound``, or one value of
    ``WavefrontVsFieldResult.strehl_bound``), never from its wording.

    Returns
    -------
    float or None
        The bound; None where RayCrafter worked the Strehl ratio out (the bound is NaN), or where
        the bound says nothing (RayCrafter's ``strehl_bound.is_known``: a bound of 1).
    """
    value = float(bound)
    return value if math.isfinite(value) and is_known(value) else None


@contextmanager
def reversed_reference_sphere() -> Iterator[None]:
    """Make RayCrafter's PSF sum over the reference sphere of the opposite sign.

    RayCrafter takes the radius of the sphere from the exit pupil's distance from the image
    (``raycrafter.core.wavefront._exit_pupil_to_image_mm``). This returns minus that, for the
    duration of the ``with`` block: the one change, so that the sum is RayCrafter's own.
    """
    original = wavefront._exit_pupil_to_image_mm
    wavefront._exit_pupil_to_image_mm = lambda state: -original(state)
    try:
        yield
    finally:
        wavefront._exit_pupil_to_image_mm = original


@contextmanager
def equal_amplitude_rays() -> Iterator[None]:
    """Make RayCrafter's PSF give every ray the same amplitude, as Zemax's Huygens PSF does.

    Since raycrafter #236 RayCrafter weights each ray's wave in the PSF sum by sqrt(J), J being
    how far its cell of the pupil spreads over direction cosine, so that energy is conserved
    (``raycrafter.core.pupil_density.psf_weight_factor``). Zemax's Huygens PSF sums every ray
    with the same amplitude (review of round 4). This sets that one factor to 1 for the duration
    of the ``with`` block, so the sum is otherwise RayCrafter's own: the number it gives is
    evidence of what the weighting accounts for, never a verdict.
    """
    original = pupil_wave.psf_weight_factor
    pupil_wave.psf_weight_factor = lambda jacobian, cosine_n: np.ones_like(jacobian)
    try:
        yield
    finally:
        pupil_wave.psf_weight_factor = original


def centred(grid: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """The middle ``shape`` of a bigger grid, about the pixel of the chief ray (index ``N // 2``,
    as in RayCrafter's grid and in Zemax's, whatever its size)."""
    rows, columns = shape
    row0, column0 = grid.shape[0] // 2 - rows // 2, grid.shape[1] // 2 - columns // 2
    return grid[row0 : row0 + rows, column0 : column0 + columns]


def zemax_peak_inside(theirs: np.ndarray, shape: tuple[int, int]) -> bool:
    """Whether Zemax's brightest pixel is inside the middle ``shape`` of its grid."""
    if theirs.shape == tuple(shape):
        return True
    return float(centred(theirs, shape).max()) >= float(theirs.max())


def grid_difference(ours: np.ndarray, theirs: np.ndarray) -> float:
    """The largest difference of two PSF grids (relative intensity, 1 at a perfect peak), over
    the pixels of the smaller one: Zemax's can be larger than RayCrafter's 128 x 128, with the
    chief ray's pixel in the middle of both."""
    ours, theirs = np.asarray(ours), np.asarray(theirs)
    if theirs.shape != ours.shape:
        theirs = centred(theirs, ours.shape)
    return float(np.abs(ours - theirs).max())


def strehl_on_zemax_grid(
    bench: Bench, index: int, details: Path, exit_pupil_mm: float | None
) -> dict[str, Any]:
    """RayCrafter's Strehl ratio read as Zemax reads it, with the evidence about Zemax's.

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    index : int
        The field, in RayCrafter's order.
    details : pathlib.Path
        The folder of that field's Zemax analyses (``huygens_psf.txt`` is in it).
    exit_pupil_mm : float or None
        Zemax's reported exit pupil position (``fields.csv``), for the page; None if unknown.

    Returns
    -------
    dict
        ``zemax`` (its printed Huygens Strehl ratio), ``raycrafter`` (the largest pixel of
        RayCrafter's PSF on Zemax's grid), ``raycrafter_peak`` (RayCrafter's own peak),
        ``raycrafter_equal_amplitude`` (the like-for-like number with every ray at the same
        amplitude, as Zemax's Huygens PSF sums them: ``equal_amplitude_rays``), ``pixel_um``,
        ``exit_pupil_position_mm``, and, where RayCrafter's PSF and Zemax's grid are both there,
        ``grid_difference_as_is`` and ``grid_difference_reversed`` (the sign test) with
        ``raycrafter_on_grid_reversed``. Where Zemax made them, at either sign of its exit pupil
        position: ``zemax_wavefront_map_strehl`` and ``zemax_fft_psf_peak``.
        ``same_wavefront_map_elsewhere`` (positive exit pupil position only) lists other designs' fields with
        this wavefront map. Where RayCrafter gives no PSF, ``declined`` is its reason, or, where
        the aberrations are too large to work the Strehl ratio out and RayCrafter bounds it
        (raycrafter #551), ``raycrafter_bound``, the most it can be (``strehl_bound_of``).
        Also the ``zemax_converged_*`` keys of ``converged_evidence``.
    """
    huygens = details / "huygens_psf.txt"
    result: dict[str, Any] = {
        "zemax": zemax.huygens_strehl(huygens),
        "pixel_um": zemax.huygens_pixel_um(huygens),
        "exit_pupil_position_mm": exit_pupil_mm,
    } | converged_evidence(details)
    psf = bench.psf(index, pixel_um=result["pixel_um"])
    if not np.isfinite(psf.strehl_on_grid):
        bound = strehl_bound_of(getattr(psf, "strehl_bound", math.nan))
        if bound is not None:  # scored one-sided: Zemax's at most the bound (evaluation #225, WP8)
            return result | {"raycrafter_bound": bound}
        return result | {"declined": psf.unavailable_reason or "no Strehl ratio"}
    result["raycrafter"] = float(psf.strehl_on_grid)
    result["raycrafter_peak"] = float(psf.strehl)
    theirs = zemax.grid(details / "huygens_psf_grid.csv")
    if not zemax_peak_inside(theirs, psf.intensity.shape):
        # Zemax's grid is larger than RayCrafter's 128 x 128 and its brightest pixel is outside
        # what RayCrafter's grid shows: RayCrafter's own peak is the like-for-like number.
        result["raycrafter"] = result["raycrafter_peak"]
        result["raycrafter_grid_too_small"] = True
        result.pop("zemax_converged_even_weight", None)  # off the axis it is of the pixels
        result.update(converged_evidence(details, between_pixels=True))
    with equal_amplitude_rays():
        equal = bench.psf(index, pixel_um=result["pixel_um"])
    result["raycrafter_equal_amplitude"] = float(
        equal.strehl if result.get("raycrafter_grid_too_small") else equal.strehl_on_grid
    )
    if exit_pupil_mm is None or exit_pupil_mm <= 0:
        # Where Zemax's sphere has the sign of its own map, its Huygens PSF is compared; the
        # map's and the FFT PSF's Strehl ratios are kept as evidence about a cut beam (#198).
        result.update(_zemax_own_strehl_ratios(details))
        return result
    # The sign test, for the fields Zemax reports a positive exit pupil position for.
    result["grid_difference_as_is"] = grid_difference(psf.intensity, theirs)
    with reversed_reference_sphere():
        flipped = bench.psf(index, pixel_um=result["pixel_um"])
    result["grid_difference_reversed"] = grid_difference(flipped.intensity, theirs)
    result["raycrafter_on_grid_reversed"] = float(flipped.strehl_on_grid)
    result["zemax_huygens_grid_peak"] = float(theirs.max())
    result.update(_zemax_own_strehl_ratios(details))
    own_map = details / "wavefront_map_grid.csv"
    if own_map.exists() and zemax.wavefront_map_has_light(own_map):
        result["same_wavefront_map_elsewhere"] = same_wavefront_map(own_map, huygens)
    return result


def converged_evidence(details: Path, between_pixels: bool = False) -> dict[str, Any]:
    """The Strehl ratio converged from Zemax's own OPD at a field and its checks, or why there is
    none: on the axis ``converged_strehl.converged_axial_strehl`` (evaluation #287, #288), off it
    ``converged_strehl_off_axis.converged_off_axis_strehl`` (raycrafter #465).

    Off the axis the peak can lie between Zemax's pixels (0.005 higher on refractor_triplet_4in_f7),
    so like is compared with like: ``zemax_converged_strehl`` is on Zemax's pixels, where
    RayCrafter's is read on them, and the peak itself (``between_pixels``) where RayCrafter's is
    its own peak. On the axis the peak is a pixel, or a ring.
    """
    if details.name.startswith("field_+0_"):
        return dict(converged_axial_strehl(details))
    result = dict(converged_off_axis_strehl(details))
    if between_pixels and "zemax_converged_peak" in result:
        result["zemax_converged_strehl"] = result["zemax_converged_peak"]
        del result["zemax_converged_even_weight"]  # it is of the pixels
    return result


def _zemax_own_strehl_ratios(details: Path) -> dict[str, float]:
    """The Strehl ratio of Zemax's Wavefront Map (``zemax_wavefront_map_strehl``) and the peak of
    its FFT PSF (``zemax_fft_psf_peak``) at a field, each only if Zemax made it."""
    ratios: dict[str, float] = {}
    own_map = details / "wavefront_map_grid.csv"
    if own_map.exists() and zemax.wavefront_map_has_light(own_map):
        ratios["zemax_wavefront_map_strehl"] = zemax.wavefront_map_strehl(own_map)
    fft_grid = details / "fft_psf_grid.csv"
    if fft_grid.exists():
        ratios["zemax_fft_psf_peak"] = zemax.fft_psf_peak(fft_grid)
    return ratios


@lru_cache(maxsize=None)
def _maps_with_huygens(root: Path) -> tuple[tuple[Path, np.ndarray], ...]:
    """Every wavefront map of the repository's designs that has a Huygens PSF beside it."""
    found = []
    for kind in DESIGN_KINDS:
        for design in design_folders(kind, root):
            for path in sorted(
                design.glob("Zemax_reference_output/*/field_*/wavefront_map_grid.csv")
            ):
                if (path.parent / "huygens_psf.txt").exists():
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        values = zemax.grid(path)
                    found.append((path, values))
    return tuple(found)


def same_wavefront_map(own_map: Path, own_huygens: Path) -> list[dict[str, Any]]:
    """Other fields of other designs whose Wavefront Map is this one (to ``SAME_MAP_WAVES``),
    with the Huygens Strehl ratio and exit pupil position Zemax gave them.

    The same wavefront should give the same Huygens PSF; where the Strehl ratios differ, the
    exit pupil position's sign is what tells the fields apart (evaluation #84).
    """
    root = own_map.parents[6]
    mine = zemax.grid(own_map)
    same: list[dict[str, Any]] = []
    for path, values in _maps_with_huygens(root):
        if path == own_map or values.shape != mine.shape:
            continue
        if not np.array_equal(np.isfinite(values), np.isfinite(mine)):
            continue
        if np.nanmax(np.abs(values - mine)) > SAME_MAP_WAVES:
            continue
        entry = {
            "design": path.parents[3].name,
            "zemax_huygens": zemax.huygens_strehl(path.parent / "huygens_psf.txt"),
            "exit_pupil_position_mm": exit_pupil_of(path),
        }
        if entry not in same:  # a design's other systems (OPD mode 0) repeat it
            same.append(entry)
    return same


def exit_pupil_of(map_path: Path) -> float | None:
    """The exit pupil position Zemax reported for the field a wavefront map is of."""
    system_folder = map_path.parents[1]
    rows = zemax.read_table(system_folder / "fields.csv")
    unit = zemax.field_unit(rows)
    label = map_path.parent.name  # field_+2_deg
    for row in rows:
        folder = f"field_{zemax.angle_label(row[f'field_y_{unit}'])}_{unit}"
        if folder == label:
            return row["exit_pupil_position_mm"]
    return None
