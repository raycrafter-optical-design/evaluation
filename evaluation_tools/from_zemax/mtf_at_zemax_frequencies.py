"""RayCrafter's MTF at the frequencies Zemax printed, where Zemax's own FFT or Huygens MTF is the
reference (raycrafter #440).

``Bench.mtf`` gives points where its curve bends, so they lie closest together round a null, just
where a straight line between two of Zemax's points is furthest from Zemax's curve: read there,
the difference would be that of the line. So RayCrafter is asked for its MTF at Zemax's own
frequencies (``Bench.mtf(frequencies=...)``, each worked out, none interpolated), and nothing is read
between Zemax's points. Where the exact MTF of Zemax's rays is the reference
(``exact_mtf_comparison``) it is worked out at any frequency, and RayCrafter's own are kept.

RayCrafter gives its MTF of several wavelengths together only at frequencies of its own, so for a
design with more than one, that MTF is compared there, as before.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from evaluation_tools.from_raycrafter.geometric_mtf import is_geometric

# Recorded beside a difference taken at Zemax's frequencies, for the note of its row
COMPARED_AT = "compared_at"
ZEMAX_FREQUENCIES = "the frequencies Zemax printed"

MtfAt = Callable[[dict], Any]  # Zemax's curves -> RayCrafter's MTF to compare with them


def zemax_frequencies(curves: dict, highest_per_mm: float) -> np.ndarray:
    """Zemax's frequencies (cycles/mm) of both azimuths, each once and in order, up to
    ``highest_per_mm``, RayCrafter's cutoff: beyond it both programs have nothing.

    Parameters
    ----------
    curves : dict
        ``{"Tangential": (frequency, value), "Sagittal": (...)}`` (``zemax_reference``).
    highest_per_mm : float
        The last of RayCrafter's own frequencies.
    """
    every = np.unique(np.concatenate([curves[name][0] for name in ("Tangential", "Sagittal")]))
    return every[every <= highest_per_mm]


def at_zemax_frequencies(bench: Any, index: int, ours: Any) -> MtfAt:
    """How to get RayCrafter's one-wavelength MTF of a field at the frequencies of a curve of Zemax's.

    Parameters
    ----------
    bench : raycrafter.Bench
        RayCrafter with the design loaded.
    index : int
        The field, in RayCrafter's order.
    ours : MtfResult
        Its MTF at RayCrafter's own frequencies (``bench.mtf(index)``).

    Returns
    -------
    callable
        Given Zemax's curves, RayCrafter's MTF at their frequencies; ``ours`` itself where there
        is no diffraction MTF to compare (none at all, or the geometric one in its place).
    """

    def compared(curves: dict) -> Any:
        if not len(ours.frequency) or is_geometric(ours):
            return ours
        frequencies = zemax_frequencies(curves, float(ours.frequency[-1]))
        if not frequencies.size:
            return ours
        there = bench.mtf(index, frequencies=frequencies)
        if is_geometric(there):
            raise ValueError(
                "RayCrafter gives a diffraction MTF at its own frequencies and a geometric one at "
                "Zemax's: they cannot be one comparison"
            )
        return there

    return compared
