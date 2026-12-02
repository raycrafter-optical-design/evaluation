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
