"""RayCrafter's rays at Zemax's pupil points where the two programs' pupils differ in size.

RayCrafter launches a Gaussian beam that meets a scanner across the first face it reaches, or
out to 1.5 of its 1/e^2 radii (raycrafter ``scanners.launch_window``), and with the scanners at
rest out to its 1/e^2 radius. The export gives Zemax an entrance pupil 1.5 times the beam
(raycrafter ``zmx_export.SCANNER_PUPIL_OVER_BEAM``) with Gaussian apodization, and Zemax's
apertures stop what falls outside the face. Both describe the same light, but point ``i`` of
RayCrafter's spot pattern is not Zemax's ray ``i``: RayCrafter's normalised pupil spans its own
reach. So where the reaches differ, RayCrafter's rays are launched at Zemax's own pupil points,
scaled into its pupil, and a point outside RayCrafter's reach counts as stopped by the face
(``scanner_overfilled_gaussian``, raycrafter #375).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core import scanners
from raycrafter.core.analysis import BeamField, transmitted
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_rays, trace_rays
from raycrafter.core.zmx_export import SCANNER_PUPIL_OVER_BEAM

from evaluation_tools.from_zemax.pupil_share import pupil_share

SAME = 1e-9  # reaches (in beam radii) this close are the same


def zemax_pupil_over_beam(system: dict, light: Any) -> float | None:
    """Zemax's entrance pupil over the beam's width, or None where Zemax's aperture is not an
    entrance pupil diameter or the light is not a beam."""
    if system.get("aperture_type") != "EntrancePupilDiameter" or not isinstance(light, BeamField):
        return None
    if light.diameter_mm <= 0.0:
        return None
    return float(system["aperture_value"]) / light.diameter_mm


def raycrafter_pupil(
    state: Any,
    light: Any,
    system: dict,
    pupil_x: np.ndarray,
    pupil_y: np.ndarray,
    even_if_same: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Zemax's normalised pupil points in RayCrafter's normalised pupil (``launch_rays``), and
    which of them are within RayCrafter's reach; None where the two pupils are the same (unless
    ``even_if_same``: the points are then Zemax's own, and RayCrafter's rays are launched at them).

    Zemax's point ``(px, py)`` is ``ratio * (px, py)`` beam radii from the beam's centre
    (``ratio`` its pupil over the beam). RayCrafter's pupil reaches ``launch_window`` radii
    across and along the first scanner's tilt (``scanners.windowed_pupil``), one radius where
    there is no window; its point is the inverse of that scaling.
    """
    ratio = zemax_pupil_over_beam(system, light)
    # Only the export's widened pupil for a Gaussian beam on a scanner: any other pupil is the
    # beam's or the stop's, and RayCrafter's pattern is then Zemax's grid.
    widened = system.get("apodization") == "Gaussian" and ratio is not None
    if not widened or abs(ratio - SCANNER_PUPIL_OVER_BEAM) > SAME:
        return None
    window = scanners.launch_window(state, light)
    across, along = window if window is not None else (1.0, 1.0)
    if max(abs(ratio - across), abs(ratio - along)) < SAME and not even_if_same:
        return None
    x, y = ratio * np.asarray(pupil_x, dtype=float), ratio * np.asarray(pupil_y, dtype=float)
    if window is not None:
        turn = math.radians(scanners.scanning_mirrors(state)[0].turn_deg)
        along_x, along_y = math.cos(turn), math.sin(turn)
        in_plane = (x * along_x + y * along_y) / along
        across_plane = (-x * along_y + y * along_x) / across
        x = in_plane * along_x - across_plane * along_y
        y = in_plane * along_y + across_plane * along_x
    inside = x**2 + y**2 <= 1.0 + SAME
    return x, y, inside


def mapped_points(
    bench: Bench, field_index: int, system: dict, traced: dict[str, np.ndarray]
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Zemax's pupil points (``traced["px"]``, ``["py"]``) in RayCrafter's normalised pupil, and
    which of them it reaches (``raycrafter_pupil``); None where the two pupils are the same."""
    state = evaluated_state(bench.state())
    return raycrafter_pupil(state, state.fields[field_index], system, traced["px"], traced["py"])


def rays_at_zemax_points(
    bench: Bench,
    field_index: int,
    system: dict,
    traced: dict[str, np.ndarray],
    even_if_same: bool = False,
) -> dict[str, Any] | None:
    """RayCrafter's rays launched at Zemax's pupil points (``traced["px"]``, ``["py"]``), where
    the two pupils differ (``raycrafter_pupil``); None where they do not, unless ``even_if_same``
    (for a field whose spot RayCrafter has refitted to the opening, so that its pattern is no
    longer Zemax's grid).

    Returns ``rays`` (``(n, 4)``: x, y, dx/dz, dy/dz at the image, NaN where stopped) and
    ``through`` (bool, a point outside RayCrafter's reach counting as stopped).
    """
    state = evaluated_state(bench.state())
    light = state.fields[field_index]
    mapped = raycrafter_pupil(state, light, system, traced["px"], traced["py"], even_if_same)
    if mapped is None:
        return None
    x, y, inside = mapped
    count = len(x)
    rays_out = np.full((count, 4), np.nan)
    through = np.zeros(count, dtype=bool)
    if inside.any():
        optic = build_optic(state)
        rays = trace_rays(optic, launch_rays(state, light, optic, x[inside], y[inside]))
        kept = np.asarray(transmitted(rays), dtype=bool)
        positions = np.column_stack(
            [np.asarray(getattr(rays, name), dtype=float) for name in ("x", "y", "L", "M", "N")]
        )
        rows = np.flatnonzero(inside)
        rays_out[rows, 0], rays_out[rows, 1] = positions[:, 0], positions[:, 1]
        rays_out[rows, 2] = positions[:, 2] / positions[:, 4]
        rays_out[rows, 3] = positions[:, 3] / positions[:, 4]
        through[rows] = kept
    return {"rays": rays_out, "through": through}


def fan_at_zemax_pupil(
    bench: Bench, field_index: int, system: dict, pupil: np.ndarray, sagittal: bool
) -> tuple[np.ndarray, np.ndarray] | None:
    """Where Zemax's ray fan points are in RayCrafter's normalised pupil, and which are within
    RayCrafter's reach; None where the two pupils are the same.

    Zemax's fan axis runs to the edge of its (widened) pupil, RayCrafter's to its own reach
    (``raycrafter_pupil``). The fan stays along its axis: if the mapping turns it (a scanner
    whose tilt is not along y), a ``ValueError`` says so, as ``ray_fan_at_pupil_points`` does.
    """
    state = evaluated_state(bench.state())
    light = state.fields[field_index]
    pupil = np.asarray(pupil, dtype=float)
    zeros = np.zeros_like(pupil)
    mapped = raycrafter_pupil(
        state, light, system, *((pupil, zeros) if sagittal else (zeros, pupil))
    )
    if mapped is None:
        return None
    x, y, inside = mapped
    along, off = (x, y) if sagittal else (y, x)
    if np.abs(off).max(initial=0.0) > 1e-9:
        raise ValueError(
            "RayCrafter's pupil is turned against Zemax's: the fan is not along an axis"
        )
    return along, inside


def pair_at_zemax_points(
    ours: dict[str, Any], theirs: np.ndarray, survive: np.ndarray
) -> dict[str, Any]:
    """The rays of ``rays_at_zemax_points`` against Zemax's, point by point, in the form of
    ``image_rays.pair_ray_differences``."""
    mine = ours["through"]
    both = mine & survive
    result: dict[str, Any] = {
        "paired": True,
        "stopped": {
            "points": len(survive),
            "zemax": int((~survive).sum()),
            "raycrafter": int((~mine).sum()),
            "differ": int((mine != survive).sum()),
        },
        "compared": int(both.sum()),
    }
    if both.any():
        rays = ours["rays"]
        result["position_worst_mm"] = float(
            np.hypot(rays[both, 0] - theirs[both, 0], rays[both, 1] - theirs[both, 1]).max()
        )
        result["slope_worst"] = float(
            np.hypot(rays[both, 2] - theirs[both, 2], rays[both, 3] - theirs[both, 3]).max()
        )
    return result


def share_at_zemax_points(ours: dict[str, Any], traced: dict[str, np.ndarray]) -> float:
    """The share of Zemax's pupil whose RayCrafter rays get through, by the same estimate as
    Zemax's own (``pupil_share``)."""
    return float(pupil_share(traced["px"], traced["py"], ours["through"]).estimate)
