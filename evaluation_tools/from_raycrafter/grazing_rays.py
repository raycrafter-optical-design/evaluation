"""Pupil points that RayCrafter and Zemax decide differently only because they graze a rim.

RayCrafter aims the outermost ring of its pupil a hair inside the stop's edge, at
``1 - 1e-7`` of the stop's radius (``raycrafter.core.stop.STOP_FILL_FRACTION``, raycrafter #239),
so that a ray meant for the edge is never stopped by a rounding error. Zemax puts its outermost
ring on the edge. A ray that is then a few nanometres outside a rim in Zemax is a few
micrometres inside it in RayCrafter: one program stops it and the other passes it, although
both traced the same ray to within the inset (evaluation #271, Rob's decision of 2026-12-24).

Such a point is left out of the count of points the apertures stop differently, **only if**, in
both programs, its ray is within the inset (``1e-7`` of the stop's radius) of the same rim: the
rim of the surface that stops it in the program that stops it. A larger miss in either program,
or a ray near a different rim, still counts. No tolerance is involved.

Zemax's output holds no ray positions at the surfaces (``rays_at_image.csv`` is at the image;
``surfaces.csv`` only the extents), so Zemax's ray is the one RayCrafter traces from the same
pupil point with the inset undone: the outermost ring on the stop's edge, as Zemax puts it. That
reproduces what ``surfaces.csv`` holds of Zemax's own trace (``sct_8in_f10_flat_corrector``:
0 / 37 / 56 / 60 rays stopped at the first surfaces at 0.25 deg, as Zemax counts them). It is
not exact everywhere (on some objectives it stops a few more rim points than Zemax does), so a
point is left out only where that model gives Zemax's own verdict: undoing the inset must be
what turns RayCrafter's verdict into Zemax's.
Where RayCrafter does not aim at the stop (the fields do not fill it, or a light guide sets
the light), it has no inset and nothing is left out.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from optiland.rays import RealRays
from raycrafter import Bench
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_fields_reporting, trace_rays
from raycrafter.core.stop import STOP_FILL_FRACTION, aiming_design, filled_stop

# The inset, as a fraction of the stop's radius.
INSET_FRACTION = 1.0 - STOP_FILL_FRACTION

# Directions and steps along each, in which a point's distance to a rim is searched. The
# distance found is within 0.2 % of the true one (the nearest of 64 directions is within
# 2.8 degrees of the rim's normal).
DIRECTIONS = 64
STEPS = 8
BISECTIONS = 40


@dataclass
class SurfaceRays:
    """The rays at one surface: where they are in the surface's own axes (those its aperture is
    in), whether they are still alive, and the aperture that stops them there (None for none)."""

    aperture: Any
    x: np.ndarray
    y: np.ndarray
    alive: np.ndarray


def distance_to_rim(aperture: Any, x: Any, y: Any, limit_mm: float) -> np.ndarray:
    """How far (mm) each point is from the rim of an aperture, where that is within ``limit_mm``.

    A rim is where the aperture's ``contains`` changes: the nearest point, over ``DIRECTIONS``
    directions, at which the answer differs from the point's own. Inside or outside alike.
    Works for any aperture, whatever its shape (round, rectangular, a polygon, an obstruction).

    Returns
    -------
    numpy.ndarray
        The distance, or ``inf`` where no rim is within ``limit_mm`` (or the aperture is None).
    """
    x, y = np.atleast_1d(np.asarray(x, dtype=float)), np.atleast_1d(np.asarray(y, dtype=float))
    nearest = np.full(x.shape, np.inf)
    if aperture is None or x.size == 0:
        return nearest

    def inside(px: np.ndarray, py: np.ndarray) -> np.ndarray:
        return np.asarray(aperture.contains(px, py), dtype=bool)

    here = inside(x, y)
    for angle in np.linspace(0.0, 2.0 * np.pi, DIRECTIONS, endpoint=False):
        dx, dy = np.cos(angle), np.sin(angle)
        # The first of STEPS equal steps along the direction at which the answer differs.
        low = np.zeros(x.shape)
        high = np.full(x.shape, np.inf)
        for step in range(1, STEPS + 1):
            reach = limit_mm * step / STEPS
            flipped = inside(x + reach * dx, y + reach * dy) != here
            first = flipped & np.isinf(high)
            high[first] = reach
            low[first] = limit_mm * (step - 1) / STEPS
        found = np.isfinite(high)
        high = np.where(found, high, 0.0)  # nothing to search where there is no rim
        for _ in range(BISECTIONS):
            middle = (low + high) / 2.0
            flipped = inside(x + middle * dx, y + middle * dy) != here
            high = np.where(found & flipped, middle, high)
            low = np.where(found & ~flipped, middle, low)
        nearest = np.minimum(nearest, np.where(found, high, np.inf))
    return nearest


def first_stop(trace: list[SurfaceRays]) -> np.ndarray:
    """The surface at which each ray is first stopped (-1 for a ray that gets through)."""
    count = len(trace[0].alive)
    stopped_at = np.full(count, -1)
    for number, surface in enumerate(trace):
        stopped_at[(stopped_at < 0) & ~surface.alive] = number
    return stopped_at


def grazing_points(
    zemax_through: np.ndarray,
    raycrafter: list[SurfaceRays],
    zemax_like: list[SurfaceRays],
    inset_mm: float,
) -> np.ndarray:
    """Which pupil points one program stops and the other passes, with the ray of both within
    ``inset_mm`` of the same rim.

    The rim is that of the surface at which the stopping program stops the point (Zemax:
    ``zemax_like``'s first stop; RayCrafter: its own). The distance is of each program's ray to
    that rim, outside or inside. A point is left out only if both are at most ``inset_mm``, and
    ``zemax_like`` stops or passes it as Zemax does (otherwise the model of Zemax's ray is not
    Zemax's there, and the inset is not shown to be the cause).

    Parameters
    ----------
    zemax_through : numpy.ndarray of bool
        Which points get through in Zemax (its own ray trace).
    raycrafter : list of SurfaceRays
        RayCrafter's rays launched at those points, at every surface.
    zemax_like : list of SurfaceRays
        The rays Zemax traces, as RayCrafter gives them (``zemax_like_rays``).
    inset_mm : float
        The stop-fill inset (mm).

    Returns
    -------
    numpy.ndarray of bool
        One entry per point: True for a point that the programs decide differently and that
        grazes.
    """
    zemax_through = np.asarray(zemax_through, dtype=bool)
    ours_stop = first_stop(raycrafter)
    theirs_stop = first_stop(zemax_like)
    # Zemax's own verdict decides whether it stops; the surface comes from its rays.
    zemax_stop = np.where(zemax_through, -1, theirs_stop)
    differ = (ours_stop >= 0) != (~zemax_through)
    # The model of Zemax's ray gives Zemax's own verdict.
    modelled = (theirs_stop >= 0) == ~zemax_through
    grazing = np.zeros(len(zemax_through), dtype=bool)
    if inset_mm <= 0.0:
        return grazing
    surface = np.where(zemax_through, ours_stop, zemax_stop)  # that of the program that stops
    candidates = differ & modelled
    for number in np.unique(surface[candidates & (surface >= 0)]):
        rows = np.flatnonzero(candidates & (surface == number))
        near = np.ones(len(rows), dtype=bool)
        for rays in (raycrafter[number], zemax_like[number]):
            miss = distance_to_rim(rays.aperture, rays.x[rows], rays.y[rows], 2.0 * inset_mm)
            near &= miss <= inset_mm
        grazing[rows] = near
    return grazing


def trace_of(optic: Any, count: int) -> list[SurfaceRays]:
    """The rays of the most recent trace of ``optic`` at every surface, in each surface's own
    axes (Optiland records them in the global ones; the apertures are in the local ones)."""
    trace = []
    for surface in optic.surface_group.surfaces:
        intensity = np.asarray(surface.intensity, dtype=float)
        rays = RealRays(
            np.asarray(surface.x, dtype=float),
            np.asarray(surface.y, dtype=float),
            np.asarray(surface.z, dtype=float),
            np.asarray(surface.L, dtype=float),
            np.asarray(surface.M, dtype=float),
            np.asarray(surface.N, dtype=float),
            intensity,
            np.ones(count),
        )
        surface.geometry.localize(rays)
        trace.append(
            SurfaceRays(
                surface.aperture,
                np.asarray(rays.x, dtype=float),
                np.asarray(rays.y, dtype=float),
                intensity > 0.0,
            )
        )
    return trace


def left_out_as_grazing(
    bench: Bench,
    field_index: int,
    pupil_x: np.ndarray,
    pupil_y: np.ndarray,
    zemax_through: np.ndarray,
) -> dict[str, Any] | None:
    """The points at a field that the programs decide differently and that graze a rim.

    RayCrafter's rays are launched at Zemax's own pupil points (``px``, ``py`` of
    ``rays_at_image.csv``), as ``spot_convergence.rms_spot_at_pupil_points`` does, and traced
    twice: as RayCrafter launches them, and with the stop-fill inset undone, which is Zemax's ray.

    Returns
    -------
    dict or None
        ``left_out`` (points left out), ``differ`` (all the points one program stops and the
        other passes, the grazing ones too) and ``inset_mm``; None where RayCrafter has no
        stop-fill inset at this field (nothing is then left out).
    """
    state = evaluated_state(bench.state())
    light = state.fields[field_index]
    stop = filled_stop(aiming_design(state))
    if stop is None:
        return None
    optic = build_optic(state)
    pupil_x, pupil_y = np.asarray(pupil_x, dtype=float), np.asarray(pupil_y, dtype=float)
    traces = []
    for scale in (1.0, 1.0 / STOP_FILL_FRACTION):
        launched, unaimable = launch_fields_reporting(
            state, [light], optic, scale * pupil_x, scale * pupil_y
        )
        if unaimable:  # launched as described: no inset to undo
            return None
        trace_rays(optic, launched[0])
        traces.append(trace_of(optic, len(pupil_x)))
    ours, zemax_like = traces
    inset_mm = INSET_FRACTION * stop.filled_radius_mm
    grazing = grazing_points(zemax_through, ours, zemax_like, inset_mm)
    mine_through = np.asarray(ours[-1].alive, dtype=bool)
    return {
        "left_out": int(grazing.sum()),
        "differ": int((mine_through != np.asarray(zemax_through, dtype=bool)).sum()),
        "inset_mm": inset_mm,
    }
