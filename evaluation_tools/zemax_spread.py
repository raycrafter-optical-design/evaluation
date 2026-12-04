"""Where Zemax's own two numbers for one quantity differ, and where RayCrafter sits against them.

On a high-NA design Zemax's FFT and Huygens MTFs disagree with each other by more than the fail
limit, and its Huygens PSF Strehl ratio can disagree with the Strehl ratio of its own Wavefront Map
(or FFT PSF). "Matching Zemax" is then not well defined, so every plot and note shows both Zemax
numbers, the band between them, and RayCrafter's value against it. This module holds the numbers
(no verdicts, no tolerances: the limit used is the quantity's existing fail limit in
``pages/tolerances.py``, passed in); ``mtf_plot.py`` and ``strehl_plot.py`` draw them, and
``pages/zemax_spread.py`` writes the notes and the box.

Where Zemax gives one number only (RMS wavefront against field) there is no spread to show, and
the notes say so.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

AZIMUTHS = ("tangential", "sagittal")


def mtf_two_methods(ours: Any, fft_curves: dict, huygens_curves: dict) -> dict[str, dict]:
    """Zemax's FFT and Huygens MTF and RayCrafter's, at the frequency where the two Zemax curves
    differ most, for each azimuth.

    Parameters
    ----------
    ours : object
        RayCrafter's MTF: ``frequency``, ``tangential`` and ``sagittal``.
    fft_curves, huygens_curves : dict
        ``zemax_reference.curves()`` of ``fft_mtf_curves.csv`` and ``huygens_mtf_curves.csv``.

    Returns
    -------
    dict
        ``{"tangential": record, "sagittal": record}``; a record has ``frequency_per_mm``,
        ``zemax_fft``, ``zemax_huygens``, ``raycrafter`` (all at that frequency; RayCrafter's
        interpolated, NaN beyond its highest frequency) and ``gap`` (the two Zemax values'
        difference, equal to ``zemax_reference.fft_huygens_difference``).
    """
    records = {}
    for name in AZIMUTHS:
        fft_frequency, fft_values = fft_curves[name.capitalize()]
        huygens_frequency, huygens_values = huygens_curves[name.capitalize()]
        inside = fft_frequency <= huygens_frequency[-1]
        frequency = fft_frequency[inside]
        fft = fft_values[inside]
        huygens = np.interp(frequency, huygens_frequency, huygens_values)
        widest = int(np.argmax(np.abs(huygens - fft)))
        ours_frequency = np.asarray(ours.frequency)
        reaches = len(ours_frequency) > 0 and frequency[widest] <= ours_frequency[-1]
        records[name] = {
            "frequency_per_mm": float(frequency[widest]),
            "zemax_fft": float(fft[widest]),
            "zemax_huygens": float(huygens[widest]),
            "raycrafter": float(
                np.interp(frequency[widest], ours_frequency, getattr(ours, name))
                if reaches
                else math.nan
            ),
            "gap": float(abs(huygens[widest] - fft[widest])),
        }
    return records


def band_position(value: float, first: float, second: float, limit: float) -> dict[str, Any]:
    """Where a value lies against the band between two Zemax numbers.

    Parameters
    ----------
    value : float
        RayCrafter's number.
    first, second : float
        Zemax's two numbers (either order).
    limit : float
        The quantity's fail limit: a value outside the band by more than this is "outside"; by
        up to this, "beside" it.

    Returns
    -------
    dict
        ``where`` ("inside", "beside", "outside", or "unknown" for a NaN), ``outside_by`` (0 inside
        the band) and ``nearest_curve`` (distance to the nearer of the two Zemax numbers).
    """
    if not math.isfinite(value):
        return {"where": "unknown", "outside_by": math.nan, "nearest_curve": math.nan}
    low, high = min(first, second), max(first, second)
    outside_by = max(low - value, value - high, 0.0)
    if outside_by == 0.0:
        where = "inside"
    elif outside_by <= limit:
        where = "beside"
    else:
        where = "outside"
    return {
        "where": where,
        "outside_by": outside_by,
        "nearest_curve": min(abs(value - first), abs(value - second)),
    }


def strehl_numbers(strehl: dict) -> dict[str, float]:
    """Zemax's Strehl numbers at one field, labelled, from a ``strehl_evidence`` entry: the
    Huygens PSF's printed Strehl ratio, the Strehl ratio of its Wavefront Map (the peak of the
    diffraction image of that wavefront) and the peak of its FFT PSF read as a Strehl ratio, each
    only where Zemax made it. Empty if the entry has no Huygens number."""
    labels = {
        "zemax": "Zemax Huygens PSF",
        "zemax_wavefront_map_strehl": "Zemax Wavefront Map",
        "zemax_fft_psf_peak": "Zemax FFT PSF peak",
    }
    return {
        label: float(strehl[key])
        for key, label in labels.items()
        if strehl.get(key) is not None and math.isfinite(strehl[key])
    }


def strehl_spread(strehl: dict) -> float:
    """The largest difference between Zemax's own Strehl numbers at a field
    (``strehl_numbers``); 0 where it has only one."""
    values = list(strehl_numbers(strehl).values())
    return max(values) - min(values) if len(values) > 1 else 0.0
