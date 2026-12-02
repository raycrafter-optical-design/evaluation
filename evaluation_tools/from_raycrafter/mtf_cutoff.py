"""Where Zemax's MTF ends, if its table shows it."""

from __future__ import annotations

import numpy as np

# Zemax's curve is given beyond the cutoff and falls to nothing there.
NOTHING = 1e-4


def zemax_cutoff_per_mm(curves: list[tuple[np.ndarray, np.ndarray]]) -> float | None:
    """The cutoff of an FFT MTF: the last frequency at which any of its curves is above nothing.

    Parameters
    ----------
    curves : list of tuple of numpy.ndarray
        (frequency in cycles/mm, modulation) of the tangential and sagittal curves.

    Returns
    -------
    float or None
        None where a curve is still above nothing at the end of its table: Zemax was then asked
        for less than the cutoff, and the table does not show where it is.
    """
    last = []
    for frequency, values in curves:
        above = np.nonzero(values > NOTHING)[0]
        if not above.size or above[-1] == len(values) - 1:
            return None
        last.append(float(frequency[above[-1]]))
    return max(last)
