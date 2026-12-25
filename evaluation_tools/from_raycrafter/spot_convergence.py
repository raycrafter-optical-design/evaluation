"""RayCrafter's own rays summed over the pupil far more finely than its spot diagram does.

This is a diagnostic, not a replacement for RayCrafter's number: where its RMS spot radius
differs from Zemax's, it tells whether the rays differ or only how the pupil is summed.
"""

from __future__ import annotations

import numpy as np
from raycrafter import Bench
from raycrafter.core.analysis import BeamField, trace_fast, transmitted
from raycrafter.core.beam_profile import ray_weights
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.field_launch import vignetted_pupil
from raycrafter.core.image_surface import inside_image_aperture
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_rays, trace_rays
from raycrafter.core.spots import rms_through_focus

RADII = 30  # Gauss-Legendre in the square of the pupil radius (equal areas)
SPOKES = 64  # even steps round the pupil
GRID_ACROSS = 400  # points across the pupil of the even grid used where rays are stopped


def declined(reason: str) -> dict[str, str]:
    """How a quantity RayCrafter does not give is recorded, with its own reason."""
    return {"declined": reason or "no reason given"}


# RayCrafter's reasons for not giving an analysis that make the row "not compared" (no verdict),
# where a quantity is otherwise scored or fails without one. Only reasons that say the analysis is
# not yet written for a kind of design belong here: a failure of an analysis it does have is a fail.
NOT_YET_REFUSALS = ("Not yet for cylindrical lenses",)  # raycrafter #365


def is_not_yet_refusal(reason: str | None) -> bool:
    """Whether RayCrafter's reason says the analysis is not yet written for this kind of design
    (``NOT_YET_REFUSALS``)."""
    return bool(reason) and reason in NOT_YET_REFUSALS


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
    state = evaluated_state(bench.state())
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
    within_reach: np.ndarray | None = None,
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
    within_reach : numpy.ndarray of bool, optional
        Where ``pupil_x`` and ``pupil_y`` are Zemax's points mapped into RayCrafter's pupil
        (``scanned_pupil.raycrafter_pupil``): which of them RayCrafter's pupil reaches. A point it
        does not reach counts as stopped. All reached if not given.

    Returns
    -------
    dict
        ``rms_mm`` about the weighted centroid, of the rays that get through in both programs
        (None if there are none), ``rays_through`` (RayCrafter's count), and ``disagree``, the
        points that get through in one program only.
    """
    state = evaluated_state(bench.state())
    optic = build_optic(state)
    light = state.fields[field_index]
    rays = trace_rays(optic, launch_rays(state, light, optic, pupil_x, pupil_y))
    ours = np.asarray(transmitted(rays), dtype=bool)
    if within_reach is not None:
        ours = ours & within_reach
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


def rms_angle_urad(directions: np.ndarray, weight: np.ndarray) -> float:
    """RMS angle (urad) of rays to their weighted mean direction.

    Parameters
    ----------
    directions : numpy.ndarray
        ``(n, 3)``: each ray's direction (need not be of unit length).
    weight : numpy.ndarray
        The share of the pupil each ray stands for; normalised here.
    """
    unit = directions / np.linalg.norm(directions, axis=1)[:, None]
    share = weight / weight.sum()
    mean = share @ unit
    mean = mean / np.linalg.norm(mean)
    angle = np.arctan2(np.linalg.norm(np.cross(unit, mean), axis=1), unit @ mean)
    return float(1e6 * np.sqrt(share @ angle**2))


def rms_projected_angle_urad(directions: np.ndarray, weight: np.ndarray) -> float:
    """Zemax's divergence of collimated light (urad): the RMS about their weighted mean of each
    ray's projected angles atan(L/N) and atan(M/N), x and y summed (evaluation #270).

    Parameters
    ----------
    directions : numpy.ndarray
        ``(n, 3)``: each ray's direction (need not be of unit length).
    weight : numpy.ndarray
        The share of the pupil each ray stands for; normalised here.
    """
    share = weight / weight.sum()
    angle_x = np.arctan2(directions[:, 0], directions[:, 2])
    angle_y = np.arctan2(directions[:, 1], directions[:, 2])
    spread = (angle_x - share @ angle_x) ** 2 + (angle_y - share @ angle_y) ** 2
    return float(1e6 * np.sqrt(share @ spread))


def divergence_at_pupil_points(
    bench: Bench,
    field_index: int,
    pupil_x: np.ndarray,
    pupil_y: np.ndarray,
    weight: np.ndarray,
) -> float | None:
    """RMS angle (urad) to their mean direction of RayCrafter's rays launched at another program's
    pupil points, of those that get through; None if none do.

    The afocal twin of ``rms_spot_at_pupil_points``: where apertures stop rays, Zemax's RMS
    operand counts the stopped ones too, so its own rays that get through are summed with these
    weights, and RayCrafter's rays at the same points are summed the same way. Only the rays that
    get through in RayCrafter count: the hexapolar weights are the same at (px, py) and
    (-px, -py), so the sum does not depend on which way round each program labels its pupil.
    """
    state = evaluated_state(bench.state())
    optic = build_optic(state)
    light = state.fields[field_index]
    rays = trace_rays(optic, launch_rays(state, light, optic, pupil_x, pupil_y))
    ours = np.asarray(transmitted(rays), dtype=bool)
    if not ours.any():
        return None
    directions = np.column_stack(
        [np.asarray(getattr(rays, name), dtype=float)[ours] for name in ("L", "M", "N")]
    )
    return rms_angle_urad(directions, np.asarray(weight, dtype=float)[ours])


def ray_fan_at_pupil_points(
    bench: Bench, field_index: int, pupil: np.ndarray, sagittal: bool = False
) -> np.ndarray:
    """RayCrafter's tangential (or sagittal) ray fan (mm) traced at another program's pupil points.

    ``Bench.ray_fan`` traces 41 points of its own, 0.05 apart. Zemax's fan has points of its own
    (0.02 apart, and over the open part of a vignetted pupil only), so pairing them by
    interpolating one fan onto the other adds an error of the interpolation, 0.16 um on a curved
    vignetted fan where the same rays agree to 0.0002 um (evaluation #111, raycrafter #258).
    Tracing RayCrafter's rays at Zemax's points pairs the same rays.

    The error is as ``raycrafter.core.analysis.compute_ray_fan`` has it: the ray's image-plane y
    (x for the sagittal fan) minus the chief ray's (the ray at the middle of the fan's window,
    which counts even where an aperture stops it), NaN where the ray is stopped or lands outside the image opening.

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    field_index : int
        The field.
    pupil : numpy.ndarray
        Pupil y (x for the sagittal fan) of each point, as the fan's axis in Zemax's plot (and ``RayFanResult.pupil``):
        the actual place in the pupil, after the field's vignetting factors.

    sagittal : bool
        The fan along pupil x, with the error in image x.

    Returns
    -------
    numpy.ndarray
        The error (mm) at each point of ``pupil``.

    Raises
    ------
    ValueError
        If the vignetting factors turn the fan out of the y direction, or squash it to a point,
        so that the fan's points cannot be reached from its axis alone.
    """
    state = evaluated_state(bench.state())
    light = state.fields[field_index]
    pupil = np.asarray(pupil, dtype=float)
    along, across = np.array([0.0, 1.0]), np.zeros(2)  # the fan's two ends in nominal pupil
    pupil_x, pupil_y = (along, across) if sagittal else (across, along)
    if isinstance(light, BeamField):  # an object point has no vignetting factors
        pupil_x, pupil_y = vignetted_pupil(light, pupil_x, pupil_y)
    (start, end), (off_start, off_end) = (pupil_x, pupil_y) if sagittal else (pupil_y, pupil_x)
    slope = end - start
    if abs(slope) < 1e-12 or abs(off_end - off_start) > 1e-12:
        raise ValueError("the field's vignetting factors do not keep the fan along its pupil axis")
    nominal = np.concatenate([[0.0], (pupil - start) / slope])  # the chief ray first
    optic = build_optic(state)
    nominal_x, nominal_y = (
        (nominal, np.zeros_like(nominal))
        if sagittal
        else (
            np.zeros_like(nominal),
            nominal,
        )
    )
    rays = trace_rays(optic, launch_rays(state, light, optic, nominal_x, nominal_y))
    x, y = np.asarray(rays.x, dtype=float), np.asarray(rays.y, dtype=float)
    through = np.asarray(transmitted(rays), dtype=bool) & inside_image_aperture(state, x, y)
    position = x if sagittal else y
    return np.where(through, position, np.nan)[1:] - position[0]


def rms_spot_at_offsets(bench: Bench, field_index: int, offsets: np.ndarray) -> np.ndarray:
    """RayCrafter's RMS spot radius (mm) with the image plane moved by each of ``offsets`` (mm).

    ``Bench.through_focus`` gives a 161-point curve with a step of its own (6 um), and the
    curve is V-shaped at best focus, so interpolating it at another program's focus offsets
    overshoots there (1.9 % of the largest spot on fold_SMOD45; evaluation #141).
    RayCrafter's own ``rms_through_focus`` evaluated at the offsets pairs the same planes, with
    nothing interpolated. Offsets are as ``Bench.through_focus`` has them: positive further
    from the lenses.
    """
    spot = trace_fast(evaluated_state(bench.state())).spots[field_index]
    return rms_through_focus(spot, np.asarray(offsets, dtype=float))
