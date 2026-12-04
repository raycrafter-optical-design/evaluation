"""RayCrafter's PSF against Zemax's Huygens PSF: a section through each peak, field by field.

RayCrafter does the calculating (``Bench.psf(pixel_um=)``, on Zemax's own pixel grid with the
chief ray's image in the middle pixel, as Zemax's Huygens PSF is centred: its header gives
"Center coordinates" equal to the chief ray's position in ``fields.csv``, and a separate
"Centroid offset"). This module only reads the two grids, takes the section along y through each
one's brightest pixel, scales it to that peak, and measures where the peak is and how wide it is.

The section is drawn in micrometres from the chief ray's image. Where RayCrafter's own PSF
(which weights each ray's wave so that energy is conserved, raycrafter #236) is wider than
Zemax's because Zemax's Huygens PSF sums every ray at the same amplitude, a second, thin line
is RayCrafter with every ray at the same amplitude (``strehl_evidence.equal_amplitude_rays``).
That line is evidence of why the two differ, not a PSF a user gets.

Nothing here decides a verdict: the numbers go to the page's figure caption only.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from evaluation_tools.plot_style import (  # noqa: E402
    RAYCRAFTER_COLOUR,
    ZEMAX_MARKS,
)

PSF_FIGURE = "psf_section"
MAX_PANELS = 6  # more fields than this: the first, the middle and the last
COLUMNS = 3


@dataclass(frozen=True)
class Section:
    """One PSF cut along y through its brightest pixel, scaled to the peak of the whole grid.

    Attributes
    ----------
    position_um : numpy.ndarray
        Distance of each point from the chief ray's image, micrometres.
    values : numpy.ndarray
        Intensity divided by the grid's largest value.
    peak_offset_um : float
        Where the peak is along y (parabola through its brightest pixel and its two neighbours).
    fwhm_um : float
        Full width at half maximum along y, from linear interpolation of the flanks; NaN if
        the cut does not fall below half the peak inside the grid.
    """

    position_um: np.ndarray
    values: np.ndarray
    peak_offset_um: float
    fwhm_um: float


def parabolic_peak(position_um: np.ndarray, values: np.ndarray, peak: int) -> float:
    """The position of a peak to better than a pixel: the vertex of the parabola through the
    brightest pixel and its two neighbours (the pixel itself at the edge of the grid)."""
    if peak == 0 or peak == len(values) - 1:
        return float(position_um[peak])
    below, centre, above = values[peak - 1], values[peak], values[peak + 1]
    curvature = below - 2 * centre + above
    if curvature == 0:
        return float(position_um[peak])
    shift = 0.5 * (below - above) / curvature  # in pixels
    return float(position_um[peak] + shift * (position_um[1] - position_um[0]))


def half_maximum_width(position_um: np.ndarray, values: np.ndarray) -> float:
    """The width of the main peak at half its height, NaN if a flank leaves the grid first."""
    half = values.max() / 2
    inside = np.where(values >= half)[0]
    first, last = inside[0], inside[-1]
    if first == 0 or last == len(values) - 1:
        return float("nan")
    left = np.interp(half, values[first - 1 : first + 1], position_um[first - 1 : first + 1])
    right = np.interp(half, values[last : last + 2][::-1], position_um[last : last + 2][::-1])
    return float(right - left)


def section_through_peak(intensity: np.ndarray, pixel_um: float) -> Section:
    """The cut along y through the brightest pixel of a PSF grid, the chief ray's image on pixel
    ``N // 2`` of each axis (as Zemax's Huygens PSF and ``Bench.psf(pixel_um=)`` both put it)."""
    intensity = np.asarray(intensity, dtype=float)
    row, column = np.unravel_index(np.nanargmax(intensity), intensity.shape)
    position_um = (np.arange(intensity.shape[0]) - intensity.shape[0] // 2) * pixel_um
    values = intensity[:, column] / np.nanmax(intensity)
    return Section(
        position_um,
        values,
        parabolic_peak(position_um, values, int(row)),
        half_maximum_width(position_um, values),
    )


def chosen_panels(count: int) -> list[int]:
    """Which of ``count`` fields get a panel: all up to ``MAX_PANELS``, else first, middle, last."""
    if count <= MAX_PANELS:
        return list(range(count))
    return sorted({0, count // 2, count - 1})


def numbers_of(section: Section | None) -> dict[str, float] | None:
    """The peak's position and the width, for the results file."""
    if section is None:
        return None
    return {"peak_offset_um": section.peak_offset_um, "fwhm_um": section.fwhm_um}


def psf_section_figure(panels: list[dict[str, Any]], title: str, output: Path, name: str) -> str:
    """Draw the sections, one panel per field, and return the path relative to ``output``.

    Parameters
    ----------
    panels : list of dict
        One per field: ``label`` (the panel title), ``zemax`` (a ``Section``),
        ``raycrafter`` (a ``Section``, or None where RayCrafter gives no PSF), ``equal_amplitude``
        (a ``Section`` or None), ``zemax_strehl``, ``raycrafter_strehl`` (the brightest pixel
        of each grid, as Zemax reads its Strehl ratio; None if none) and ``declined`` (why
        RayCrafter gives none, or "").
    title : str
        The figure's title.
    output : pathlib.Path
        The design's ``raycrafter_analysis`` folder; the file goes into its ``figs``.
    name : str
        The file's name without extension.
    """
    columns = min(COLUMNS, len(panels))
    rows = -(-len(panels) // columns)
    figure, axes = plt.subplots(
        rows, columns, figsize=(4.4 * columns, 3.6 * rows + 0.4), squeeze=False, sharey=True
    )
    for axis in axes.ravel()[len(panels) :]:
        axis.set_visible(False)
    for axis, panel in zip(axes.ravel(), panels):
        draw_panel(axis, panel)
    for axis in axes[:, 0]:
        axis.set_ylabel("Intensity / peak")
    for axis in axes[-1]:
        axis.set_xlabel("y from the chief ray (µm)")
    figure.suptitle(title, fontsize=10)
    figure.tight_layout()
    (output / "figs").mkdir(parents=True, exist_ok=True)
    figure.savefig(output / "figs" / f"{name}.png", dpi=130)
    plt.close(figure)
    return f"figs/{name}.png"


def draw_panel(axis: Any, panel: dict[str, Any]) -> None:
    """One field's sections, each mark with a legend entry, and the peaks' numbers as text."""
    zemax: Section = panel["zemax"]
    axis.plot(
        zemax.position_um[::2],
        zemax.values[::2],
        **{**ZEMAX_MARKS, "ms": 4},
        label="Zemax Huygens PSF",
    )
    ours: Section | None = panel["raycrafter"]
    if ours is not None:
        axis.plot(
            ours.position_um, ours.values, color=RAYCRAFTER_COLOUR, lw=1.6, label="RayCrafter PSF"
        )
    equal: Section | None = panel["equal_amplitude"]
    if equal is not None:
        axis.plot(
            equal.position_um,
            equal.values,
            color=RAYCRAFTER_COLOUR,
            lw=0.9,
            ls="--",
            label="RayCrafter, equal-amplitude rays",
        )
    axis.axvline(0, color="0.6", lw=0.6, ls=":", label="chief ray's image")
    axis.set_ylim(0, 1.05)
    axis.set_xlim(zemax.position_um[0], zemax.position_um[-1])
    axis.grid(alpha=0.3)
    axis.set_title(f"{panel['label']}\n{panel_text(panel)}", fontsize=7)
    axis.legend(fontsize=6, loc="upper right")


def signed(value_um: float) -> str:
    """A position with its sign and two decimals, without a minus sign on a rounded zero."""
    return f"{round(value_um, 2) + 0.0:+.2f}"


def panel_text(panel: dict[str, Any]) -> str:
    """The panel title's numbers: peak offset, FWHM and Strehl of each program, or why RayCrafter has none."""
    zemax: Section = panel["zemax"]
    lines = [
        f"Zemax: peak {signed(zemax.peak_offset_um)} µm, FWHM {zemax.fwhm_um:.2f} µm, "
        f"Strehl {panel['zemax_strehl']:.3f}"
    ]
    ours: Section | None = panel["raycrafter"]
    if ours is None:
        lines.append(f"RayCrafter gives no PSF ({panel['declined']})")
    else:
        lines.append(
            f"RayCrafter: peak {signed(ours.peak_offset_um)} µm, FWHM {ours.fwhm_um:.2f} µm, "
            f"Strehl {panel['raycrafter_strehl']:.3f}"
        )
    return "\n".join(lines)
