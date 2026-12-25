"""RayCrafter's MTF, and Zemax's own two, against the MTF of Zemax's own rays (``exact_mtf.py``;
evaluation #265), for the two comparisons (``compare_raycrafter.py`` and
``from_raycrafter/compare_zemax.py``)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.differences import worst_absolute
from evaluation_tools.from_zemax.exact_mtf import exact_mtf

AZIMUTHS = ("tangential", "sagittal")


def one_wavelength(bench: Any) -> bool:
    """Whether a bench's fields share one wavelength, so that its MTF of all the wavelengths is of
    the one Zemax's rays were traced at."""
    return len({round(field.wavelength_nm, 6) for field in bench.fields}) == 1


def against_exact(ours: Any, details: Path, fft: dict, huygens: dict | None = None) -> dict:
    """An MTF of RayCrafter's against that of Zemax's rays, at each of RayCrafter's frequencies.

    Parameters
    ----------
    ours : MtfResult
        ``frequency`` (cycles/mm), ``tangential`` and ``sagittal``.
    details : pathlib.Path
        The field's folder of Zemax analyses.
    fft, huygens : dict
        Zemax's own curves (``zemax_reference.mtf_to_compare``), to say how far they are from it.

    Returns
    -------
    dict
        ``tangential`` and ``sagittal`` (RayCrafter's largest difference), ``zemax_fft`` and
        ``zemax_huygens`` (the largest of Zemax's own MTFs, as far as they go) and the guards'
        numbers; or ``not_computed`` and ``refused_by``.
    """
    exact = exact_mtf(details, ours.frequency)
    if "not_computed" in exact:
        return exact
    found = {name: value for name, value in exact.items() if name not in AZIMUTHS}
    for name in AZIMUTHS:
        found[name] = worst_absolute(getattr(ours, name), exact[name])
    for method, curves in (("zemax_fft", fft), ("zemax_huygens", huygens)):
        if curves is None:
            continue
        differences = []
        for name in AZIMUTHS:
            frequency, values = curves[name.capitalize()]
            inside = ours.frequency <= frequency[-1]
            there = np.interp(ours.frequency[inside], frequency, values)
            differences.append(worst_absolute(there, exact[name][inside]))
        found[method] = max(differences)
    return found


def exact_curves(details: Path, frequencies_per_mm: np.ndarray) -> dict | None:
    """The curves to draw, ``{"Tangential": (frequency, MTF), ...}``; None where there are none."""
    if not len(frequencies_per_mm):
        return None
    exact = exact_mtf(details, frequencies_per_mm)
    if "not_computed" in exact:
        return None
    return {name.capitalize(): (frequencies_per_mm, exact[name]) for name in AZIMUTHS}
