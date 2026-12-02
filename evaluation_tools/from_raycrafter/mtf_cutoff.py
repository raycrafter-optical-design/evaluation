"""Where Zemax's MTF ends, if its table shows it."""

from __future__ import annotations

import numpy as np

# Zemax's curve is given beyond the cutoff and falls to nothing there.
NOTHING = 1e-4


def zemax_cutoff_per_mm(curves: list[tuple[np.ndarray, np.ndarray]]) -> float | None:
    """The cutoff of an FFT MTF: where its curves, joined straight between samples, reach nothing.

    The last sample above nothing would read the cutoff low by up to one frequency step, so the
    frequency is interpolated linearly between that sample and the next, which is at or below
    nothing.

    Parameters
    ----------
    curves : list of tuple of numpy.ndarray
        (frequency in cycles/mm, modulation) of the tangential and sagittal curves.

    Returns
    -------
    float or None
        The largest crossing of the curves, in cycles/mm. None where a curve is still above
        nothing at the end of its table: Zemax was then asked for less than the cutoff, and the
        table does not show where it is.
    """
    crossings = []
    for frequency, values in curves:
        above = np.nonzero(values > NOTHING)[0]
        if not above.size or above[-1] == len(values) - 1:
            return None
        last = above[-1]
        fraction = (values[last] - NOTHING) / (values[last] - values[last + 1])
        crossings.append(
            float(frequency[last] + fraction * (frequency[last + 1] - frequency[last]))
        )
    return max(crossings)
