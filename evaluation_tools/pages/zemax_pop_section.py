"""The page text for Zemax's Physical Optics Propagation (POP) MTF (evaluation #160).

Shown in the section "Zemax against itself" where ``raycrafter_analysis/pop/pop_mtf.json`` exists
(``pop_comparison.py`` writes it from the stored POP irradiance): a short statement of which
program POP is nearest to and whether it can be trusted, the plot of its MTF over the others,
and the numbers collapsed. Nothing here is scored, and no verdict or tolerance depends on it.
"""

from __future__ import annotations

import html
import json
import math
from collections import Counter
from pathlib import Path

from evaluation_tools.pages import tolerances

MTF_LIMIT = tolerances.MTF.partial
POP_ANCHOR = "spread-pop"
AZIMUTHS = ("tangential", "sagittal")
PROGRAMS = (
    ("raycrafter_from_pop", "RayCrafter"),
    ("zemax_fft_from_pop", "Zemax FFT"),
    ("zemax_huygens_from_pop", "Zemax Huygens"),
)


def result_path(pop_folder: Path) -> Path:
    """Where the POP comparison of the design whose POP files are in ``pop_folder``
    (``Zemax_reference_output/pop``) is written."""
    return pop_folder.parents[1] / "raycrafter_analysis" / "pop" / "pop_mtf.json"


def read_result(pop_folder: Path) -> dict | None:
    """The design's ``pop_mtf.json``, or None if it has none."""
    path = result_path(pop_folder)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _cases(result: dict) -> list[tuple[dict, str, dict]]:
    """Every (field, azimuth, differences) of the result."""
    return [
        (field, azimuth, field["differences"][azimuth])
        for field in result["fields"]
        for azimuth in AZIMUTHS
    ]


def _range_text(values: list[float]) -> str:
    """The smallest and largest of the numbers, as "0.06 to 0.20"."""
    finite = [value for value in values if math.isfinite(value)]
    return f"{min(finite):.2f} to {max(finite):.2f}"


def nearest_text(result: dict) -> str:
    """Which program POP is nearest to, over the fields and azimuths ("cases"), in words."""
    counts = Counter(entry["closest_to_pop"] for _, _, entry in _cases(result))
    total = sum(counts.values())
    if len(counts) == 1:
        return f"{next(iter(counts))} in all {total} cases (fields and azimuths)"
    return ", ".join(f"{name} in {count} of {total}" for name, count in counts.most_common())


def reasons_text(result: dict) -> str:
    """Why POP cannot be trusted, in a sentence, or "" where nothing is wrong with it."""
    kinds = {kind for field in result["fields"] for kind in field["trust"]["problem_kinds"]}
    parts = []
    if "beyond_cutoff" in kinds:
        highest = max(
            value
            for field in result["fields"]
            for value in field["trust"]["pop_mtf_beyond_cutoff"].values()
            if math.isfinite(value)
        )
        cutoffs = [min(field["trust"]["ray_cutoff_per_mm"].values()) for field in result["fields"]]
        parts.append(
            f"its MTF is still {highest:.2f} past the {min(cutoffs):.0f} cycles/mm where the "
            "traced rays' cone ends, which no MTF of that beam can be"
        )
    if "pixel_too_coarse" in kinds:
        nyquist = [
            min(field["trust"]["nyquist_per_mm"].values())
            for field in result["fields"]
            if "pixel_too_coarse" in field["trust"]["problem_kinds"]
        ]
        cutoff = min(
            min(field["trust"]["ray_cutoff_per_mm"].values()) for field in result["fields"]
        )
        parts.append(
            f"its image pixels allow only {min(nyquist):.0f} to {max(nyquist):.0f} cycles/mm "
            f"against the {cutoff:.0f} the rays reach, so its PSF is under-sampled"
        )
    return "; ".join(parts)


def headline_html(result: dict) -> str:
    """The visible sentences: which program POP is nearest, how near, and whether it can be
    trusted."""
    cases = [entry for _, _, entry in _cases(result)]
    nearest = min(min(entry[key] for key, _ in PROGRAMS) for entry in cases)
    near = (
        f"within the scale S ({MTF_LIMIT:g}) of one at some field"
        if nearest <= MTF_LIMIT
        else f"never within the scale S ({MTF_LIMIT:g}) of any"
    )
    ranges = ", ".join(
        f"{_range_text([entry[key] for entry in cases])} from {name}" for key, name in PROGRAMS
    )
    reasons = reasons_text(result)
    verdict = (
        f"It cannot referee: {reasons}."
        if reasons
        else "Nothing found wrong with it, so it can referee."
    )
    return (
        f"Zemax's Physical Optics Propagation is nearest {html.escape(nearest_text(result))}, "
        f"{near}: its MTF is {html.escape(ranges)}. {html.escape(verdict)} "
        "Shown, not scored."
    )


def short_html(result: dict) -> str:
    """One sentence for the box at the top of the page."""
    reasons = reasons_text(result)
    return (
        "Zemax's Physical Optics Propagation, run as the tie-breaker, "
        + ("cannot referee: " + html.escape(reasons) if reasons else "can referee")
        + f'. <a href="#{POP_ANCHOR}">Its MTF against the others</a>.'
    )


def _figure(entry: dict) -> str:
    """One field's plot on a white plate."""
    caption = (
        f"MTF at {entry['field']}: RayCrafter, Zemax FFT and Huygens (and the band between them), "
        "and Zemax POP (diamonds), as far as POP's pixels allow."
    )
    return (
        f'  <figure id="{POP_ANCHOR}-field-{entry["pop_field"]}"><div class="plate">'
        f'<img src="../raycrafter_analysis/{html.escape(entry["figure"])}" '
        f'alt="{html.escape(caption)}"></div>'
        f"<figcaption>{html.escape(caption)}</figcaption></figure>"
    )


def _difference_table(result: dict) -> str:
    """Worst differences over the compared frequencies, every field and azimuth."""
    lines = []
    for field, azimuth, entry in _cases(result):
        lines.append(
            "    <tr>"
            f"<td>{html.escape(field['field'])}, {azimuth}</td>"
            f'<td class="num">{entry["highest_frequency_per_mm"]:.0f}</td>'
            f'<td class="num">{entry["raycrafter_from_pop"]:.3f}</td>'
            f'<td class="num">{entry["zemax_fft_from_pop"]:.3f}</td>'
            f'<td class="num">{entry["zemax_huygens_from_pop"]:.3f}</td>'
            f'<td class="num">{entry["raycrafter_from_zemax_fft"]:.3f}</td>'
            f'<td class="num">{entry["raycrafter_from_zemax_huygens"]:.3f}</td>'
            f'<td class="num">{entry["zemax_fft_from_huygens"]:.3f}</td>'
            "</tr>"
        )
    return (
        '  <div class="scroll"><table>\n  <thead><tr><th>Field, azimuth</th>'
        '<th class="num">Compared up to (cycles/mm)</th>'
        '<th class="num">RayCrafter from POP</th><th class="num">Zemax FFT from POP</th>'
        '<th class="num">Zemax Huygens from POP</th>'
        '<th class="num">RayCrafter from FFT</th><th class="num">RayCrafter from Huygens</th>'
        '<th class="num">FFT from Huygens</th></tr></thead>\n  <tbody>\n'
        + "\n".join(lines)
        + "\n  </tbody></table></div>\n"
    )


def _widest_table(result: dict) -> str:
    """Each program's MTF at the frequency where Zemax's FFT and Huygens differ most."""
    lines = []
    for field in result["fields"]:
        for azimuth in AZIMUTHS:
            at = field["at_widest_gap"][azimuth]
            pop = at["pop"]
            lines.append(
                "    <tr>"
                f"<td>{html.escape(field['field'])}, {azimuth}</td>"
                f'<td class="num">{at["frequency_per_mm"]:.0f}</td>'
                f'<td class="num">{at["zemax_fft"]:.3f}</td>'
                f'<td class="num">{at["zemax_huygens"]:.3f}</td>'
                f'<td class="num">{"–" if math.isnan(pop) else f"{pop:.3f}"}</td>'
                f'<td class="num">{at["raycrafter"]:.3f}</td>'
                "</tr>"
            )
    return (
        '  <div class="scroll"><table>\n  <thead><tr><th>Field, azimuth</th>'
        '<th class="num">Where Zemax\'s FFT and Huygens differ most (cycles/mm)</th>'
        '<th class="num">Zemax FFT MTF</th><th class="num">Zemax Huygens MTF</th>'
        '<th class="num">Zemax POP MTF</th><th class="num">RayCrafter MTF</th></tr></thead>\n'
        "  <tbody>\n" + "\n".join(lines) + "\n  </tbody></table></div>\n"
    )


def _trust_table(result: dict) -> str:
    """What was checked of the POP run, for each field."""
    lines = []
    for field in result["fields"]:
        trust = field["trust"]
        beyond = [v for v in trust["pop_mtf_beyond_cutoff"].values() if math.isfinite(v)]
        lines.append(
            "    <tr>"
            f"<td>{html.escape(field['field'])}</td>"
            f'<td class="num">{trust["power_over_circle"]:.3f} / {trust["power_over_square"]:.3f}</td>'
            f'<td class="num">{trust["pupil_pixels_across"]:.0f}</td>'
            f'<td class="num">{trust["pixel_um"][0]:.3f}</td>'
            f'<td class="num">{min(trust["nyquist_per_mm"].values()):.0f}</td>'
            f'<td class="num">{min(trust["ray_cutoff_per_mm"].values()):.0f}</td>'
            f'<td class="num">{"–" if not beyond else f"{max(beyond):.3f}"}</td>'
            f'<td class="num">{trust["edge_energy_fraction"]:.4f}</td>'
            "</tr>"
        )
    return (
        '  <div class="scroll"><table>\n  <thead><tr><th>Field</th>'
        '<th class="num">Power over a round pupil / a square one</th>'
        '<th class="num">Pixels across the pupil</th><th class="num">Image pixel (um)</th>'
        '<th class="num">Nyquist frequency (cycles/mm)</th>'
        '<th class="num">Rays\' cutoff (cycles/mm)</th>'
        '<th class="num">Largest POP MTF past the cutoff</th>'
        '<th class="num">Energy in the window\'s edge</th></tr></thead>\n  <tbody>\n'
        + "\n".join(lines)
        + "\n  </tbody></table></div>\n"
    )


def _start_grid_text(settings: dict) -> str:
    """Who chose the width of the array the beam starts on."""
    diameters = settings.get("array_width_pupil_diameters")
    if diameters:
        return f"on a start array set to {diameters:g} pupil diameters"
    return "the input grid OpticStudio chose (<code>AutoCalculateBeamSampling</code>)"


def detail_html(result: dict) -> str:
    """The collapsed part: how it was done, what was checked, and every number."""
    settings = result["pop_settings"]
    first = result["fields"][0]
    same_wavelength = all(
        field["pop_wavelength_number"] == field["run_wavelength_number"]
        for field in result["fields"]
    )
    wavelength = (
        "the wavelength of the other MTFs" if same_wavelength else "NOT the other MTFs' wavelength"
    )
    return (
        '  <details class="more"><summary>More detail</summary>\n'
        f"  <p>The run: {html.escape(settings['beam'])}, {settings['sampling']} x "
        f"{settings['sampling']} samples, from the entrance pupil to the image surface (the "
        f"surface the other MTFs are of), at {first['wavelength_um'] * 1000:.0f} nm ({wavelength}) "
        "and the fields named here. Its MTF is the Fourier transform of the irradiance's line "
        "spread along y (tangential) and along x (sagittal), scaled to 1 at zero, read at "
        "RayCrafter's own frequencies up to the lowest of Zemax's table and POP's Nyquist "
        "frequency. A difference is the largest over those frequencies.</p>\n"
        "  <p>Checks. The power in the image over that of a round pupil (the first number of the "
        "pair) is near 1 where nothing cuts the beam, and the share an aperture lets through "
        "where one does; near 1 for the second would mean a square top hat. "
        f"The pupil is sampled by the pixels shown, {_start_grid_text(settings)}. "
        "The rays' cutoff is the spread of their "
        "direction cosines over the wavelength; no MTF of that beam is above nothing past it.</p>\n"
        + _difference_table(result)
        + _widest_table(result)
        + _trust_table(result)
        + "  </details>\n"
    )


def pop_section_html(result: dict) -> str:
    """The "MTF by Physical Optics Propagation" part of the section "Zemax against itself"."""
    figures = "\n".join(_figure(entry) for entry in result["fields"])
    return (
        f'  <h3 id="{POP_ANCHOR}">MTF by Physical Optics Propagation</h3>\n'
        f"  <p>{headline_html(result)}</p>\n"
        f'  <div class="pair">\n{figures}\n  </div>\n' + detail_html(result)
    )
