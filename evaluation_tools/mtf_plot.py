"""Zemax's MTF curves over RayCrafter's plot, in the colour and markers of ``plot_style``.

Zemax's FFT MTF is drawn as open circles (tangential) and squares (sagittal), as everywhere; its
Huygens MTF, where the run has one, as crosses (tangential) and plus signs (sagittal), in the same
red. Both are drawn because they weight the pupil differently where its ray density in direction
cosine varies, and then neither is a reference for RayCrafter (``pages/diffraction_rows.py``).

Where there is a Huygens MTF the band between the two Zemax curves is shaded, each curve is also
drawn as a thin line, and a note on the plot gives how far apart they are against the scale S
(``tolerances.MTF.partial``), so that "matching Zemax" is seen to be a range, not a line.

Where the exact MTF of Zemax's own rays is the reference (``pages/mtf_reference.py``) it is drawn
too, as a solid line in the same red (tangential) and a dash-dotted one (sagittal).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from evaluation_tools.pages.tolerances import MTF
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

EXACT_STYLES = (("Tangential", "-"), ("Sagittal", "-."))


def zemax_band(fft_curves: dict, huygens_curves: dict, name: str) -> tuple:
    """The band between Zemax's FFT and Huygens MTF of one azimuth, on the FFT frequencies up to
    the highest the Huygens MTF reaches: ``(frequency, lower, upper)``."""
    fft_frequency, fft_values = fft_curves[name]
    huygens_frequency, huygens_values = huygens_curves[name]
    inside = fft_frequency <= huygens_frequency[-1]
    huygens = np.interp(fft_frequency[inside], huygens_frequency, huygens_values)
    fft = fft_values[inside]
    return fft_frequency[inside], np.minimum(fft, huygens), np.maximum(fft, huygens)


def widest_gap(fft_curves: dict, huygens_curves: dict) -> float:
    """The largest distance between Zemax's two MTF curves over both azimuths."""
    gaps = [
        (upper - lower).max()
        for _, lower, upper in (
            zemax_band(fft_curves, huygens_curves, name) for name in ("Tangential", "Sagittal")
        )
    ]
    return float(max(gaps))


def plot_zemax_mtf(
    axes: Any,
    fft_curves: dict,
    huygens_curves: dict | None = None,
    every: int = 15,
    huygens_every: int = 7,
    geometric_curves: dict | None = None,
    exact_curves: dict | None = None,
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
    exact_curves : dict, optional
        The exact MTF of Zemax's own rays (``exact_mtf_comparison.exact_curves``).
    """
    for name, style in EXACT_STYLES if exact_curves else ():
        axes.plot(
            *exact_curves[name],
            color=ZEMAX_COLOUR,
            ls=style,
            lw=1.3,
            zorder=9,
            label=f"Zemax's rays, exact, {name.lower()}",
        )
    prefix = "Zemax FFT" if huygens_curves else "Zemax"
    if huygens_curves:
        _draw_band(axes, fft_curves, huygens_curves)
        for line in axes.get_lines():  # RayCrafter's own curves, named so the legend says whose
            if line.get_label() in ("tangential", "sagittal"):
                line.set_label(f"RayCrafter, {line.get_label()}")
    for name, marks in FFT_MARKS:
        frequency, values = fft_curves[name]
        if huygens_curves:
            axes.plot(frequency, values, color=ZEMAX_COLOUR, lw=0.8, alpha=0.7, zorder=8)
        axes.plot(frequency[::every], values[::every], **marks, label=f"{prefix}, {name.lower()}")
    for name, marks in HUYGENS_MARKS if huygens_curves else ():
        frequency, values = huygens_curves[name]
        axes.plot(frequency, values, color=ZEMAX_COLOUR, lw=0.8, ls="--", alpha=0.7, zorder=8)
        axes.plot(
            frequency[3::huygens_every],
            values[3::huygens_every],
            **marks,
            label=f"Zemax Huygens, {name.lower()}",
        )
    for name, marks in GEOMETRIC_MARKS if geometric_curves else ():
        frequency, values = geometric_curves[name]
        axes.plot(frequency, values, **marks, label=f"Zemax Geometric, {name.lower()}")


POP_MARKS = (
    ("Tangential", {"color": ZEMAX_COLOUR, "ls": "none", "marker": "D", "ms": 4, "mfc": "none"}),
    ("Sagittal", {"color": ZEMAX_COLOUR, "ls": "none", "marker": "d", "ms": 5, "mfc": "none"}),
)


def plot_pop_mtf(axes: Any, pop_curves: dict, marks_shown: int = 40) -> None:
    """Draw the MTF of Zemax's Physical Optics Propagation (``pop_mtf.curves_of``) on ``axes``,
    as a thin line with open diamonds (tangential) and thin diamonds (sagittal) in Zemax's red,
    as far as the frequency axis goes (about ``marks_shown`` marks: its frequency step can be
    fine)."""
    limit = axes.get_xlim()[1]
    for name, marks in POP_MARKS:
        frequency, values = pop_curves[name]
        shown = frequency <= limit
        step = max(1, int(shown.sum()) // marks_shown)
        axes.plot(frequency[shown], values[shown], color=ZEMAX_COLOUR, lw=0.6, alpha=0.5)
        axes.plot(
            frequency[shown][::step],
            values[shown][::step],
            **marks,
            label=f"Zemax POP, {name.lower()}",
        )


def _draw_band(axes: Any, fft_curves: dict, huygens_curves: dict) -> None:
    """Shade the band between Zemax's two MTFs (both azimuths, one legend entry that says how wide
    it is against the scale S)."""
    gap = widest_gap(fft_curves, huygens_curves)
    verdict = f"more than the {MTF.partial:g} scale S" if gap > MTF.partial else "within the limit"
    for position, name in enumerate(("Tangential", "Sagittal")):
        frequency, lower, upper = zemax_band(fft_curves, huygens_curves, name)
        axes.fill_between(
            frequency,
            lower,
            upper,
            color=ZEMAX_COLOUR,
            alpha=0.15,
            lw=0,
            zorder=1,
            label=(
                f"Band between Zemax FFT and Huygens:\nup to {gap:.3f} apart, {verdict}"
                if position == 0
                else None
            ),
        )
