"""The page text for "Zemax disagrees with itself": the box near the top of a design's page, the
section with the numbers and plots, the extra sentences in the verdict rows' notes, and the short
note on the landing page.

Where Zemax's own two numbers for one quantity differ by more than that quantity's scale S, a
verdict of "matches Zemax" is not well defined (the numbers: ``evaluation_tools/zemax_spread.py``;
the plots: ``mtf_plot.py`` and ``strehl_plot.py``). Nothing here changes a tolerance or a verdict:
the limit used is ``tolerances.MTF.partial`` or ``tolerances.STREHL.partial``, as the rows use
them, and the text only reports where RayCrafter sits against Zemax's band (inside, beside, or
outside it, with the distance to the nearer Zemax value).

Where Zemax gives one number only (RMS wavefront against field) the notes say so.

Two kinds of results file are read (``fields_of``): a design made in RayCrafter, whose fields
carry ``mtf`` and ``strehl``, and a design made in Zemax, whose fields carry the flat keys of
``from_zemax/compare_raycrafter``.
"""

from __future__ import annotations

import html
import math
import re
from pathlib import Path
from typing import Any

from evaluation_tools import pop_mtf
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import join_notes
from evaluation_tools.zemax_spread import band_position, strehl_numbers, strehl_spread

MTF_LIMIT = tolerances.MTF.partial
STREHL_LIMIT = tolerances.STREHL.partial
SECTION_ID = "zemax-spread"
CALLOUT_ID = "zemax-disagrees"
SECTION_BEFORE = ("rays", "plots", "lens-data", "zemax-run", "reproduce")
LEDE = re.compile(r'<p class="lede">.*?</p>', re.S)


# ------------------------------------------------------------------ reading the results ---
def _largest(values: Any) -> float:
    """The largest of a dict's values (an MTF number per azimuth)."""
    return max(values.values())


def _mtf_record(
    to_fft: dict | None,
    to_huygens: dict | None,
    fft_vs_huygens: dict | None,
    outside_range: dict | None,
    two_methods: dict | None,
) -> dict | None:
    """One field's MTF numbers, or None where Zemax made no Huygens MTF or the results file
    predates ``zemax_two_methods``."""
    if not (to_fft and to_huygens and fft_vs_huygens and two_methods):
        return None
    if "tangential" not in to_huygens or "tangential" not in to_fft:
        return None
    azimuth = max(two_methods, key=lambda name: two_methods[name]["gap"])
    return {
        "fft_vs_huygens": _largest(fft_vs_huygens),
        "raycrafter_vs_fft": max(to_fft["tangential"], to_fft["sagittal"]),
        "raycrafter_vs_huygens": max(to_huygens["tangential"], to_huygens["sagittal"]),
        "outside_range": _largest(outside_range) if outside_range else math.nan,
        "azimuth": azimuth,
        "at_widest": two_methods[azimuth],
    }


def fields_of(results: dict) -> list[dict]:
    """The fields of a ``zemax_comparison.json``, with what this module needs of each.

    Parameters
    ----------
    results : dict
        The file's content: a design made in RayCrafter (``fields`` at the top) or one made in
        Zemax (the sweep the rows are of, ``field_sweep_flat_image`` or ``own_fields``).

    Returns
    -------
    list of dict
        For each field, in order: ``index``, ``label`` ("10 deg"), ``mtf`` (``_mtf_record``, or
        None) and ``strehl`` (the ``strehl_evidence`` entry or None).
    """
    if "fields" in results and "field_unit" in results:
        unit = results["field_unit"]
        found = []
        for index, entry in enumerate(results["fields"]):
            mtf = entry.get("mtf", {})
            record = _mtf_record(
                {k: v for k, v in mtf.items() if k in ("tangential", "sagittal")} or None,
                mtf.get("huygens"),
                mtf.get("zemax_fft_vs_huygens"),
                mtf.get("outside_zemax_range"),
                mtf.get("zemax_two_methods"),
            )
            found.append((index, f"{entry['field']:g} {unit}", record, entry.get("strehl")))
    else:
        system = next((n for n in ("field_sweep_flat_image", "own_fields") if n in results), "")
        sweep = results.get(system, {})
        unit = sweep.get("field_unit", "deg")
        found = []
        for index, entry in enumerate(sweep.get("fields", [])):
            record = _mtf_record(
                entry.get("mtf_worst_difference"),
                entry.get("huygens_mtf_worst_difference"),
                entry.get("zemax_fft_vs_huygens_mtf"),
                entry.get("huygens_mtf_outside_zemax_range"),
                entry.get("zemax_two_methods_mtf"),
            )
            found.append((index, f"{entry[f'field_{unit}']:g} {unit}", record, entry.get("strehl")))
    return [
        {
            "index": index,
            "label": label,
            "mtf": mtf,
            "strehl": strehl if isinstance(strehl, dict) and strehl_numbers(strehl) else None,
        }
        for index, label, mtf, strehl in found
    ]


def summarise(results: dict) -> dict | None:
    """What a design's results say about Zemax's own spread, or None if they say nothing (no
    Huygens MTF and no second Strehl number at any field).

    Returns
    -------
    dict
        ``fields`` (``fields_of``), ``mtf_over`` and ``strehl_over`` (the fields where Zemax's own
        numbers differ by more than the quantity's scale S), ``figs`` (the results' figures).
    """
    fields = fields_of(results)
    mtf_fields = [field for field in fields if field["mtf"]]
    strehl_fields = [
        field for field in fields if field["strehl"] and len(strehl_numbers(field["strehl"])) > 1
    ]
    if not mtf_fields and not strehl_fields:
        return None
    return {
        "fields": fields,
        "mtf_over": [f for f in mtf_fields if f["mtf"]["fft_vs_huygens"] > MTF_LIMIT],
        "strehl_over": [f for f in strehl_fields if strehl_spread(f["strehl"]) > STREHL_LIMIT],
        "strehl_fields": strehl_fields,
        "figs": results.get("figs", {}),
    }


# ----------------------------------------------------------------------------- wording ---
def is_mtf_row(label: str) -> bool:
    """Whether a verdict row is one of the MTF rows."""
    return label.startswith("MTF")


def is_strehl_row(label: str) -> bool:
    """Whether a verdict row is one of the Strehl ratio rows."""
    return label.startswith("Strehl ratio")


def is_wavefront_row(label: str) -> bool:
    """Whether a verdict row is an RMS wavefront row against Zemax's single operand (not the
    rows against its Wavefront Map)."""
    return label.startswith("RMS wavefront") and "Wavefront Map" not in label


def position_text(position: dict, limit: float, decimals: int = 3) -> str:
    """Where a value is against Zemax's band, in words (``band_position``)."""
    where, outside = position["where"], position["outside_by"]
    if where == "inside":
        return (
            f"inside the band, {position['nearest_curve']:.{decimals}f} from the nearer Zemax value"
        )
    if where == "beside":
        return (
            f"beside the band: {outside:.{decimals}f} outside it, which is within the scale S "
            f"of {limit:g}"
        )
    if where == "outside":
        return f"outside the band by {outside:.{decimals}f}, more than the scale S of {limit:g}"
    return "not defined (RayCrafter has no value there)"


def where_over_all(outside_by: float, limit: float) -> str:
    """ "inside", "beside" or "outside" for a largest distance outside the band over a whole
    curve (``band_position`` of a value that far out)."""
    if not math.isfinite(outside_by):
        return "unknown"
    return band_position(outside_by, 0.0, 0.0, limit)["where"] if outside_by else "inside"


def strehl_position(field: dict) -> dict:
    """Where RayCrafter's Strehl ratio is against the band of Zemax's own numbers at a field."""
    numbers = list(strehl_numbers(field["strehl"]).values())
    value = field["strehl"].get("raycrafter", math.nan)
    return band_position(value, min(numbers), max(numbers), STREHL_LIMIT)


def mtf_note(summary: dict) -> str:
    """The sentence added to a one-wavelength MTF row's note (the numbers per field are in the
    section "Zemax against itself")."""
    widest = max(field["mtf"]["fft_vs_huygens"] for field in summary["mtf_over"])
    return (
        f"Zemax's own MTFs differ by up to {widest:.3f} (S {MTF_LIMIT:g}): a band, not a line "
        "(see Zemax against itself)"
    )


def strehl_note(summary: dict) -> str:
    """The sentence added to a Strehl ratio row's note (the numbers per field are in the section
    "Zemax against itself")."""
    if summary["strehl_over"]:
        return (
            f"Zemax's own Strehl numbers differ by more than the scale S ({STREHL_LIMIT:g}) at "
            f"{', '.join(f['label'] for f in summary['strehl_over'])}: see Zemax against itself"
        )
    return (
        "Zemax's own Strehl numbers agree with each other at every field (within "
        f"{STREHL_LIMIT:g}), so a difference here is not Zemax's own spread"
    )


WAVEFRONT_NOTE = (
    "Zemax gives one RMS wavefront number per field (its RMS Wavefront operand), so there is no "
    "Zemax spread to show for this row: it compares that one number with RayCrafter's"
)
POINTER_NOTE = (
    "Zemax's FFT and Huygens MTFs are of one wavelength: see the one-wavelength row and Zemax "
    "against itself"
)


def annotate_rows(rows: list[dict], summary: dict | None) -> list[dict]:
    """The verdict rows with, on each MTF, Strehl and RMS wavefront row that does not match, a
    sentence about Zemax's own spread. Verdicts, differences and labels are untouched.

    Parameters
    ----------
    rows : list of dict
        Verdict rows (``label``, ``result``, ``note``), scored or not.
    summary : dict or None
        ``summarise`` of the design's results; None leaves the rows as they are.
    """
    if summary is None or not (summary["mtf_over"] or summary["strehl_over"]):
        return rows
    annotated = []
    for entry in rows:
        label, extra = entry["label"], ""
        # a row with no verdict has its own text; a Zemax unsure row already says it
        if entry.get("result") not in ("match", "unsure", None):
            if is_mtf_row(label) and summary["mtf_over"]:
                extra = mtf_note(summary) if "one wavelength" in label else POINTER_NOTE
            elif is_strehl_row(label) and summary["strehl_fields"]:
                extra = strehl_note(summary)
            elif is_wavefront_row(label):
                extra = WAVEFRONT_NOTE
        if extra:
            entry = entry | {"note": join_notes(entry["note"], extra)}
        annotated.append(entry)
    return annotated


def affected(summary: dict | None, rows: list[dict]) -> list[str]:
    """The quantities ("mtf", "strehl") of a design for which Zemax's own numbers differ by more
    than the scale S and some row of that quantity is not a match (a row with no verdict, "not
    comparable", counts as not a match)."""
    if summary is None:
        return []
    quantities = []
    for name, over, is_row in (
        ("mtf", summary["mtf_over"], is_mtf_row),
        ("strehl", summary["strehl_over"], is_strehl_row),
    ):
        if over and any(is_row(r["label"]) and r.get("result") != "match" for r in rows):
            quantities.append(name)
    return quantities


# ---------------------------------------------------------------------------- the page ---
def _figure_path(summary: dict, field: dict) -> str | None:
    """The MTF figure of a field (``figs/mtf_field_N.png``), if one was drawn."""
    return summary["figs"].get(f"mtf_field_{field['index'] + 1}")


def _worst_fields(summary: dict) -> list[dict]:
    """The fields whose MTF plots the section shows: where Zemax's two MTFs differ most, and
    where RayCrafter is furthest outside the band, if that is another field; those drawn."""
    over = [f for f in summary["mtf_over"] if _figure_path(summary, f)]
    if not over:
        return []
    widest = max(over, key=lambda f: f["mtf"]["fft_vs_huygens"])
    outside = max(over, key=lambda f: f["mtf"]["outside_range"])
    return [widest] if outside is widest else [widest, outside]


def spread_summary_text(summary: dict, quantities: list[str], rows: list[dict]) -> str:
    """The one-line version for the landing page."""
    parts = []
    if "mtf" in quantities:
        widest = max(f["mtf"]["fft_vs_huygens"] for f in summary["mtf_over"])
        parts.append(f"FFT and Huygens MTFs differ by up to {widest:.3f} (S {MTF_LIMIT:g})")
    if "strehl" in quantities:
        widest = max(strehl_spread(f["strehl"]) for f in summary["strehl_over"])
        parts.append(
            f"Huygens PSF and Wavefront Map Strehl ratios differ by up to {widest:.3f} "
            f"(S {STREHL_LIMIT:g})"
        )
    return "Zemax disagrees with itself: " + "; ".join(parts)


def _places(fields: list[dict], where_of: Any, limit: float) -> str:
    """Where RayCrafter is against the band, by field: "inside the band at ...; beside the
    band (outside by up to the scale S) at ...; outside the band (by more) at ..." (``where_of`` gives a
    field's "inside", "beside" or "outside"; only those that occur are named)."""
    words = {
        "inside": "inside the band",
        "beside": f"beside the band (outside it by up to the scale S of {limit:g})",
        "outside": f"outside the band (by more than {limit:g})",
    }
    groups: dict[str, list[str]] = {name: [] for name in words}
    for field in fields:
        groups.setdefault(where_of(field), []).append(field["label"])
    return "; ".join(
        f"{words[name]} at {', '.join(labels)}"
        for name, labels in groups.items()
        if labels and name in words
    )


def callout_html(summary: dict, quantities: list[str], rows: list[dict]) -> str:
    """The box near the top of the page, in plain words, with the size of Zemax's own spread
    against the scale S and links to the plots and numbers.

    Parameters
    ----------
    summary : dict
        ``summarise`` of the results.
    quantities : list of str
        ``affected``.
    rows : list of dict
        The design's RayCrafter verdict rows, for the quantities the box says nothing for.
    """
    items = []
    if "mtf" in quantities:
        widest, field = max(
            ((f["mtf"]["fft_vs_huygens"], f) for f in summary["mtf_over"]), key=lambda p: p[0]
        )
        position = _places(
            summary["mtf_over"],
            lambda f: where_over_all(f["mtf"]["outside_range"], MTF_LIMIT),
            MTF_LIMIT,
        )
        links = ", ".join(
            f'<a href="#spread-mtf-field-{f["index"] + 1}">{html.escape(f["label"])}</a>'
            for f in _worst_fields(summary)
        )
        items.append(
            f"<li><strong>MTF.</strong> Zemax's FFT and Huygens MTFs differ by up to "
            f"<strong>{widest:.3f}</strong> (at {html.escape(field['label'])}), "
            f"<strong>{widest / MTF_LIMIT:.1f} times</strong> our scale S of {MTF_LIMIT:g}. "
            f"Over all frequencies RayCrafter's MTF is {html.escape(position)}. "
            f"Plots: {links or 'in the section below'}.</li>"
        )
    strehl_rows = [r for r in rows if is_strehl_row(r["label"]) and r.get("result") != "match"]
    if summary["strehl_fields"] and (strehl_rows or "strehl" in quantities):
        places = html.escape(
            _places(
                [f for f in summary["strehl_fields"] if f["strehl"].get("raycrafter") is not None],
                lambda f: strehl_position(f)["where"],
                STREHL_LIMIT,
            )
        )
        if "strehl" in quantities:
            widest = max(strehl_spread(f["strehl"]) for f in summary["strehl_over"])
            items.append(
                f"<li><strong>Strehl ratio.</strong> Zemax's Huygens PSF and the Strehl ratio of "
                f"its own Wavefront Map differ by up to <strong>{widest:.4f}</strong> "
                f"({widest / STREHL_LIMIT:.2f} times the scale S of {STREHL_LIMIT:g}). "
                f"RayCrafter's Strehl ratio is {places}. "
                '<a href="#spread-strehl">Plot of every Zemax number</a>.</li>'
            )
        else:
            items.append(
                "<li><strong>Strehl ratio.</strong> Here Zemax's own numbers agree with each "
                f"other (Huygens PSF against Wavefront Map, within {STREHL_LIMIT:g} at every "
                "field), so a Strehl ratio that does not match is not explained by Zemax's "
                f"spread: RayCrafter's is {places}.</li>"
            )
    if any(is_wavefront_row(r["label"]) and r.get("result") != "match" for r in rows):
        items.append(
            "<li><strong>RMS wavefront.</strong> Zemax gives one number per field, so there is "
            "no Zemax spread to show for it.</li>"
        )
    return f"""
  <div class="callout warn" id="{CALLOUT_ID}"><strong class="h">Zemax disagrees with itself here,
  so "matching Zemax" is not well defined</strong>
  <p>Zemax's FFT and Huygens methods differ by more than the scale S, so a single Zemax
  number is not the whole truth. A row that is not a match there is labelled <b>Zemax
  unsure</b>, counted apart from the failures. Inside the band between the two, RayCrafter is
  no further from either than they are from each other; outside it, it is further from both. The
  numbers are in <a href="#{SECTION_ID}">Zemax against itself</a>.</p>
  <ul>{"".join(items)}</ul></div>
"""


def _mtf_table(summary: dict) -> str:
    """The MTF table of the section: every field with a Huygens MTF."""
    lines = []
    for field in (f for f in summary["fields"] if f["mtf"]):
        mtf = field["mtf"]
        widest = mtf["at_widest"]
        position = band_position(
            widest["raycrafter"], widest["zemax_fft"], widest["zemax_huygens"], MTF_LIMIT
        )
        lines.append(
            "    <tr>"
            f"<td>{html.escape(field['label'])}</td>"
            f'<td class="num">{widest["frequency_per_mm"]:.0f}</td>'
            f'<td class="num">{widest["zemax_fft"]:.3f}</td>'
            f'<td class="num">{widest["zemax_huygens"]:.3f}</td>'
            f'<td class="num">{widest["gap"]:.3f}</td>'
            f'<td class="num">{widest["raycrafter"]:.3f}</td>'
            f"<td>{html.escape(position_text(position, MTF_LIMIT))}</td>"
            f'<td class="num">{mtf["outside_range"]:.3f}</td>'
            "</tr>"
        )
    return (
        '  <div class="scroll"><table>\n  <thead><tr><th>Field</th>'
        '<th class="num">At (cycles/mm)</th><th class="num">Zemax FFT MTF</th>'
        '<th class="num">Zemax Huygens MTF</th><th class="num">Zemax\'s own difference</th>'
        '<th class="num">RayCrafter MTF</th><th>RayCrafter against the band there</th>'
        '<th class="num">Largest distance outside the band, all frequencies</th></tr></thead>\n'
        "  <tbody>\n" + "\n".join(lines) + "\n  </tbody></table></div>"
    )


def _strehl_table(summary: dict) -> str:
    """The Strehl table of the section: every field with a second Zemax number."""
    lines = []
    for field in summary["strehl_fields"]:
        entry = field["strehl"]
        numbers = strehl_numbers(entry)
        raycrafter = entry.get("raycrafter")
        cells = "".join(
            f'<td class="num">{numbers[label]:.3f}</td>'
            if label in numbers
            else '<td class="num">–</td>'
            for label in ("Zemax Huygens PSF", "Zemax Wavefront Map", "Zemax FFT PSF peak")
        )
        lines.append(
            "    <tr>"
            f"<td>{html.escape(field['label'])}</td>{cells}"
            f'<td class="num">{strehl_spread(entry):.4f}</td>'
            f'<td class="num">{"–" if raycrafter is None else f"{raycrafter:.3f}"}</td>'
            f"<td>{html.escape(position_text(strehl_position(field), STREHL_LIMIT, 4))}</td>"
            "</tr>"
        )
    return (
        '  <div class="scroll"><table>\n  <thead><tr><th>Field</th>'
        '<th class="num">Zemax Huygens PSF</th><th class="num">Zemax Wavefront Map</th>'
        '<th class="num">Zemax FFT PSF peak</th><th class="num">Zemax\'s own spread</th>'
        '<th class="num">RayCrafter (Zemax\'s pixel grid)</th>'
        "<th>RayCrafter against the band</th></tr></thead>\n  <tbody>\n"
        + "\n".join(lines)
        + "\n  </tbody></table></div>"
    )


def _figure(identifier: str, path: str, caption: str) -> str:
    """One figure on a white plate (the page style's), its own id so that links can find it."""
    return (
        f'  <figure id="{identifier}"><div class="plate">'
        f'<img src="../raycrafter_analysis/{html.escape(path)}" alt="{html.escape(caption)}">'
        f"</div><figcaption>{html.escape(caption)}</figcaption></figure>"
    )


def section_html(summary: dict, quantities: list[str]) -> str:
    """The section "Zemax against itself": what the two Zemax numbers are, both tables, and the
    plots (the MTF of the fields where it matters, the Strehl ratio against field)."""
    parts = []
    figures = []
    if "mtf" in quantities:
        parts.append(
            "  <h3>MTF: FFT against Huygens</h3>\n"
            "  <p>Zemax computes the MTF two ways. The values are at the spatial frequency where "
            "its two curves differ most (the worse azimuth). RayCrafter is <em>inside</em> the "
            "band when it lies between the two Zemax values, <em>beside</em> it when it is "
            f"outside by up to the scale S ({MTF_LIMIT:g}), and <em>outside</em> it beyond "
            "that; the last column is the largest such distance over all frequencies. The band "
            "is shaded in the plots.</p>\n" + _mtf_table(summary)
        )
        for field in _worst_fields(summary):
            figures.append(
                _figure(
                    f"spread-mtf-field-{field['index'] + 1}",
                    _figure_path(summary, field),
                    f"MTF at {field['label']}: Zemax FFT, Zemax Huygens, the band between them, "
                    "and RayCrafter.",
                )
            )
    if "strehl" in quantities:
        parts.append(
            "  <h3>Strehl ratio: Huygens PSF against Wavefront Map</h3>\n"
            "  <p>Zemax's Huygens PSF prints one Strehl ratio, the Strehl ratio of its Wavefront "
            "Map is the peak of the diffraction image of that wavefront, and where Zemax ran an "
            "FFT PSF its peak is a third (a dash where it did not).</p>\n" + _strehl_table(summary)
        )
        path = summary["figs"].get("strehl_zemax_spread")
        if path:
            figures.append(
                _figure(
                    "spread-strehl",
                    path,
                    "Strehl ratio against field: each Zemax number, the band between them, and "
                    "RayCrafter.",
                )
            )
    pair = '  <div class="pair">\n' + "\n".join(figures) + "\n  </div>\n" if figures else ""
    return (
        f'<section id="{SECTION_ID}">\n  <h2>Zemax against itself</h2>\n'
        "  <p>Where Zemax's own two methods differ by more than the scale S, a single Zemax "
        "number is not what RayCrafter should match, and rows that do not match are labelled "
        "Zemax unsure (evaluation #160). Both numbers are shown here and in the plots, with "
        "RayCrafter's. RMS wavefront has one Zemax number per field, so no spread.</p>\n"
        + "\n".join(parts)
        + "\n"
        + pair
        + "</section>\n"
    )


def pop_table_html(summary: dict, folder: Path) -> str:
    """Zemax's Physical Optics Propagation MTF at the frequency where its FFT and Huygens MTFs
    differ most, for each field that has a POP file in ``folder`` (``pop/``); "" if none does.

    Shown, not scored: POP propagates the wave itself, so it relies on neither shortcut, and tells
    which of the two Zemax MTFs RayCrafter should be near (evaluation #160).
    """
    lines = []
    for field in (f for f in summary["fields"] if f["mtf"]):
        path = folder / f"field_{field['index'] + 1}_irradiance.csv"
        if not path.exists():
            continue
        widest = field["mtf"]["at_widest"]
        popped = pop_mtf.mtf_at(path, widest["frequency_per_mm"])
        name = field["mtf"]["azimuth"]
        lines.append(
            "    <tr>"
            f"<td>{html.escape(field['label'])}</td>"
            f'<td class="num">{widest["frequency_per_mm"]:.0f}</td>'
            f'<td class="num">{widest["zemax_fft"]:.3f}</td>'
            f'<td class="num">{widest["zemax_huygens"]:.3f}</td>'
            f'<td class="num">{popped[name]:.3f}</td>'
            f'<td class="num">{widest["raycrafter"]:.3f}</td>'
            "</tr>"
        )
    if not lines:
        return ""
    return (
        "  <h3>MTF by Physical Optics Propagation</h3>\n"
        "  <p>Zemax's Physical Optics Propagation carries the wave from the entrance pupil to the "
        "image, so it uses neither the FFT nor the Huygens shortcut. Its MTF, from the stored "
        "irradiance, is at the same frequency and azimuth as the two above. Shown, not scored.</p>\n"
        '  <div class="scroll"><table>\n  <thead><tr><th>Field</th>'
        '<th class="num">At (cycles/mm)</th><th class="num">Zemax FFT MTF</th>'
        '<th class="num">Zemax Huygens MTF</th><th class="num">Zemax POP MTF</th>'
        '<th class="num">RayCrafter MTF</th></tr></thead>\n  <tbody>\n'
        + "\n".join(lines)
        + "\n  </tbody></table></div>\n"
    )


def insert_callout(page: str, callout: str) -> str:
    """The page with ``callout`` straight after its lede paragraph (at the top of the body if
    there is no lede)."""
    found = LEDE.search(page)
    if not found:
        raise ValueError("the page has no lede to put the Zemax-disagrees box after")
    return page[: found.end()] + callout + page[found.end() :]


def insert_section(body: str, section: str) -> str:
    """The body with ``section`` before the first of ``SECTION_BEFORE`` that it has."""
    for identifier in SECTION_BEFORE:
        marker = f'<section id="{identifier}"'
        if marker in body:
            return body.replace(marker, section + marker, 1)
    return body + section


def parts_for(results: dict, rows: list[dict], pop_folder: Path | None = None) -> dict | None:
    """Everything a page builder needs, or None where the design is not affected.

    Parameters
    ----------
    results : dict
        The design's ``zemax_comparison.json``.
    rows : list of dict
        Its RayCrafter verdict rows, scored or not.
    pop_folder : pathlib.Path or None
        The design's ``Zemax_reference_output/pop/``; where it holds Physical Optics Propagation
        files they are shown in the section.

    Returns
    -------
    dict or None
        ``callout``, ``section`` (HTML) and ``landing`` (one line).
    """
    summary = summarise(results)
    quantities = affected(summary, rows)
    if not quantities:
        return None
    section = section_html(summary, quantities)
    popped = pop_table_html(summary, pop_folder) if pop_folder and pop_folder.is_dir() else ""
    if popped:
        section = section.replace("</section>\n", popped + "</section>\n")
    return {
        "callout": callout_html(summary, quantities, rows),
        "section": section,
        "landing": spread_summary_text(summary, quantities, rows),
    }
