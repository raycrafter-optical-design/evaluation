"""A chessboard imaged by RayCrafter and by Zemax, side by side (evaluation #176). Not scored.

Zemax's images come from the opt-in ``image_simulation`` step of ``make_zemax_reference.py``
(``from_zemax/zemax_image_simulation.py``): Geometric Image Analysis (rays from an ``.IMA``
chessboard), and Image Simulation of the same chessboard as a bitmap, geometric and with
diffraction. RayCrafter's is ``Bench.image_simulation`` of its own chessboard (the same 8 x 8
board) at the same width, which the Zemax step records, and at one wavelength, so it is grey.

Each panel is drawn in mm on the image plane, and scaled to its own brightest (the 99.5th
percentile), as the programs measure light in different units. Where RayCrafter cannot make the
image (a fold mirror that cuts the light), its panel says why, and Zemax's are still shown.

Until the first Zemax run (written without OpticStudio at hand) it is not known which way up
Zemax gives its grids: they are drawn with their first row at the bottom, as ``write_grid``
documents, and RayCrafter's with its first row at the top.
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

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
    path = folder / "geometric_image_analysis_grid.csv"
    if path.exists():
        values = zemax.grid(path)
        header = {
            key: float(zemax.grid_header(path, key)) for key in ("min_x", "min_y", "dx", "dy")
        }
        images["geometric_image_analysis"] = (values, frame(values.shape, header))
    for name in ("image_simulation_geometric", "image_simulation_diffraction"):
        path = folder / f"{name}_rgb.npz"
        if path.exists():
            with np.load(path) as saved:
                grey = (saved["red"] + saved["green"] + saved["blue"]) / 3
                header = {key: float(saved[key]) for key in ("min_x", "min_y", "dx", "dy")}
            images[name] = (grey, frame(grey.shape, header))
    return record, images


def frame(shape: tuple[int, ...], header: dict[str, float]) -> tuple[float, float, float, float]:
    """The edges of a grid of pixels whose first centre is at (min_x, min_y)."""
    rows, columns = shape
    left = header["min_x"] - header["dx"] / 2
    bottom = header["min_y"] - header["dy"] / 2
    return (left, left + columns * header["dx"], bottom, bottom + rows * header["dy"])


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
        axis.imshow(scaled(values), cmap="gray", origin="lower", extent=extent, vmin=0, vmax=1)
        axis.set_title(TITLES[name], fontsize=9)
        axis.set_xlabel("x (mm)")
    unit = "deg" if record.get("field_units") == "deg" else "mm"
    width = record.get("picture_width")
    if isinstance(width, int | float):
        figure.suptitle(
            f"A chessboard {width:.3g} {unit} wide, each panel scaled to its brightest", fontsize=9
        )
    figure.tight_layout()
    return figure
