"""Whether a Zemax Huygens MTF can be trusted as a reference (evaluation #86).

A Huygens MTF is the transform of a Huygens PSF made on a window of ``image samples x pixel``. It
has a value only every ``1 / window`` cycles/mm (Zemax fills the gaps between), and sees nothing
of the light that falls outside the window. A window not much larger than the spot, or a
frequency step of tens of cycles/mm, makes the curve a coarse and truncated one, and a
difference from RayCrafter's MTF is then no evidence about RayCrafter. Until a run has a window
and step that meet these limits, the MTF row keeps the rule it had without a Huygens MTF.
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
