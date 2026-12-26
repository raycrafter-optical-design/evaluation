"""RayCrafter's MTF at the frequencies Zemax printed, where Zemax's own FFT or Huygens MTF is the
reference (raycrafter #440).

``Bench.mtf`` gives points where its curve bends, so they lie closest together round a null, just
where a straight line between two of Zemax's points is furthest from Zemax's curve: read there,
the difference would be that of the line. So RayCrafter is asked for its MTF at Zemax's own
frequencies (``Bench.mtf(frequencies=...)``, each worked out, none interpolated), and nothing is read
between Zemax's points. Where the exact MTF of Zemax's rays is the reference
(``exact_mtf_comparison``) it is worked out at any frequency, and RayCrafter's own are kept.

Far from focus RayCrafter's own curve ends long before the cutoff, where it has faded. The
comparison does not end there: RayCrafter is asked for its MTF at every frequency of Zemax's, and
the exact MTF and the cutoff are compared on its curve carried on by those (``carried_on``). Where
it then gives no number (NaN), the row fails.

RayCrafter gives its MTF of several wavelengths together only at frequencies of its own, so for a
design with more than one, that MTF is compared there, as before.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from typing import Any

import numpy as np

from evaluation_tools.from_raycrafter.geometric_mtf import is_geometric
from evaluation_tools.from_raycrafter.mtf_cutoff import ends_before_the_cutoff

# Recorded beside a difference taken at Zemax's frequencies, for the note of its row
COMPARED_AT = "compared_at"
ZEMAX_FREQUENCIES = "the frequencies Zemax printed"

MtfAt = Callable[[dict], Any]  # Zemax's curves -> RayCrafter's MTF to compare with them


def zemax_frequencies(curves: dict, highest_per_mm: float) -> np.ndarray:
    """Zemax's frequencies (cycles/mm) of both azimuths, each once and in order, up to
    ``highest_per_mm``.

    Parameters
    ----------
    curves : dict
        ``{"Tangential": (frequency, value), "Sagittal": (...)}`` (``zemax_reference``).
    highest_per_mm : float
        RayCrafter's cutoff, beyond which both programs have nothing; infinite for them all.
    """
    every = np.unique(np.concatenate([curves[name][0] for name in ("Tangential", "Sagittal")]))
    return every[every <= highest_per_mm]


def curve_ends_early(ours: Any) -> bool:
    """Whether RayCrafter's curve ends before the cutoff (``mtf_cutoff.ends_before_the_cutoff``);
    False where it has no curve at all, as for collimated light."""
    if not len(ours.frequency):
        return False
    return ends_before_the_cutoff(
        [float(ours.limit_tangential[-1]), float(ours.limit_sagittal[-1])]
    )


def carried_on(ours: Any, there: Any) -> Any:
    """RayCrafter's curve at its own frequencies, carried on past its end by ``there``, the same
    MTF at Zemax's, where it ends before the cutoff; elsewhere ``ours`` itself."""
    if there is ours or not curve_ends_early(ours):
        return ours
    beyond = np.asarray(there.frequency) > ours.frequency[-1]
    whole = copy.copy(ours)
    for name in ("frequency", "tangential", "sagittal", "limit_tangential", "limit_sagittal"):
        parts = [np.asarray(getattr(ours, name)), np.asarray(getattr(there, name))[beyond]]
        setattr(whole, name, np.concatenate(parts))
    return whole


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
        highest = math.inf if curve_ends_early(ours) else float(ours.frequency[-1])
        frequencies = zemax_frequencies(curves, highest)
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
