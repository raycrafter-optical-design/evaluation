"""Whether a Zemax Huygens MTF can be trusted as a reference (evaluation #86).

A Huygens MTF is the transform of a Huygens PSF made on a window of ``image samples x pixel``. It
has a value only every ``1 / window`` cycles/mm (Zemax fills the gaps between), and sees nothing
of the light that falls outside the window. A window not much larger than the spot, or a
frequency step of tens of cycles/mm, makes the curve a coarse and truncated one, and a
difference from RayCrafter's MTF is then no evidence about RayCrafter. Until a run has a window
and step that meet these limits, the MTF row keeps the rule it had without a Huygens MTF.

Separately, on a curved image surface met off its normal by the chief ray, Zemax's Huygens MTF is
not used as a reference whatever its grid (``huygens_mtf_unexplained_reason``, evaluation #264).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from evaluation_tools.from_zemax import zemax_settings

# The frequency step of the Huygens MTF (cycles/mm) must not exceed this: the MTFs compared
# fall over some hundreds of cycles/mm, and Zemax interpolates between the steps.
MAX_FREQUENCY_STEP_PER_MM = 10.0
# The window must be at least this many times the geometric spot's diameter, so that the spot
# and the first diffraction rings are inside it.
MIN_WINDOW_OVER_SPOT = 2.0


def spot_diameter_um(rays: dict[str, np.ndarray]) -> float:
    """Twice the largest distance (um) of Zemax's rays that get through from their mean point on
    the image (``X``, ``Y`` in mm), or NaN if none gets through."""
    kept = rays["vignetteCode"] == 0
    if not kept.any():
        return float("nan")
    x, y = rays["X"][kept], rays["Y"][kept]
    return float(2000.0 * np.hypot(x - x.mean(), y - y.mean()).max())


def huygens_mtf_untrusted_reason(
    sampling: dict[str, Any], field: int, rays: dict[str, np.ndarray]
) -> str | None:
    """Why the Huygens MTF of a field cannot be trusted, or None if it can.

    Parameters
    ----------
    sampling : dict
        The ``sampling`` of the run's settings (``run.json``).
    field : int
        Zemax's field number, from 1.
    rays : dict
        Zemax's rays of the field (``zemax_reference.rays_by``).
    """
    window_um, step_per_mm = zemax_settings.huygens_mtf_window_um(sampling, field)
    spot_um = spot_diameter_um(rays)
    problems = []
    if step_per_mm > MAX_FREQUENCY_STEP_PER_MM:
        problems.append(
            f"its frequency step is {step_per_mm:.1f} cycles/mm (over {MAX_FREQUENCY_STEP_PER_MM:g})"
        )
    if window_um < MIN_WINDOW_OVER_SPOT * spot_um:
        problems.append(
            f"its image window is {window_um:.1f} um against a geometric spot {spot_um:.1f} um "
            f"across (under {MIN_WINDOW_OVER_SPOT:g} times)"
        )
    return " and ".join(problems) or None


# The chief ray counts as off the surface's normal beyond this angle (degrees). It is only a
# floor against rounding: the rule does not depend on how large the tilt is (evaluation #264).
MIN_TILT_DEG = 0.1


def chief_ray_tilt_deg(normal: np.ndarray | None, direction: np.ndarray) -> float:
    """The angle (degrees) between the chief ray and the image surface's normal there.

    Parameters
    ----------
    normal : numpy.ndarray or None
        The unit normal of the image surface at the chief ray's point (RayCrafter's
        ``image_normal``), or None where the surface is flat or has no tilt there: then the
        angle is 0 from the axis, which is what the chief ray is compared with.
    direction : numpy.ndarray
        The chief ray's direction cosines (L, M, N) in the image space.
    """
    direction = np.asarray(direction, dtype=float)
    direction = direction / np.linalg.norm(direction)
    axis = np.array([0.0, 0.0, 1.0]) if normal is None else np.asarray(normal, dtype=float)
    return float(np.degrees(np.arccos(np.clip(abs(direction @ axis), 0.0, 1.0))))


def huygens_mtf_unexplained_reason(
    surface_is_curved: bool, normal: np.ndarray | None, direction: np.ndarray
) -> str | None:
    """Why Zemax's Huygens MTF is not the reference at a field: the image surface is curved and
    the chief ray meets it off its normal (evaluation #264), or None.

    There Zemax's Huygens MTF disagreed with its own FFT MTF and with the transform of its own
    Huygens PSF (by 0.36 on ``conic_image_paraboloid_r4``, where the FFT MTF and the PSF agreed
    with RayCrafter's). It is the curved surface, not the tilt: on the flat tangent plane at the same
    chief ray the two MTFs are within 0.02 (Zemax run of 2026-12-25). What Zemax does on the
    curved surface is not known. The operator's decision (2026-12-24): such a field is scored
    against the FFT MTF, and the Huygens MTF is shown, not judged. On axis, or on a flat image,
    nothing changes.

    Parameters
    ----------
    surface_is_curved : bool
        Whether the image surface is not flat (``ImageShape.is_flat`` is False).
    normal, direction : see ``chief_ray_tilt_deg``.
    """
    if not surface_is_curved:
        return None
    tilt = chief_ray_tilt_deg(normal, direction)
    if tilt <= MIN_TILT_DEG:
        return None
    return f"the chief ray is {tilt:.1f} deg off the curved image's normal"
