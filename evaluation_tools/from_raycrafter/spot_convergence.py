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


def rms_spot_at_pupil_points(
    bench: Bench,
    field_index: int,
    pupil_x: np.ndarray,
    pupil_y: np.ndarray,
    weight: np.ndarray,
    zemax_through: np.ndarray,
) -> dict[str, float | int | None]:
    """RMS spot radius (mm) of RayCrafter's rays launched at another program's pupil points.

    Zemax's own rays are a hexapolar pattern whose rings do not meet a rim that cuts the cone at a
    ring, so a spot summed finely over the pupil is of different rays than Zemax's. Launching
    RayCrafter's rays at Zemax's points (``px``, ``py`` of ``rays_at_image.csv``, in the pupil's
    own units) makes the two sums of the same rays (evaluation #84, raycrafter #231).

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    field_index : int
        The field.
    pupil_x, pupil_y : numpy.ndarray
        Zemax's pupil coordinates, one for each of its rays.
    weight : numpy.ndarray
        The share of the pupil each point stands for (``compare_optiland.hexapolar_weights``).
    zemax_through : numpy.ndarray of bool
        Which of Zemax's rays get through.

    Returns
    -------
    dict
        ``rms_mm`` about the weighted centroid, of the rays that get through in both programs
        (None if there are none), ``rays_through`` (RayCrafter's count), and ``disagree``, the
        points that get through in one program only.
    """
    state = bench.state()
    optic = build_optic(state)
    light = state.fields[field_index]
    rays = trace_rays(optic, launch_rays(state, light, optic, pupil_x, pupil_y))
    ours = np.asarray(transmitted(rays), dtype=bool)
    both = ours & zemax_through
    found: dict[str, float | int | None] = {
        "rays_through": int(ours.sum()),
        "disagree": int((ours != zemax_through).sum()),
        "rms_mm": None,
    }
    if both.any():
        share = weight[both] / weight[both].sum()
        x, y = np.asarray(rays.x, dtype=float)[both], np.asarray(rays.y, dtype=float)[both]
        found["rms_mm"] = float(np.sqrt(share @ ((x - share @ x) ** 2 + (y - share @ y) ** 2)))
    return found
