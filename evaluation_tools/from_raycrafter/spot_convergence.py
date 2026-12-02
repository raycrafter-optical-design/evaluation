"""RayCrafter's own rays summed over the pupil far more finely than its spot diagram does.

This is a diagnostic, not a replacement for RayCrafter's number: where its RMS spot radius
differs from Zemax's, it tells whether the rays differ or only how the pupil is summed.
"""

from __future__ import annotations

import numpy as np
from raycrafter import Bench
from raycrafter.core.analysis import transmitted
from raycrafter.core.beam_profile import ray_weights
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_rays, trace_rays

RADII = 30  # Gauss-Legendre in the square of the pupil radius (equal areas)
SPOKES = 64  # even steps round the pupil


def pupil_quadrature() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points over the unit pupil and the share of its area each stands for.

    Returns
    -------
    x, y, weight : numpy.ndarray
        ``weight`` adds up to 1.
    """
    nodes, node_weights = np.polynomial.legendre.leggauss(RADII)
    radius = np.sqrt((nodes + 1) / 2)[:, None]
    angle = 2 * np.pi * (np.arange(SPOKES) + 0.5)[None, :] / SPOKES
    weight = np.repeat(node_weights / 2, SPOKES) / SPOKES
    return (radius * np.cos(angle)).ravel(), (radius * np.sin(angle)).ravel(), weight


def fine_rms_spot_mm(bench: Bench, field_index: int) -> float | None:
    """RMS spot radius (mm) of one field's rays about their centroid, summed by quadrature.

    None if any ray is stopped: the quadrature is not accurate across a sharp edge.
    """
    state = bench.state()
    light = state.fields[field_index]
    optic = build_optic(state)
    pupil_x, pupil_y, weight = pupil_quadrature()
    rays = trace_rays(optic, launch_rays(state, light, optic, pupil_x, pupil_y))
    if not transmitted(rays).all():
        return None
    weight = weight * ray_weights(state, light, pupil_x, pupil_y)
    weight = weight / weight.sum()
    x, y = np.asarray(rays.x, dtype=float), np.asarray(rays.y, dtype=float)
    return float(np.sqrt(weight @ ((x - weight @ x) ** 2 + (y - weight @ y) ** 2)))
