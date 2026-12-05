"""The words under RayCrafter's PSF figure and the link from Optiland's, from the numbers in
``zemax_comparison.json`` (``from_zemax/psf_sections.py``). Nothing here is a verdict."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from evaluation_tools.designs import single_file
from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.from_zemax.zemax_glass import zmx_text
from evaluation_tools.pages.concise import MORE_MARK

OPTILAND_ISSUE = "https://github.com/raycrafter-optical-design/evaluation/issues/12"


def has_ideal_lens(design_dir: Path) -> bool:
    """Whether the design's Zemax file has an ideal (paraxial) surface, the surface type whose
    off-axis optical path Optiland gets wrong (evaluation #12).

    A black-box lens has no Zemax file in git (the vendor's is not committed), so the surface
    types of our Zemax run are read instead.
    """
    if not list(design_dir.glob("*.[zZ][mM][xX]")):
        description = zemax_reference.reference_folder(design_dir) / "own_fields" / "system.json"
        surfaces = json.loads(description.read_text(encoding="utf-8"))["surfaces"]
        return any(row["type"] == "Paraxial" for row in surfaces)
    text = zmx_text(single_file(design_dir, ".zmx").read_bytes())
    return re.search(r"(?m)^\s*TYPE\s+PARAXIAL\b", text) is not None


def largest_percent_gap(sections: list[dict], key: str) -> float:
    """The largest difference of the section's FWHM from Zemax's, as a percentage of Zemax's,
    over the fields where RayCrafter has one."""
    gaps = [
        100 * abs(entry[key]["fwhm_um"] - entry["zemax"]["fwhm_um"]) / entry["zemax"]["fwhm_um"]
        for entry in sections
        if entry.get(key)
    ]
    return max(gaps) if gaps else float("nan")


def raycrafter_caption(sections: list[dict]) -> str:
    """What the figure shows, and the numbers that say how well the two agree; nothing is scored.

    Parameters
    ----------
    sections : list of dict
        ``psf_sections`` of the system's entry in ``zemax_comparison.json``.
    """
    with_ours = [entry for entry in sections if entry["raycrafter"]]
    declined = [entry["field"] for entry in sections if not entry["raycrafter"]]
    text = (
        "RayCrafter's PSF against Zemax's Huygens PSF: a section along y through each peak, "
        "scaled to its peak, in µm from the chief ray's image."
    )
    if declined:
        text += f" RayCrafter gives no PSF at {', '.join(declined)}."
    detail = (
        "RayCrafter's PSF is on Zemax's own pixel grid (Bench.psf with pixel_um) and both are "
        "centred on the chief ray's image (Zemax's \"Center coordinates\" in the Huygens PSF "
        "header are its chief ray's). The dashed line is RayCrafter with every ray at the same "
        "amplitude, as Zemax's Huygens PSF sums them: it shows why RayCrafter's own PSF, which "
        "weights the rays to conserve energy, can be a little wider; it is not a PSF a user gets."
    )
    if with_ours:
        peak_gap = max(
            abs(entry["raycrafter"]["peak_offset_um"] - entry["zemax"]["peak_offset_um"])
            for entry in with_ours
        )
        text += (
            f" Peak positions agree to within {peak_gap:.2f} µm (a Zemax pixel is "
            f"{with_ours[0]['pixel_um']:g} µm) and the FWHM to within "
            f"{largest_percent_gap(with_ours, 'raycrafter'):.1f} %. Shown, not scored: the Strehl "
            "ratio rows score the height of the peak."
        )
        detail += (
            f" With equal amplitudes the FWHM agrees to within "
            f"{largest_percent_gap(with_ours, 'raycrafter_equal_amplitude'):.1f} %."
        )
    return f"{text}{MORE_MARK}{detail}"


def optiland_caption(ideal_lens: bool, raycrafter_figure_id: str | None) -> str:
    """The caption of Optiland's MTF and PSF figure, as HTML: it is Optiland alone, where the
    off-axis PSF fails (the ideal lens, evaluation #12) and where RayCrafter's PSF is."""
    text = html.escape(
        "Optiland only (not RayCrafter): MTF and a section of Optiland's Huygens PSF (scaled to "
        "its peak) at three fields, against Zemax's."
    )
    if ideal_lens:
        text += (
            " Where the off-axis PSF fails, that is Optiland's ideal-lens problem (the optical "
            f'path across a paraxial surface off axis, <a href="{OPTILAND_ISSUE}">evaluation '
            "#12</a>), not the design's."
        )
    if raycrafter_figure_id:
        text += (
            f' RayCrafter\'s PSF against the same Zemax PSF is in <a href="#{raycrafter_figure_id}">'
            "its own figure</a>."
        )
    return text
