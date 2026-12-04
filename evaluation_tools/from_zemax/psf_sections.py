"""RayCrafter's PSF and Zemax's Huygens PSF, field by field (``evaluation_tools/psf_plot.py``).

RayCrafter does the calculating: ``Bench.psf(pixel_um=)`` on the pixel size of Zemax's Huygens
PSF, the chief ray's image in the middle pixel as in Zemax's grid. Nothing here is scored; the
numbers (where each peak is, how wide it is, the Strehl ratio of each grid's brightest pixel)
are written to ``zemax_comparison.json`` and quoted in the figure's caption.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench

from evaluation_tools.from_raycrafter.strehl_evidence import equal_amplitude_rays
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.psf_plot import (
    PSF_FIGURE,
    chosen_panels,
    numbers_of,
    psf_section_figure,
    section_through_peak,
)


@dataclass(frozen=True)
class FieldToDraw:
    """One field with a Zemax Huygens PSF: its name on the plot, its place in RayCrafter's
    fields and the folder of Zemax's analyses of it (``huygens_psf.txt`` and its grid)."""

    label: str
    raycrafter_index: int
    details: Path


def panel_of(bench: Bench, field: FieldToDraw) -> dict[str, Any]:
    """The two sections of one field and the numbers behind the panel (see ``psf_plot``)."""
    pixel_um = zemax.huygens_pixel_um(field.details / "huygens_psf.txt")
    theirs = zemax.grid(field.details / "huygens_psf_grid.csv")
    psf = bench.psf(field.raycrafter_index, pixel_um=pixel_um)
    panel: dict[str, Any] = {
        "label": field.label,
        "pixel_um": pixel_um,
        "zemax": section_through_peak(theirs, pixel_um),
        "zemax_strehl": float(np.nanmax(theirs)),
        "raycrafter": None,
        "raycrafter_strehl": None,
        "equal_amplitude": None,
        "declined": psf.unavailable_reason or "no PSF on the image plane",
    }
    if not np.isfinite(psf.strehl_on_grid):
        return panel
    panel["raycrafter"] = section_through_peak(psf.intensity, pixel_um)
    panel["raycrafter_strehl"] = float(psf.strehl_on_grid)
    # RayCrafter's PSF with every ray at the same amplitude, as Zemax's Huygens PSF sums them:
    # evidence for a difference of width, not a PSF a user gets (see psf_plot's docstring).
    with equal_amplitude_rays():
        equal = bench.psf(field.raycrafter_index, pixel_um=pixel_um)
    panel["equal_amplitude"] = section_through_peak(equal.intensity, pixel_um)
    return panel


def psf_section_results(
    bench: Bench, fields: list[FieldToDraw], title: str, output: Path, name: str = PSF_FIGURE
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Draw the figure and return it (``{name: path}``, empty if no field has a Huygens PSF) and
    the numbers of every field drawn.

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    fields : list of FieldToDraw
        Every field Zemax made a Huygens PSF for, in field order; the first, middle and last
        are drawn where there are more than ``psf_plot.MAX_PANELS``.
    title, output, name
        The figure's title, the design's ``raycrafter_analysis`` folder and the file's name.
    """
    if not fields:
        return {}, []
    panels = [panel_of(bench, fields[position]) for position in chosen_panels(len(fields))]
    path = psf_section_figure(panels, title, output, name)
    numbers = [
        {
            "field": panel["label"],
            "pixel_um": panel["pixel_um"],
            "zemax": numbers_of(panel["zemax"]) | {"strehl": panel["zemax_strehl"]},
            "raycrafter": panel["raycrafter"]
            and numbers_of(panel["raycrafter"]) | {"strehl": panel["raycrafter_strehl"]},
            "raycrafter_equal_amplitude": numbers_of(panel["equal_amplitude"]),
            "raycrafter_declined": None if panel["raycrafter"] else panel["declined"],
        }
        for panel in panels
    ]
    return {name: path}, numbers
