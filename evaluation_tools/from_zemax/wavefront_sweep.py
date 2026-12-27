"""RayCrafter's wavefront against field at chosen angles, a few at a time.

``Bench.wavefront_vs_field`` takes equal steps of angle, and traces them all at once. Zemax's
equal steps of a field *height* are not equal steps of angle. A sweep fine enough to interpolate
(201 angles at every wavelength) needs over 3 GB of memory on a design whose rays are aimed at the
stop (US005899585_Example01P), so RayCrafter is asked for each of Zemax's angles by itself.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
from raycrafter import Bench

SAME_ANGLE_DEG = 1e-9  # closer angles than this are one angle


@dataclass(frozen=True)
class WavefrontAtAngles:
    """RayCrafter's wavefront at chosen angles, named as in its own ``WavefrontVsFieldResult``.

    Attributes
    ----------
    angles_deg : numpy.ndarray
        The angles, ascending from 0.
    wavelengths_nm : list of float
        The wavelengths of the design's fields.
    rms_waves, strehl, strehl_bound : numpy.ndarray
        One row per wavelength, one column per angle.
    """

    angles_deg: np.ndarray
    wavelengths_nm: list[float]
    rms_waves: np.ndarray
    strehl: np.ndarray
    strehl_bound: np.ndarray


def wavefront_at_angles(
    bench: Bench, field_index: int, angles_deg: Iterable[float]
) -> WavefrontAtAngles:
    """RayCrafter's RMS wavefront and Strehl ratio at chosen angles, each asked for by itself.

    Parameters
    ----------
    bench : raycrafter.Bench
        The design.
    field_index : int
        The field that is swung through the angles.
    angles_deg : iterable of float
        The angles in front of the first lens; their size is used, and the axis is added.

    Raises
    ------
    ValueError
        If every angle is 0: there is nothing to sweep.
    """
    wanted: list[float] = []
    for angle in sorted(abs(float(angle)) for angle in angles_deg):
        if angle > SAME_ANGLE_DEG and (not wanted or angle - wanted[-1] > SAME_ANGLE_DEG):
            wanted.append(angle)
    if not wanted:
        raise ValueError("no angle but the axis was given")

    # Each sweep is the axis and one angle; the axis is kept from the first.
    sweeps = [bench.wavefront_vs_field(field_index, angle, points=2) for angle in wanted]

    def curve(name: str) -> np.ndarray:
        first = np.asarray(getattr(sweeps[0], name), dtype=float)[:, :1]
        rest = [np.asarray(getattr(sweep, name), dtype=float)[:, 1:] for sweep in sweeps]
        return np.hstack([first, *rest])

    return WavefrontAtAngles(
        angles_deg=np.array([0.0, *wanted]),
        wavelengths_nm=list(sweeps[0].wavelengths_nm),
        rms_waves=curve("rms_waves"),
        strehl=curve("strehl"),
        strehl_bound=curve("strehl_bound"),
    )
