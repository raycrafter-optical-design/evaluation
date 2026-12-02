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
GRID_ACROSS = 400  # points across the pupil of the even grid used where rays are stopped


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


def pupil_grid() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """An even square grid over the unit pupil, for a pupil with a sharp edge inside it.

    Returns
    -------
    x, y, weight : numpy.ndarray
        ``weight`` adds up to 1.
    """
    steps = (np.arange(GRID_ACROSS) + 0.5) * 2 / GRID_ACROSS - 1
    x, y = (each.ravel() for each in np.meshgrid(steps, steps))
    inside = np.hypot(x, y) <= 1
    return x[inside], y[inside], np.full(inside.sum(), 1 / inside.sum())


def fine_rms_spot(bench: Bench, field_index: int) -> tuple[float | None, str]:
    """RMS spot radius (mm) of one field's rays about their centroid, summed finely.

    By quadrature where every ray gets through; where some are stopped, which a quadrature
    handles badly, on an even grid of the rays that get through.

    Returns
    -------
    rms_mm : float or None
        None if no ray gets through.
    pattern : str
        ``"quadrature"`` or ``"grid"``: the pupil pattern the number comes from.
    """
    state = bench.state()
    light = state.fields[field_index]
    optic = build_optic(state)
    for name, pattern in (("quadrature", pupil_quadrature), ("grid", pupil_grid)):
        pupil_x, pupil_y, weight = pattern()
        rays = trace_rays(optic, launch_rays(state, light, optic, pupil_x, pupil_y))
        kept = transmitted(rays)
        if kept.all():
            break
    if not kept.any():
        return None, name
    weight = (weight * ray_weights(state, light, pupil_x, pupil_y))[kept]
    weight = weight / weight.sum()
    x, y = np.asarray(rays.x, dtype=float)[kept], np.asarray(rays.y, dtype=float)[kept]
    rms_mm = float(np.sqrt(weight @ ((x - weight @ x) ** 2 + (y - weight @ y) ** 2)))
    return rms_mm, name
