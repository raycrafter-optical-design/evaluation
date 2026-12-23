"""Where an Optiland analysis writes its files, and small helpers both analyses share.

``configure`` points the module at a design folder; the analyses then save their figures with
``save`` into ``<design>/optiland_analysis/figs/``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from evaluation_tools import plot_style  # noqa: F401 - the site's lettering on every figure
from evaluation_tools.designs import single_file

# Set by configure(); the analyses write their files here.
OUT = Path("optiland_analysis")
FIGS = OUT / "figs"
ZMX_SOURCE = Path()

plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 130, "font.size": 10})


def configure(design_dir: Path, has_zmx: bool = True) -> None:
    """Point the module at ``design_dir``: its single .ZMX in, ``optiland_analysis/`` out.

    A design whose Optiland system is built another way (a black-box lens, whose lens file is a
    vendor's) has no .ZMX of its own: ``has_zmx=False`` leaves ``ZMX_SOURCE`` empty.
    """
    global OUT, FIGS, ZMX_SOURCE
    ZMX_SOURCE = single_file(design_dir, ".zmx") if has_zmx else Path()
    OUT = design_dir / "optiland_analysis"
    FIGS = OUT / "figs"


def save(figure: Any, name: str) -> str:
    """Save ``figure`` as ``figs/<name>.png``, close it, and return that path (for the page)."""
    FIGS.mkdir(parents=True, exist_ok=True)
    figure.savefig(FIGS / f"{name}.png", bbox_inches="tight")
    plt.close(figure)
    return f"figs/{name}.png"


def to_np(value: Any) -> np.ndarray:
    """An Optiland value (NumPy or PyTorch backend) as a NumPy float array."""
    from optiland import backend as be

    return np.asarray(be.to_numpy(value), dtype=float)


def local_xy(op: Any, surface_index: int) -> tuple[np.ndarray, np.ndarray]:
    """Where the last traced rays meet surface ``surface_index``, in that surface's own axes."""
    surface = op.surfaces[surface_index]
    frame = surface.geometry.cs
    rotation = to_np(frame.get_rotation_matrix())
    origin = np.array([to_np(coordinate).ravel()[0] for coordinate in frame.position_in_gcs])
    points = np.stack([to_np(surface.x), to_np(surface.y), to_np(surface.z)], axis=1) - origin
    local = points @ rotation  # R^T (p - o), for points stored as rows
    return local[:, 0], local[:, 1]


def on_shifted_image(
    op: Any, x: np.ndarray, y: np.ndarray, direction: np.ndarray, shift: float
) -> tuple[np.ndarray, np.ndarray]:
    """Where rays leaving the image surface at (``x``, ``y``), in its own axes, along
    ``direction`` (3, rays) meet that surface moved ``shift`` along its axis, as Zemax moves it
    in its analyses through focus.

    On a flat image the rays travel ``shift`` along the axis; on a curved one each meets the
    moved surface at its own sag there, found by repeated substitution (evaluation #225, WP5:
    taking the sag where the ray left gave the TWINKLE curved images up to 0.7 % off).
    """
    geometry = op.surfaces[-1].geometry
    slope_x, slope_y = direction[0] / direction[2], direction[1] / direction[2]

    def sag(u: np.ndarray, v: np.ndarray) -> np.ndarray:
        return np.asarray(to_np(geometry.sag(u, v)), dtype=float) * np.ones_like(u)

    start = sag(x, y)
    travel = np.full_like(x, shift, dtype=float)
    for _ in range(50):
        xs, ys = x + slope_x * travel, y + slope_y * travel
        updated = sag(xs, ys) + shift - start
        if np.max(np.abs(updated - travel), initial=0.0) < 1e-13:
            break
        travel = updated
    return x + slope_x * travel, y + slope_y * travel


def image_na(op: Any, wavelength_um: float) -> float:
    """Image-space numerical aperture: the sine of the angle of the on-axis marginal ray to the
    image surface's own axis."""
    op.trace_generic(0, 0, 0, 1, wavelength_um)
    image = op.surfaces[-1]
    rotation = to_np(image.geometry.cs.get_rotation_matrix())
    direction = np.array([to_np(image.L)[0], to_np(image.M)[0], to_np(image.N)[0]]) @ rotation
    return float(np.hypot(direction[0], direction[1]) / np.linalg.norm(direction))
