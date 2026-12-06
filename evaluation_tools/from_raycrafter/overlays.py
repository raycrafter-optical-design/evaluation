"""Putting Zemax's points on RayCrafter's own plots: units and axis limits."""

from __future__ import annotations

from typing import Any

import numpy as np


def per_mm(axis_label: str) -> float:
    """What one millimetre is in the unit an axis label names, e.g. ``"RMS radius (um)"``."""
    for unit, factor in (("(um)", 1000.0), ("(µm)", 1000.0), ("(μm)", 1000.0), ("(mm)", 1.0)):
        if unit in axis_label:
            return factor
    raise ValueError(f"no length unit in the axis label {axis_label!r}")


def widen_to_include(axes: Any, x: np.ndarray, y: np.ndarray, margin: float = 0.03) -> None:
    """Widen the axes' limits where needed so that no point of an overlay is cut off.

    Limits are never narrowed, and an inverted axis stays inverted.
    """
    for values, get_limits, set_limits in (
        (x, axes.get_xlim, axes.set_xlim),
        (y, axes.get_ylim, axes.set_ylim),
    ):
        finite = np.asarray(values, dtype=float)
        finite = finite[np.isfinite(finite)]
        if not finite.size:
            continue
        first, last = get_limits()
        low, high = min(first, last), max(first, last)
        room = margin * (high - low)
        if finite.min() < low:
            low = finite.min() - room
        if finite.max() > high:
            high = finite.max() + room
        set_limits((low, high) if first <= last else (high, low))


def field_curvature_overlay(
    axes: Any, angle_deg: np.ndarray, shift_mm: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Zemax's field curvature as the (x, y) to plot on RayCrafter's field curvature axes.

    RayCrafter draws the focus shift on x, in um or mm (``plot_geometry.field_curvature_axis``
    picks by size), against the field angle on y. The shift axis is the one whose label names a
    length unit, so a change of unit or of orientation is followed, not assumed.

    Parameters
    ----------
    axes : matplotlib.axes.Axes
        RayCrafter's field curvature axes.
    angle_deg, shift_mm : numpy.ndarray
        Zemax's field angle (degrees) and focus shift (mm, with the sign already applied).

    Returns
    -------
    x, y : numpy.ndarray
        The points to plot, in the units of the axes.
    """
    for shift_on_x, label in ((True, axes.get_xlabel()), (False, axes.get_ylabel())):
        try:
            shifts = np.asarray(shift_mm, dtype=float) * per_mm(label)
        except ValueError:
            continue
        angles = np.asarray(angle_deg, dtype=float)
        return (shifts, angles) if shift_on_x else (angles, shifts)
    raise ValueError(f"no length unit on either axis: {axes.get_xlabel()!r}, {axes.get_ylabel()!r}")
