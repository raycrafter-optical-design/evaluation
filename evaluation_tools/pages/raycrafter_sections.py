"""Sections of the page of a design made in RayCrafter that say what it is about: what is
tested, what fails, and Zemax's own pictures of the layout."""

from __future__ import annotations

import html
from pathlib import Path

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE
from evaluation_tools.from_raycrafter.folds import (
    LAYOUTS_FOLDER,
    MISSING_LAYOUTS,
    layouts_problem,
    zemax_layouts,
)
from evaluation_tools.pages import crop_layout
from evaluation_tools.pages.concise import more_html, split_more
from evaluation_tools.pages.not_working_box import box_html
from evaluation_tools.pages.rows import infinite_in_both
from evaluation_tools.pages.zemax_run_page import figure_html, not_matching_rows
from evaluation_tools.ray_diagram import scan_caption

ISSUES = "https://github.com/raycrafter-optical-design/raycrafter/issues"
SIDE_VIEW = "view_x0_y0"  # shown at the top of every page made in RayCrafter
VIEW_CAPTIONS = {
    SIDE_VIEW: "Zemax: seen from the side (z right, y up).",
    "view_x0_y90": "Zemax: seen from the end (x left, y up).",
    "view_x90_y0": "Zemax: seen from above (y right, z down).",
    "view_oblique": "Zemax: seen obliquely.",
}


def tested_html(design: dict) -> str:
    """What the design tests, with its RayCrafter issues; empty if the design does not say."""
    if "tests" not in design:
        return ""
    links = ", ".join(
        f'<a href="{ISSUES}/{number}">raycrafter #{number}</a>'
        for number in design.get("raycrafter_issues", [])
    )
    issues = f"\n  <p>Issue: {links}.</p>" if links else ""
    # Plain text, escaped; what follows the marker is collapsed under "More detail"
    visible, more = split_more(design["tests"])
    return f"""<section id="tested">
  <h2>What is tested</h2>
  <p>{html.escape(visible)}</p>{more_html(html.escape(more))}{issues}
</section>

"""


def not_working_html(design: dict, rows: list[dict]) -> str:
    """The box at the top of a page (``not_working_box.box_html``): every Fail, grouped by
    problem, with what ``design.json`` knows of each (``not_working``), and ``findings`` (the
    design's own HTML, as its lede is, so that links in it are links). Empty if nothing fails
    and nothing is written."""
    not_matching = not_matching_rows(rows)
    findings = "".join(f"<p>{text}</p>" for text in design.get("findings", []))
    if not any(entry["result"] == "fail" for entry in not_matching):
        findings = ""  # as before: the findings explain Fails
    return box_html(
        design,
        {"RayCrafter": not_matching},
        "Every Fail of the tables below, grouped by problem.",
        link_tools={"RayCrafter": ""},
        findings=findings,
    )


def _cell(value: object) -> str:
    """A table cell for a number, or "none" where the analysis gave none."""
    shown = f"{value:.4g}" if isinstance(value, int | float) else "none"
    return f'<td class="num">{shown}</td>'


def _pair_cells(pair: dict | None) -> str:
    """Two table cells: Zemax's value, then RayCrafter's."""
    pair = pair or {}
    if infinite_in_both(pair.get("raycrafter"), pair.get("zemax")):
        return '<td class="num">∞</td>' * 2
    return _cell(pair.get("zemax")) + _cell(pair.get("raycrafter"))


def numbers_html(results: dict) -> str:
    """The numbers behind the rows that have no plot: first-order quantities, then each field's
    chief ray, share of the pupil through, RMS spot and worst ray differences."""
    unit = "°" if results["field_unit"] == "deg" else " mm"
    first = "".join(
        f"      <tr><td>{html.escape(name.replace('_', ' '))}</td>{_pair_cells(pair)}</tr>\n"
        for name, pair in results["first_order"].items()
        if isinstance(pair, dict) and "zemax" in pair
    )
    fields = []
    for entry in results["fields"]:
        through = entry.get("light_through", {})
        share = through.get("zemax_share", {}).get("estimate")
        ours = through.get("raycrafter_vignetting_share")
        fields.append(
            f'      <tr><td class="num">{entry["field"]:g}{unit}</td>'
            + _pair_cells(entry.get("chief_ray_mm"))
            + _cell(None if share is None else 100 * share)
            + _cell(None if ours is None else 100 * ours)
            + _pair_cells(entry.get("rms_spot_mm"))
            + _pair_cells(entry.get("strehl"))
            + _cell(entry.get("ray_position_worst_difference_mm"))
            + _cell(entry.get("ray_slope_worst_difference"))
            + "</tr>"
        )
    extras = extra_fields_html(results.get("extra_fields", []), unit)
    return f"""<section id="numbers">
  <h2>The numbers behind the rows</h2>
  <p>For the rows that have no plot of their own. Zemax's values are from our own run;
  RayCrafter's from its analysis of the project.</p>
  <div class="scroll"><table>
  <thead><tr><th>First order</th><th class="num">Zemax</th><th class="num">RayCrafter</th></tr></thead>
  <tbody>
{first}  </tbody></table></div>
  <div class="scroll"><table id="numbers-fields">
  <thead><tr><th class="num">Field</th><th class="num">Chief ray, Zemax (mm)</th>
  <th class="num">Chief ray, RayCrafter (mm)</th><th class="num">Share through, Zemax (%)</th>
  <th class="num">Share through, RayCrafter (%)</th><th class="num">RMS spot, Zemax (mm)</th>
  <th class="num">RMS spot, RayCrafter (mm)</th>
  <th class="num">Strehl, Zemax</th><th class="num">Strehl, RayCrafter</th>
  <th class="num">Worst ray position difference (mm)</th>
  <th class="num">Worst ray slope difference</th></tr></thead>
  <tbody>
{chr(10).join(fields)}
  </tbody></table></div>
{extras}</section>

"""


def extra_fields_html(extras: list[dict], unit: str) -> str:
    """A table of the extra fields Zemax was also run at (``extra_fields``): "" if none."""
    if not extras:
        return ""
    body = []
    for entry in extras:
        light = entry.get("light_through", {})
        share = light.get("zemax_share", {}).get("estimate")
        ours = light.get("raycrafter_vignetting_share")
        spot = entry.get("rms_spot_mm") or entry.get("divergence_urad")
        body.append(
            f'      <tr><td class="num">{entry["field"]:g}{unit}</td>'
            + _pair_cells(entry.get("chief_ray_mm"))
            + _cell(None if share is None else 100 * share)
            + _cell(None if ours is None else 100 * ours)
            + _pair_cells(spot)
            + _pair_cells(entry.get("rms_wavefront_waves"))
            + "</tr>"
        )
    return f"""  <p>The fields Zemax was also run at, which are not in the file:</p>
  <div class="scroll"><table id="numbers-extra-fields">
  <thead><tr><th class="num">Field</th><th class="num">Chief ray, Zemax (mm)</th>
  <th class="num">Chief ray, RayCrafter (mm)</th><th class="num">Share through, Zemax (%)</th>
  <th class="num">Share through, RayCrafter (%)</th><th class="num">RMS spot or divergence, Zemax</th>
  <th class="num">RMS spot or divergence, RayCrafter</th>
  <th class="num">RMS wavefront, Zemax (waves)</th><th class="num">RMS wavefront, RayCrafter (waves)</th></tr></thead>
  <tbody>
{chr(10).join(body)}
  </tbody></table></div>
"""


def zemax_side_view_html(design_dir: Path) -> str:
    """Zemax's picture of the exported design seen from the side; "" if none of the present export
    is saved (see ``layouts_problem``)."""
    layouts = zemax_layouts(design_dir)
    if layouts is None or SIDE_VIEW not in layouts.get("views_saved", VIEW_CAPTIONS):
        return ""
    if not (design_dir / LAYOUTS_FOLDER / f"{SIDE_VIEW}.png").is_file():
        return ""
    return zemax_view_html(design_dir, SIDE_VIEW)


def zemax_view_html(design_dir: Path, name: str) -> str:
    """One of Zemax's saved views as a figure, cut to its drawing at build time
    (``crop_layout.cropped_view``), so that it fills its plate."""
    source = design_dir / LAYOUTS_FOLDER / f"{name}.png"
    try:
        cropped = crop_layout.cropped_view(source, design_dir / "HTML_summary")
    except OSError:  # not a picture PIL can read: shown as it is
        return figure_html(LAYOUTS_FOLDER, source.name, VIEW_CAPTIONS[name])
    return figure_html("HTML_summary", cropped.name, VIEW_CAPTIONS[name])


def saved_project(design_dir: Path) -> dict:
    """The design's ``.raycrafter`` file; empty if there is none."""
    path = design_dir / f"{design_dir.name}.raycrafter"
    return load_json(path) if path.is_file() else {}


def design_layout_html(design_dir: Path, design: dict, results: dict) -> str:
    """The top of a page made in RayCrafter: Zemax's side view of the exported design, above
    RayCrafter's own ray diagram of it, so the reader sees what is tested before the verdict."""
    project = saved_project(design_dir)
    ours = figure_html("raycrafter_analysis", results["figs"]["layout"], scan_caption(project))
    return f"""<section id="layout">
  <h2>The design</h2>
  <p>{html.escape(design["summary"])}</p>
{zemax_side_view_html(design_dir)}
{ours}
</section>

"""


# The view worth showing of a design that is not folded, besides the side view at the top of the
# page: obliquely (from the end or from above, a system the same all round its axis gives circles).
STRAIGHT_VIEWS = ("view_oblique",)


def straight_layout_html(design_dir: Path) -> str:
    """Zemax's oblique picture of a design that is not folded (the side view is at the top of the
    page), to set beside RayCrafter's ray diagram; empty if there are none.

    Pictures of another export are never shown: a note says so instead.
    """
    problem = layouts_problem(design_dir)
    if problem == MISSING_LAYOUTS:
        return ""
    if problem:
        return f"""<section id="zemax-layout">
  <h2>Zemax's layout</h2>
  <div class="callout"><strong class="h">Zemax's pictures not shown</strong>
  <p>{html.escape(problem)} ({RECORD_FILE}). Run <code>save_zemax_layouts.py</code> again.</p></div>
</section>

"""
    layouts = zemax_layouts(design_dir)
    views = [
        zemax_view_html(design_dir, name)
        for name in STRAIGHT_VIEWS
        if name in layouts.get("views_saved", VIEW_CAPTIONS)
        and (design_dir / LAYOUTS_FOLDER / f"{name}.png").is_file()
    ]
    if not views:
        return ""
    return f"""<section id="zemax-layout">
  <h2>Zemax's layout</h2>
  <p>The exported <code>.zmx</code> as Zemax draws it, obliquely (the side view is at the top of
  the page).</p>
  <div class="pair">
{chr(10).join(views)}
  </div>
</section>

"""


def zemax_layouts_html(design_dir: Path, results: dict) -> str:
    """Zemax's 3D layout beside RayCrafter's own, for a folded design whose pictures are of the
    present export (a design that is not folded: ``straight_layout_html``).

    Pictures of another export are never shown: a note says so instead. Only the views that
    ``layouts.json`` lists as saved, and that are in the folder, are shown; a note names the rest.
    """
    if "layout_3d" not in results["figs"]:
        return ""
    problem = layouts_problem(design_dir)
    if problem == MISSING_LAYOUTS:
        return ""
    if problem:
        return f"""<section id="folded-layout">
  <h2>The folded layout</h2>
  <div class="callout"><strong class="h">Zemax's pictures not shown</strong>
  <p>{html.escape(problem)} ({RECORD_FILE}). Run <code>save_zemax_layouts.py</code> again.</p></div>
</section>

"""
    layouts = zemax_layouts(design_dir)
    saved = [
        name
        for name in layouts.get("views_saved", VIEW_CAPTIONS)
        if name in VIEW_CAPTIONS and (design_dir / LAYOUTS_FOLDER / f"{name}.png").is_file()
    ]
    missing = [name for name in VIEW_CAPTIONS if name not in saved]
    # The side view is at the top of the page ("The design"); showing it again here would repeat it.
    views = [zemax_view_html(design_dir, name) for name in saved if name != SIDE_VIEW]
    note = (
        '  <div class="callout"><strong class="h">Zemax views not saved</strong>'
        f"<p>{html.escape(', '.join(missing))}</p></div>\n"
        if missing
        else ""
    )
    project = saved_project(design_dir)
    is_scanned = any(element.get("scan") for element in project.get("elements", []))
    ours = figure_html(
        "raycrafter_analysis",
        results["figs"]["layout_3d"],
        "RayCrafter's 3D scene from the side, the end and above"
        + (", its scanners at rest." if is_scanned else "."),
    )
    pairs = "\n".join(
        '  <div class="pair">\n' + "\n".join(views[i : i + 2]) + "\n  </div>"
        for i in range(0, len(views), 2)
    )
    return f"""<section id="folded-layout">
  <h2>The folded layout</h2>
{note}{ours}
{pairs}
</section>

"""
