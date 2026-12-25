"""A chessboard imaged by RayCrafter and by Zemax, side by side (evaluation #176). Not scored.

Zemax's images come from the opt-in ``image_simulation`` step of ``make_zemax_reference.py``
(``from_zemax/zemax_image_simulation.py``): Geometric Image Analysis (rays from an ``.IMA``
chessboard), and Image Simulation of the same chessboard as a bitmap, geometric and with
diffraction. RayCrafter's is ``Bench.image_simulation`` of its own chessboard (the same 8 x 8
board) at the same width, which the Zemax step records, and at one wavelength, so it is grey.

Geometric Image Analysis spreads its picture evenly in field angle, while RayCrafter and Image
Simulation image a flat chart, even in the angle's tangent. Through organgrinder_75mm_scan_lens,
an f-theta scan lens (3 % barrel against f-tan), the first run (2026-12-14) shows it: Geometric
Image Analysis's board comes out straight-sided, and the other three barrel-shaped alike. So it
differs where the field is wide and the lens is not f-tan; that is the picture, not the trace.

Image Simulation gives only its bitmap (``zemax_image_simulation``), which fills the frame of the
picture's image: it is framed by where Zemax's chief ray of the picture's corner lands, which the
same run bears out (organgrinder's corner squares reach the bitmap's corners).

Image Simulation takes each PSF over a window of ``ImageSampling`` pixels of the bitmap (32 by
default) and cuts off what lies outside, so at its defaults a board that is blurred away comes out
sharp. With a window that holds the blur (at least 99.8 % of its rays) its geometric image washes
out as RayCrafter's and Geometric Image Analysis's do (four designs, run of 2026-12-25,
evaluation #193). It is the window, not the pupil sampling raised with it: Zemax's own ray fan cut
to 32 pixels leaves the board sharp however finely the pupil is sampled.

Each panel is drawn in mm on the image plane, and scaled to its own brightest (the 99.5th
percentile), as the programs measure light in different units. Where RayCrafter cannot make the
image (a fold mirror that cuts the light), its panel says why, and Zemax's are still shown.

Geometric Image Analysis's grid is read with its first row at the bottom, whatever the sign of
its ``min_y`` (+0.806 mm on asphere_AL7560, OpticStudio 24.1.3, 2026-12-14, with ``dy``
positive), and every image is drawn with its first row at the top, as RayCrafter's is. An 8 x 8
board turned half a turn (as an image is) keeps its top-left square white, but flipped in one
axis that square is black: taking that first row as the top, as at first, put a black square
there on every design, against white in the other three panels. Up-down and left-right flips
look alike on the board, and no design so far shades its image unevenly enough to tell them
apart, so which axis Zemax turns is not settled; the row order was the guess.
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from evaluation_tools import plot_style  # noqa: F401 - the site's lettering on every figure
from evaluation_tools.from_zemax import zemax_reference as zemax

FOLDER = "image_simulation"
RECORD = "image_simulation_run.json"
TITLES = {
    "geometric_image_analysis": "Zemax: Geometric Image Analysis",
    "image_simulation_geometric": "Zemax: Image Simulation, geometric",
    "image_simulation_diffraction": "Zemax: Image Simulation, diffraction",
}
BRIGHTEST_PERCENTILE = 99.5
RAYCRAFTER_PIXELS = 256


def zemax_images(folder: Path) -> tuple[dict[str, Any], dict[str, tuple[np.ndarray, tuple]]]:
    """Zemax's record and its images, each (grey values, (left, right, bottom, top) in mm).

    Parameters
    ----------
    folder : Path
        ``Zemax_reference_output/image_simulation``.
    """
    record = json.loads((folder / RECORD).read_text(encoding="utf-8"))
    images: dict[str, tuple[np.ndarray, tuple]] = {}
    for name in TITLES:
        rgb, grid = folder / f"{name}_rgb.npz", folder / f"{name}_grid.csv"
        bitmap = folder / f"{name}.bmp"
        if not rgb.exists() and not grid.exists() and bitmap.exists():
            # Image Simulation's result is its bitmap alone (OpticStudio 24.1.3), which fills
            # the frame of the picture's image: framed by where the picture's corner lands.
            half = float(record.get("image_half_mm", float("nan")))
            images[name] = (read_bmp(bitmap), (-half, half, -half, half))
            continue
        if rgb.exists():
            with np.load(rgb) as saved:
                values = (saved["red"] + saved["green"] + saved["blue"]) / 3
                header = {key: float(saved[key]) for key in ("min_x", "min_y", "dx", "dy")}
        elif grid.exists():
            values = zemax.grid(grid)
            header = {
                key: float(zemax.grid_header(grid, key)) for key in ("min_x", "min_y", "dx", "dy")
            }
        else:
            continue
        images[name] = top_row_first(values, header)
    return record, images


def read_bmp(path: Path) -> np.ndarray:
    """An uncompressed 24- or 32-bit ``.BMP`` as grey values (mean of red, green and blue), its
    first row at the top. Written here, as Pillow is not needed elsewhere."""
    raw = path.read_bytes()
    offset = int.from_bytes(raw[10:14], "little")
    width = int.from_bytes(raw[18:22], "little", signed=True)
    height = int.from_bytes(raw[22:26], "little", signed=True)
    bits = int.from_bytes(raw[28:30], "little")
    compression = int.from_bytes(raw[30:34], "little")
    if bits not in (24, 32) or compression not in (0, 3):
        raise ValueError(f"{path.name}: a {bits}-bit bitmap (compression {compression})")
    row_bytes = (width * bits // 8 + 3) // 4 * 4
    rows = np.frombuffer(raw, np.uint8, count=row_bytes * abs(height), offset=offset)
    pixels = rows.reshape(abs(height), row_bytes)[:, : width * bits // 8]
    pixels = pixels.reshape(abs(height), width, bits // 8)[:, :, :3].astype(float)
    grey = pixels.mean(axis=2)
    return grey[::-1] if height > 0 else grey  # a positive height is stored bottom row first


def top_row_first(
    values: np.ndarray, header: dict[str, float]
) -> tuple[np.ndarray, tuple[float, float, float, float]]:
    """A Zemax grid turned over so that its first row is at the top, and its edges (left,
    right, bottom, top): Zemax's first row is the bottom (see the module's docstring), so the
    grid spans ``-|min_y|`` upward in steps of ``dy``.
    """
    rows, columns = values.shape
    dx, dy = abs(header["dx"]), abs(header["dy"])
    bottom = -abs(header["min_y"]) - dy / 2
    left = header["min_x"] - dx / 2
    return values[::-1], (left, left + columns * dx, bottom, bottom + rows * dy)


def scaled(values: np.ndarray) -> np.ndarray:
    """Values over their 99.5th percentile, so each panel spans black to white."""
    finite = values[np.isfinite(values)]
    top = float(np.percentile(finite, BRIGHTEST_PERCENTILE)) if finite.size else 0.0
    return np.clip(values / top, 0, 1) if top > 0 else values


def raycrafter_image(bench: Any, record: dict[str, Any], field_index: int) -> Any:
    """RayCrafter's image of its chessboard at Zemax's width, at one wavelength (grey).

    The width is Zemax's when both measure the field the same way (degrees for beams, mm for
    object points); otherwise RayCrafter's own default, which puts the corners at the farthest
    field too.
    """
    state = bench._state(field_index)  # noqa: SLF001 - the only way to ask which kind of field
    finite = bool(state.has_finite_object)
    same_units = (record.get("field_units") == "deg") != finite
    width = record.get("picture_width") if same_units else None
    wavelength = bench.fields[field_index].wavelength_nm
    return bench.image_simulation(
        width=width, wavelengths_nm=(wavelength,), pixels=RAYCRAFTER_PIXELS, field_index=field_index
    )


def image_simulation_figure(bench: Any, folder: Path, field_index: int = 0) -> Any:
    """The figure, or None if Zemax has not made its images.

    Parameters
    ----------
    bench : raycrafter.Bench
        The design in RayCrafter.
    folder : Path
        ``Zemax_reference_output/image_simulation``.
    field_index : int
        RayCrafter's field nearest the axis (its wavelength is used).
    """
    if not (folder / RECORD).exists():
        return None
    record, images = zemax_images(folder)
    if not images:
        return None
    ours = raycrafter_image(bench, record, field_index)
    figure, axes = plt.subplots(1, 1 + len(images), figsize=(3.4 * (1 + len(images)), 3.9))
    axes = np.atleast_1d(axes)
    if ours.unavailable_reason:
        axes[0].text(
            0.5,
            0.5,
            "RayCrafter makes no image:\n" + textwrap.fill(ours.unavailable_reason, 34),
            ha="center",
            va="center",
            fontsize=8,
            transform=axes[0].transAxes,
        )
        axes[0].set_xticks([])
        axes[0].set_yticks([])
    else:
        grey = ours.image.mean(axis=2)
        extent = (
            -ours.half_width_mm,
            ours.half_width_mm,
            -ours.half_height_mm,
            ours.half_height_mm,
        )
        axes[0].imshow(scaled(grey), cmap="gray", origin="upper", extent=extent, vmin=0, vmax=1)
        axes[0].set_xlabel("x (mm)")
        axes[0].set_ylabel("y (mm)")
    axes[0].set_title("RayCrafter", fontsize=9)
    for axis, (name, (values, extent)) in zip(axes[1:], images.items(), strict=True):
        axis.imshow(scaled(values), cmap="gray", origin="upper", extent=extent, vmin=0, vmax=1)
        axis.set_title(TITLES[name], fontsize=9)
        axis.set_xlabel("x (mm)")
    # One frame for every panel, the largest, so that their sizes can be compared by eye.
    frames = [extent for _, extent in images.values()]
    if not ours.unavailable_reason:
        frames.append(
            (-ours.half_width_mm, ours.half_width_mm, -ours.half_height_mm, ours.half_height_mm)
        )
    reach = float(np.nanmax(np.abs(np.array(frames, dtype=float))))
    for axis in axes if np.isfinite(reach) else []:
        if axis.images:
            axis.set_facecolor("black")  # no light outside a program's frame
            axis.set_xlim(-reach, reach)
            axis.set_ylim(-reach, reach)
    unit = "deg" if record.get("field_units") == "deg" else "mm"
    width = record.get("picture_width")
    if isinstance(width, int | float):
        figure.suptitle(
            f"A chessboard {width:.3g} {unit} wide, each panel scaled to its brightest", fontsize=9
        )
    figure.tight_layout()
    return figure
