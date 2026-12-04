"""Zemax's MTF curves over RayCrafter's plot, in the colour and markers of ``plot_style``.

Zemax's FFT MTF is drawn as open circles (tangential) and squares (sagittal), as everywhere; its
Huygens MTF, where the run has one, as crosses (tangential) and plus signs (sagittal), in the same
red. Both are drawn because they weight the pupil differently where its ray density in direction
cosine varies, and then neither is a reference for RayCrafter (``pages/diffraction_rows.py``).
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.plot_style import ZEMAX_COLOUR, ZEMAX_MARKS

FFT_MARKS = (("Tangential", ZEMAX_MARKS), ("Sagittal", {**ZEMAX_MARKS, "marker": "s"}))
HUYGENS_MARKS = (
    ("Tangential", {"color": ZEMAX_COLOUR, "ls": "none", "marker": "x", "ms": 6, "mew": 1.4}),
    ("Sagittal", {"color": ZEMAX_COLOUR, "ls": "none", "marker": "+", "ms": 7, "mew": 1.4}),
)


GEOMETRIC_MARKS = (
    ("Tangential", {"color": ZEMAX_COLOUR, "ls": "none", "marker": "^", "ms": 5, "mfc": "none"}),
    ("Sagittal", {"color": ZEMAX_COLOUR, "ls": "none", "marker": "v", "ms": 5, "mfc": "none"}),
)


def plot_zemax_mtf(
    axes: Any,
    fft_curves: dict,
    huygens_curves: dict | None = None,
    every: int = 15,
    huygens_every: int = 7,
    geometric_curves: dict | None = None,
) -> None:
    """Draw Zemax's MTF curves on ``axes``.

    Parameters
    ----------
    axes : matplotlib.axes.Axes
        RayCrafter's MTF plot.
    fft_curves : dict
        ``zemax_reference.curves()`` of ``fft_mtf_curves.csv``: ``Tangential`` and ``Sagittal``
        as (frequency, MTF).
    huygens_curves : dict, optional
        The same of ``huygens_mtf_curves.csv``; drawn if given.
    every : int
        Draw every this-many points of the FFT curves (they are finely spaced), and
        ``huygens_every`` of the Huygens curves (a point every few cycles/mm), starting at the
        fourth so that the two sets of marks do not sit on one another.
    geometric_curves : dict, optional
        The same of ``geometric_mtf_curves.csv`` (rays only, no diffraction); drawn with every
        point (it is on a coarse grid) as triangles.
    """
    prefix = "Zemax FFT" if huygens_curves else "Zemax"
    for name, marks in FFT_MARKS:
        frequency, values = fft_curves[name]
        axes.plot(frequency[::every], values[::every], **marks, label=f"{prefix}, {name.lower()}")
    for name, marks in HUYGENS_MARKS if huygens_curves else ():
        frequency, values = huygens_curves[name]
        axes.plot(
            frequency[3::huygens_every],
            values[3::huygens_every],
            **marks,
            label=f"Zemax Huygens, {name.lower()}",
        )
    for name, marks in GEOMETRIC_MARKS if geometric_curves else ():
        frequency, values = geometric_curves[name]
        axes.plot(frequency, values, **marks, label=f"Zemax Geometric, {name.lower()}")
