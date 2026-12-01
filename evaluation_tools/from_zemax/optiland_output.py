"""Where an Optiland analysis writes its files, and small helpers both analyses share.

``configure`` points the module at a design folder; the analyses then save their figures with
``save`` into ``<design>/optiland_analysis/figs/``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from evaluation_tools.designs import single_file

# Set by configure(); the analyses write their files here.
OUT = Path("optiland_analysis")
FIGS = OUT / "figs"
ZMX_SOURCE = Path()

plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 130, "font.size": 10})


def configure(design_dir: Path) -> None:
    """Point the module at ``design_dir``: its single .ZMX in, ``optiland_analysis/`` out."""
    global OUT, FIGS, ZMX_SOURCE
    ZMX_SOURCE = single_file(design_dir, ".zmx")
    OUT = design_dir / "optiland_analysis"
    FIGS = OUT / "figs"


def save(fig, name: str) -> str:
    FIGS.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGS / f"{name}.png", bbox_inches="tight")
    plt.close(fig)
    return f"figs/{name}.png"


def to_np(a):
    from optiland import backend as be

    return np.asarray(be.to_numpy(a), dtype=float)


def local_xy(op, idx: int):
    """Ray intersection points on surface ``idx`` in that surface's local frame."""
    s = op.surfaces[idx]
    cs = s.geometry.cs
    R = to_np(cs.get_rotation_matrix())
    origin = np.array([to_np(c).ravel()[0] for c in cs.position_in_gcs])
    p = np.stack([to_np(s.x), to_np(s.y), to_np(s.z)], axis=1) - origin
    loc = p @ R  # R^T (p - o) for row vectors
    return loc[:, 0], loc[:, 1]


def image_na(op, w) -> float:
    op.trace_generic(0, 0, 0, 1, w)
    s = op.surfaces[-1]
    R = to_np(s.geometry.cs.get_rotation_matrix())
    d = np.array([to_np(s.L)[0], to_np(s.M)[0], to_np(s.N)[0]]) @ R
    return float(np.hypot(d[0], d[1]) / np.linalg.norm(d))
