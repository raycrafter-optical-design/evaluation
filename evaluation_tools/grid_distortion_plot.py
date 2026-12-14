"""The grid distortion figure: Zemax's grid and RayCrafter's on one plot (evaluation #176).

Zemax's Grid Distortion listing (``grid_distortion.txt``) gives, for each point of a square grid
of field angles (or object heights), the ideal ("predicted") and real image positions and the
distortion in percent. RayCrafter's ``Bench.distortion`` gives the same for its own grid. The
figure is not scored; it is there to be looked at.

The two grids are not quite of the same points. For beams Zemax spaces its grid evenly in the
tangent of the angle (its corner of a 2 deg field is at 1.4145 deg in x and y, as
tan^2 x + tan^2 y = tan^2 2 deg), while RayCrafter spaces it evenly in angle (corner at
1.4142 deg), so near the corners its ideal points lie about 0.5 % further out at a 10 deg field.
A finite object's grid is in mm, and the same in both. So RayCrafter's values are interpolated
(cubic, in its own grid of angles) to Zemax's points, and both are drawn there: the left panel
draws Zemax's ideal grid with each program's offset from it added, and the right panel the
difference in distortion, in percentage points.

Distortion is often a small fraction of a percent, too small to see on a grid drawn to scale, so
the left panel draws each point's offset from the ideal grid magnified, by a factor it states.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import RegularGridInterpolator

from evaluation_tools.plot_style import RAYCRAFTER_COLOUR, ZEMAX_COLOUR

# The largest drawn offset from the ideal grid, as a share of the grid's half-width.
DRAWN_OFFSET_SHARE = 0.06
# The colour scale of the difference reaches at least this far (percentage points), so that a
# difference at the level of Zemax's printed digits (5 significant figures) shows as white
# rather than as a strong pattern.
SMALLEST_DIFFERENCE_SCALE_PERCENT = 1e-3


@dataclass
class ZemaxGrid:
    """Zemax's grid distortion listing, each array (n, n) with y along the first axis.

    Fields are in the listing's field units (degrees or mm); image positions in its lens units,
    or for an afocal image space the tangent of the leaving angle.
    """

    field_x: np.ndarray
    field_y: np.ndarray
    predicted_x: np.ndarray
    predicted_y: np.ndarray
    real_x: np.ndarray
    real_y: np.ndarray
    distortion_percent: np.ndarray
    field_units: str
    wavelength_um: float


def read_zemax_grid(path: Path) -> ZemaxGrid:
    """Read a ``grid_distortion.txt`` written by ``make_zemax_reference.py``.

    Parameters
    ----------
    path : Path
        The listing.

    Returns
    -------
    ZemaxGrid
        Its points, as square arrays. Zemax lists the points with i (x) outer and j (y) inner,
        so each column is reshaped and transposed to put y along the first axis.
    """
    text = path.read_text(encoding="utf-8")
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 10 and parts[-1].endswith("%") and re.fullmatch(r"-?\d+", parts[0]):
            rows.append([float(part.rstrip("%")) for part in parts])
    values = np.array(rows)
    side = math.isqrt(len(values))
    if side * side != len(values) or side < 2:
        raise ValueError(f"{path.name}: {len(values)} points do not make a square grid")

    def column(index: int) -> np.ndarray:
        return values[:, index].reshape(side, side).T

    units = re.search(r"(?m)^Field units are (\w+)", text)
    wavelength = re.search(r"(?m)^Wavelength:\s*([-+0-9.Ee]+)", text)
    return ZemaxGrid(
        field_x=column(2),
        field_y=column(3),
        predicted_x=column(5),
        predicted_y=column(6),
        real_x=column(7),
        real_y=column(8),
        distortion_percent=column(9),
        field_units=units.group(1) if units else "",
        wavelength_um=float(wavelength.group(1)) if wavelength else math.nan,
    )


def magnification_shown(offsets: list[np.ndarray], half_width: float) -> float:
    """The factor by which offsets from the ideal grid are drawn: 1, 2 or 5 times a power of
    ten, so that the largest is about ``DRAWN_OFFSET_SHARE`` of the half-width; at least 1."""
    largest = max(
        (np.nanmax(np.abs(offset)) for offset in offsets if np.isfinite(offset).any()), default=0.0
    )
    if largest <= 0 or half_width <= 0:
        return 1.0
    wanted = DRAWN_OFFSET_SHARE * half_width / largest
    if wanted <= 1:
        return 1.0
    power = 10 ** math.floor(math.log10(wanted))
    return float(max(step * power for step in (1, 2, 5) if step * power <= wanted))


def at_zemax_points(ours: Any, values: np.ndarray, theirs: ZemaxGrid) -> np.ndarray:
    """Values on RayCrafter's grid, interpolated to Zemax's field points.

    RayCrafter's grid is regular in its own field coordinates (``object_x`` along the second
    axis, ``object_y`` along the first). Zemax's outermost points can lie a little beyond it
    (its grid is even in tangent), so the interpolation extrapolates there. Cubic where every
    point has a value; if any light is blocked (NaN), linear, so that a blocked point makes
    only its neighbours NaN (scipy's cubic refuses NaN outright).
    """
    values = np.asarray(values, dtype=float)
    cubic = values.shape[0] >= 4 and bool(np.isfinite(values).all())
    interpolate = RegularGridInterpolator(
        (np.asarray(ours.object_y)[:, 0], np.asarray(ours.object_x)[0, :]),
        values,
        method="cubic" if cubic else "linear",
        bounds_error=False,
        fill_value=None,
    )
    return interpolate(np.stack([theirs.field_y, theirs.field_x], axis=-1))


def raycrafter_at_zemax_points(ours: Any, theirs: ZemaxGrid) -> np.ndarray:
    """RayCrafter's distortion (percent) at Zemax's field points (``at_zemax_points``)."""
    percent = np.array(ours.grid_distortion_percent, dtype=float)
    # The middle point has no distortion by definition (0/0 in RayCrafter, 0 in Zemax).
    middle = percent.shape[0] // 2
    if percent.shape[0] % 2 == 1 and not np.isfinite(percent[middle, middle]):
        percent[middle, middle] = 0.0
    return at_zemax_points(ours, percent, theirs)


def grid_distortion_figure(ours: Any, theirs: ZemaxGrid, wavelength_note: str = "") -> Any:
    """Zemax's grid and RayCrafter's, and the difference in distortion at each point.

    Parameters
    ----------
    ours : raycrafter.core.distortion.DistortionResult
        ``Bench.distortion``, best with as many grid points as Zemax's.
    theirs : ZemaxGrid
        ``read_zemax_grid``.
    wavelength_note : str, optional
        Added to the title, e.g. when the two wavelengths differ.

    Returns
    -------
    matplotlib.figure.Figure
    """
    figure, (grid_axes, difference_axes) = plt.subplots(
        1, 2, figsize=(10.5, 4.8), gridspec_kw={"width_ratios": [1, 1.12]}
    )
    half_width = float(np.nanmax(np.abs(np.concatenate([theirs.predicted_x, theirs.predicted_y]))))
    our_offsets = [
        at_zemax_points(ours, ours.image_x - ours.ideal_x, theirs),
        at_zemax_points(ours, ours.image_y - ours.ideal_y, theirs),
    ]
    their_offsets = [theirs.real_x - theirs.predicted_x, theirs.real_y - theirs.predicted_y]
    factor = magnification_shown(our_offsets + their_offsets, half_width)

    def draw_grid(x: np.ndarray, y: np.ndarray, **style: Any) -> None:
        label = style.pop("label", None)
        for row in range(x.shape[0]):
            grid_axes.plot(x[row, :], y[row, :], **style)
        for col in range(x.shape[1]):
            grid_axes.plot(x[:, col], y[:, col], **style)
        if label:
            grid_axes.plot([], [], label=label, **style)

    draw_grid(theirs.predicted_x, theirs.predicted_y, color="#bbbbbb", lw=0.8, label="Ideal")
    draw_grid(
        theirs.predicted_x + factor * their_offsets[0],
        theirs.predicted_y + factor * their_offsets[1],
        color=ZEMAX_COLOUR,
        lw=2.4,
        alpha=0.45,
        label="Zemax",
    )
    draw_grid(
        theirs.predicted_x + factor * our_offsets[0],
        theirs.predicted_y + factor * our_offsets[1],
        color=RAYCRAFTER_COLOUR,
        lw=0.9,
        label="RayCrafter",
    )
    unit = "tan(angle out)" if ours.output_angles else "mm"
    grid_axes.set_xlabel(f"x ({unit})")
    grid_axes.set_ylabel(f"y ({unit})")
    grid_axes.set_aspect("equal")
    shown = "to scale" if factor == 1 else f"offsets from the ideal grid x{factor:g}"
    grid_axes.set_title(f"Image of the grid ({shown})", fontsize=10)
    grid_axes.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False)

    difference = raycrafter_at_zemax_points(ours, theirs) - theirs.distortion_percent
    limit = float(np.nanmax(np.abs(difference))) if np.isfinite(difference).any() else 0.0
    limit = max(limit, SMALLEST_DIFFERENCE_SCALE_PERCENT)
    field_unit = "deg" if theirs.field_units.lower().startswith("deg") else "mm"
    step_x = np.diff(theirs.field_x[0, :]).mean() / 2
    step_y = np.diff(theirs.field_y[:, 0]).mean() / 2
    extent = (
        theirs.field_x.min() - step_x,
        theirs.field_x.max() + step_x,
        theirs.field_y.min() - step_y,
        theirs.field_y.max() + step_y,
    )
    image = difference_axes.imshow(
        difference, origin="lower", extent=extent, cmap="RdBu_r", vmin=-limit, vmax=limit
    )
    colour_bar = figure.colorbar(image, ax=difference_axes, fraction=0.046, pad=0.04)
    colour_bar.set_label("RayCrafter - Zemax (% points)")
    difference_axes.set_xlabel(f"x field ({field_unit})")
    difference_axes.set_ylabel(f"y field ({field_unit})")
    largest = float(np.nanmax(np.abs(theirs.distortion_percent)))
    worst = float(np.nanmax(np.abs(difference))) if np.isfinite(difference).any() else math.nan
    difference_axes.set_title(
        f"RayCrafter - Zemax: largest {worst:.2g} % points\n(Zemax's largest distortion "
        f"{largest:.3g} %)",
        fontsize=10,
    )
    if wavelength_note:
        figure.suptitle(wavelength_note, fontsize=9)
    figure.tight_layout()
    return figure


def field_with_wavelength(bench: Any, wavelength_um: float, preferred: int) -> tuple[int, str]:
    """A field of RayCrafter's at Zemax's wavelength (``preferred`` if it is), and a note if
    none is."""

    def at(index: int) -> bool:
        return abs(bench.fields[index].wavelength_nm / 1000 - wavelength_um) < 1e-4

    if not math.isfinite(wavelength_um) or at(preferred):
        return preferred, ""
    for index in range(len(bench.fields)):
        if at(index):
            return index, ""
    ours = bench.fields[preferred].wavelength_nm / 1000
    return preferred, f"Wavelengths differ: Zemax {wavelength_um:g} µm, RayCrafter {ours:g} µm"


def grid_distortion_comparison_figure(bench: Any, path: Path, preferred_field: int = 0) -> Any:
    """The figure for a bench and Zemax's listing, or None if either has no grid, or if they
    measure the field differently (Zemax's listing in mm of image height, say, for a design
    RayCrafter sees as beams at angles): their grids would then be of different points.

    Parameters
    ----------
    bench : raycrafter.Bench
        The design in RayCrafter.
    path : Path
        Zemax's ``grid_distortion.txt``.
    preferred_field : int
        The field whose wavelength RayCrafter uses, unless another is at Zemax's wavelength.
    """
    if not path.exists():
        return None
    theirs = read_zemax_grid(path)
    index, note = field_with_wavelength(bench, theirs.wavelength_um, preferred_field)
    zemax_in_degrees = theirs.field_units.lower().startswith("deg")
    finite = bool(bench._state(index).has_finite_object)  # noqa: SLF001 - the kind of field
    if zemax_in_degrees == finite:
        return None
    ours = bench.distortion(index, grid_points=theirs.field_x.shape[0])
    if ours.unavailable_reason or not ours.has_grid:
        return None
    return grid_distortion_figure(ours, theirs, note)
