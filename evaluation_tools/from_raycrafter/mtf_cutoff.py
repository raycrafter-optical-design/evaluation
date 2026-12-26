"""Where Zemax's MTF ends, if its table shows it."""

from __future__ import annotations

import numpy as np

# Zemax's curve is given beyond the cutoff and falls to nothing there.
NOTHING = 1e-4
# A cutoff is read only where the curve still shows it, somewhere in the last 10 % before it: an
# aberration-free round pupil's MTF is 0.037 at 90 % of its cutoff, and an aberrated pupil's
# lobes reach some 5e-3 there (cut_cone_object_point), but a strongly aberrated one has faded
# into noise long before (raycrafter #391: the f/5 sphere, 5e-4 or less beyond 140 of 363).
READABLE_AT = 0.9
READABLE_ABOVE = 1e-3
# A round pupil's MTF without aberrations falls below this only in the last 5 % before the cutoff
LIMIT_NEAR_THE_CUTOFF = 1e-2
# Why no cutoff is compared where RayCrafter gives no curve that far; the page says it too
ENDS_EARLY = "RayCrafter gives no MTF as far as the cutoff"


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


def stops_on_a_null(
    curves: list[tuple[np.ndarray, np.ndarray]], expected_cutoff_per_mm: float
) -> bool:
    """True where a curve first reaches nothing at the last sample of a table that ends short of
    ``expected_cutoff_per_mm`` (RayCrafter's own cutoff).

    Such a table shows the curve reach nothing but not stay there: its last sample may be a null
    between side lobes, not the cutoff (evaluation #293: a Huygens table that ends at 300 cycles/mm
    on a null, 9e-05 after a 5e-3 lobe, against RayCrafter's 344). As where the curve is still
    above nothing at the end, Zemax was asked for less than the cutoff, and the table does not
    show where it is. A table that reaches RayCrafter's cutoff is read as before.
    """
    for frequency, values in curves:
        above = np.nonzero(np.asarray(values) > NOTHING)[0]
        last_sample = len(values) - 1
        if above.size and above[-1] == last_sample - 1 and frequency[-1] < expected_cutoff_per_mm:
            return True
    return False


def cutoff_is_readable(curves: list[tuple[np.ndarray, np.ndarray]], cutoff_per_mm: float) -> bool:
    """True if some curve rises above ``READABLE_ABOVE`` between ``READABLE_AT`` of the cutoff
    and the cutoff.

    Where every curve stays below that there, the crossing of ``NOTHING`` is where noise ends,
    not where the cone does, and no cutoff is compared.
    """
    for frequency, values in curves:
        band = (frequency >= READABLE_AT * cutoff_per_mm) & (frequency <= cutoff_per_mm)
        if np.any(np.asarray(values)[band] > READABLE_ABOVE):
            return True
    return False


def ends_before_the_cutoff(limits_at_the_end: list[float]) -> bool:
    """True where RayCrafter's curve ends while an MTF without aberrations is still well above
    nothing there, so that its last frequency is not the cutoff.

    Far from focus RayCrafter gives its curve only as far as there is something to show, a few
    percent of the way (raycrafter #440: 22 of 826 cycles/mm on oap_built_90deg at 1 degree, where
    the limit is still 0.96). Elsewhere its curve ends at the cutoff, where the limit is 0 to 7e-4.

    Parameters
    ----------
    limits_at_the_end : list of float
        RayCrafter's diffraction limit, tangential and sagittal, at the last frequency of its curve.
    """
    return min(limits_at_the_end) > LIMIT_NEAR_THE_CUTOFF
