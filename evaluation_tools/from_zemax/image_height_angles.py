"""Beam angles of fields that Zemax gives as real image heights, and RayCrafter's rays there.

Zemax's field scans and extra detailed fields are at image heights (mm) where the file's fields
are; RayCrafter sweeps beam angles. A paraxial image height goes as the tangent of the angle,
but a real one does not: on US005899585_Example01P (distortion of a wide-angle lens) the
tangent rule fixed by the largest field put 8.0 mm at 16.30 deg, where the beam that lands there
is at 15.63 deg, and the scans were compared up to 0.7 deg apart (the RMS spot then differed by
6.4 %; at the right angles, by 0.007 %).

Here each height is turned into the angle at which RayCrafter's chief ray, of the field swung
as its own field sweeps swing it (``swung_to_angle``), lands on that height: what RayCrafter's
import does for the file's own fields (raycrafter #204), whose angles agree with Zemax's to
3e-8 deg.
"""

from __future__ import annotations

import numpy as np
from raycrafter import Bench
from raycrafter.core.analysis import transmitted
from raycrafter.core.fields import swung_to_angle
from raycrafter.core.image_surface import inside_image_aperture
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_rays, trace_rays
from scipy.optimize import brentq


def chief_ray_angles_deg(
    bench: Bench, field_index: int, heights_mm: np.ndarray, largest_deg: float
) -> np.ndarray:
    """The beam angle (deg) of each real image height (mm).

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    field_index : int
        The field that is swung (the one RayCrafter's field sweeps are run on).
    heights_mm : numpy.ndarray
        Real image heights, as Zemax's field axis gives them; a negative height gives a negative
        angle.
    largest_deg : float
        The angle of the file's largest field: no height may need more.

    Returns
    -------
    numpy.ndarray
        The angles, in the shape of ``heights_mm``.

    Raises
    ------
    ValueError
        If a height is beyond that of the largest field, or the chief ray there is stopped.
    """
    state = bench.state()
    optic = build_optic(state)
    light = state.fields[field_index]

    def chief_y_mm(angle_deg: float) -> float:
        swung = swung_to_angle(state, light, angle_deg)
        rays = trace_rays(optic, launch_rays(state, swung, optic, np.zeros(1), np.zeros(1)))
        return float(rays.y[0]) if transmitted(rays)[0] else float("nan")

    edge_mm = chief_y_mm(largest_deg)
    if not np.isfinite(edge_mm):
        raise ValueError(f"RayCrafter's chief ray is stopped at {largest_deg:g} deg")
    sign = np.sign(edge_mm)  # which way the chief ray goes as the angle grows

    def angle_of(height_mm: float) -> float:
        size = abs(height_mm)
        if size == 0.0:
            return 0.0
        if abs(size - abs(edge_mm)) < 1e-6:
            return largest_deg
        if size > abs(edge_mm):
            raise ValueError(f"{height_mm} mm is beyond the largest field ({abs(edge_mm)} mm)")
        found = brentq(
            lambda angle: sign * chief_y_mm(angle) - size,
            0.0,
            largest_deg,
            xtol=1e-12,
        )
        return float(np.sign(height_mm) * found)

    heights = np.asarray(heights_mm, dtype=float)
    return np.vectorize(angle_of, otypes=[float])(heights)


def stopped_at_pupil_points(
    bench: Bench, field_index: int, angle_deg: float, pupil_x: np.ndarray, pupil_y: np.ndarray
) -> np.ndarray:
    """Which of another program's pupil points RayCrafter stops, at a field angle the bench
    need not have (the field ``field_index`` swung there, as in ``chief_ray_angles_deg``).

    A ray is stopped if an aperture stops it or it lands outside the image surface's opening.
    """
    state = bench.state()
    optic = build_optic(state)
    swung = swung_to_angle(state, state.fields[field_index], angle_deg)
    rays = trace_rays(
        optic,
        launch_rays(state, swung, optic, np.asarray(pupil_x, float), np.asarray(pupil_y, float)),
    )
    x, y = np.asarray(rays.x, dtype=float), np.asarray(rays.y, dtype=float)
    return ~(np.asarray(transmitted(rays), dtype=bool) & inside_image_aperture(state, x, y))
