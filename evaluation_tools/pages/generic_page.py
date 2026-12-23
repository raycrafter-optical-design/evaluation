"""Build the page of a from-Zemax design analysed with ``from_zemax/analyze_zmx.py``.

``designs/from_zemax/<name>/HTML_summary/template.html`` holds the design's own sections (hand-written
prose with placeholders). This module wraps it in the shared page frame (``page_wrapper.html``:
head, contents rail, header, footer, 3D viewer script) and fills the placeholders from
``optiland_analysis/results.json``, ``comparison.json`` and ``design.json``.

Placeholders in the template: ``@@ZEMAX_RUN@@`` (the comparison with our own Zemax run, see
``zemax_run.py``; its verdicts are then the design's), ``@@TALLY@@``, ``@@VERDICT_ROWS@@``, ``@@EXCLUDED@@``,
``@@LENS_ROWS@@``, ``@@SD_ROWS@@`` and ``$GENERATED``. The frame's footer names the design's
``optiland_version``.
"""

from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

from evaluation_tools.designs import load_json
from evaluation_tools.pages import zemax_run_page, zemax_spread
from evaluation_tools.pages.bespoke_page import (
    AGAINST_OUR_RUN,
    known_causes_html,
    known_causes_items,
)
from evaluation_tools.pages.bespoke_page import (
    not_working_html as bespoke_not_working_html,
)
from evaluation_tools.pages.comparison import (
    evaluate_rows,
    format_value,
    tally_counts,
    tally_html,
    template_verdicts_drilldown,
    verdict_rows_html,
    verdicts,
)
from evaluation_tools.pages.design_layout import move_layout_first, move_section_before
from evaluation_tools.pages.downloads import insert_downloads
from evaluation_tools.pages.output import write_page
from evaluation_tools.pages.progress_section import insert_design_progress
from evaluation_tools.pages.upstream_links import link_upstream_issues
from evaluation_tools.raycrafter_label import raycrafter_label, tools_label

FRAME_PATH = Path(__file__).with_name("page_wrapper.html")
AUTHORS_SOURCE = (
    "the <code>.ZMX</code> file and the plots in <code>Authors_reference_output/</code>"
)
OUR_RUN_SOURCE = (
    "our own Zemax run in <code>Zemax_reference_output/</code>, and for the stored "
    "semi-diameters from the <code>.ZMX</code> file"
)


def excluded_html(results: dict) -> str:
    """Callout listing the semi-diameter rows that were not scored, with the reason."""
    excluded = [c for c in results["semi_diameter_check"] if c.get("excluded_reason")]
    if not excluded:
        return ""
    items = "".join(
        f"<p><strong>Surface {c['zemax_surface']}</strong>: Zemax {c['zemax_mm']:.4f} mm, "
        f"Optiland {c['optiland_mm']:.4f} mm. {html.escape(c['excluded_reason'])}</p>"
        for c in excluded
    )
    return f'<div class="callout warn"><strong class="h">Not scored</strong>{items}</div>'


def semi_diameter_rows_html(results: dict) -> str:
    """Rows for the full semi-diameter table (including unscored rows)."""
    lines = []
    for check in results["semi_diameter_check"]:
        ratio = check["optiland_mm"] / check["zemax_mm"]
        note = "not scored" if check.get("excluded_reason") else ""
        lines.append(
            f'      <tr><td class="num">{check["zemax_surface"]}</td>'
            f"<td>{html.escape(check['comment'])}</td>"
            f'<td class="num">{check["zemax_mm"]:.4f}</td>'
            f'<td class="num">{check["optiland_mm"]:.4f}</td>'
            f'<td class="num">{ratio:.4f}</td><td>{note}</td></tr>'
        )
    return "\n".join(lines)


def lens_rows_html(results: dict) -> str:
    """Prescription rows: Zemax radius, Optiland radius, thickness, glass, semi-diameter."""
    lines = []
    for row in results["lens_table"]:
        radius = format_value(row["radius_mm"])
        # No such number where Optiland refuses the file (None is a flat surface)
        optiland_radius = (
            format_value(row["optiland_radius_mm"]) if "optiland_radius_mm" in row else "not read"
        )
        thickness = "∞" if row["thickness_mm"] is None else format_value(row["thickness_mm"], 4)
        glass = "MIRROR" if row["is_mirror"] else (row["glass"] or "")
        semi = format_value(row["diam_mm"], 3) + ("" if row["diam_is_automatic"] else " (fixed)")
        aperture = (
            "" if row["clear_aperture_mm"] is None else format_value(row["clear_aperture_mm"], 3)
        )
        kind = row["type"] + (" (stop)" if row["is_stop"] else "")
        lines.append(
            f'      <tr><td class="num">{row["zemax"]}</td><td>{html.escape(row["comment"])}</td>'
            f"<td>{html.escape(kind)}</td>"
            f'<td class="num">{radius}</td><td class="num">{optiland_radius}</td>'
            f'<td class="num">{thickness}</td><td class="mono">{html.escape(glass)}</td>'
            f'<td class="num">{semi}</td><td class="num">{aperture}</td></tr>'
        )
    return "\n".join(lines)


def without_optiland_sections(body: str) -> str:
    """A template's body without the sections made from Optiland's trace (its layout and spots,
    the stored semi-diameters), for a file Optiland refuses (evaluation #225)."""
    for section_id in ("layout", "stored-semi-diameters"):
        body = re.sub(
            rf'<section id="{section_id}"[^>]*>.*?</section>\n*', "", body, count=1, flags=re.S
        )
    return body


def raycrafter_layout_html(design_dir: Path) -> str:
    """The layout section as RayCrafter draws it, for a file Optiland refuses; "" if RayCrafter
    has drawn none (``compare_raycrafter``)."""
    path = design_dir / "raycrafter_analysis" / zemax_run_page.COMPARISON
    figure = load_json(path).get("figs", {}).get("layout") if path.exists() else None
    if not figure:
        return ""
    drawn = zemax_run_page.figure_html(
        "raycrafter_analysis",
        figure,
        "RayCrafter's own ray diagram, as Optiland refuses the file. Light travels from left to "
        "right.",
    )
    return f'<section id="layout">\n  <h2>System layout</h2>\n{drawn}\n</section>\n\n'


def not_working_html(
    design: dict, failing: dict[str, list[dict]] | None, zemax_run: bool = True
) -> str:
    """The box at the top of the page.

    The "Not working" box is the failing rows of every table (``failing``, from the verdicts), as
    it is on every page: it cannot disagree with them. What is known about the failures, written
    by hand in ``design.json`` (``not_working``: what, detail, cause, issue), follows in a box of
    its own, "What we know about them". Without a Zemax run, ``failing`` is RayCrafter's refusal
    of the file where it refuses it (``zemax_run=False``), else None: then the hand-written list
    alone is shown, as the old box.
    """
    if failing is None:
        lis = known_causes_items(design)
        if not lis:
            return ""
        return (
            '<section id="not-working" style="padding-block:1.4rem .4rem;border-bottom:0">'
            '<div class="callout"><strong class="h">Not working on this page</strong>'
            f"<ul>{lis}</ul></div></section>"
        )
    footnote = AGAINST_OUR_RUN if zemax_run else "Every failing row of the tables below."
    return bespoke_not_working_html(failing, footnote) + known_causes_html(design)


def navigation_html(body: str) -> str:
    """Contents rail built from the ``<section id=...><h2>`` pairs in the page body."""
    items = []
    for match in re.finditer(
        r'<section id="([\w-]+)"[^>]*>\s*(?:<div[^>]*>)?\s*<h2>(.*?)</h2>', body
    ):
        items.append(f'    <li><a href="#{match[1]}">{match[2]}</a></li>')
    return "\n".join(items)


def meta_html(design: dict, results: dict, run: dict | None) -> str:
    """The row of small facts under the title; ``run`` is our own Zemax run, if any."""
    refused = "import_refused" in results  # then nothing of the system is known from Optiland
    wavelengths_um = design["wavelengths_um"] if refused else results["wavelengths_um"]
    wavelengths = ", ".join(f"{w:g}" for w in wavelengths_um)
    parts = [
        f"optiland <b>{html.escape(design['optiland_version'])}</b>",
        f"λ <b>{wavelengths} µm</b>",
    ]
    # The OpticStudio version that saved the file, where it is known ("unknown" in design.json
    # otherwise: then only our own run's version is shown)
    if design["zemax_version"] != "unknown":
        parts.append(
            f"Zemax <b>{html.escape(design['zemax_version'])}</b>" + (" (file)" if run else "")
        )
    elif not run:
        parts.append("Zemax version of the file <b>unknown</b>")
    if not refused:
        unit = "°" if results.get("field_unit", "deg") == "deg" else " mm"
        fields = ", ".join(f"{f:g}" for f in results["fields_deg"])
        parts += [f"EPD <b>{results['EPD_mm']:g} mm</b>", f"fields <b>{fields}{unit}</b>"]
    if run and run["when"]:
        parts.append(f"Zemax run <b>{html.escape(run['when'])}</b>")
    if run:
        versions = run["versions"]
        if "raycrafter_commit" in versions:
            parts.insert(1, raycrafter_label(versions))
        parts.append(f"Zemax <b>{html.escape(versions['opticstudio'])}</b> (our run)")
    return "\n".join(f"    <span>{part}</span>" for part in parts)


def build_design(design_dir: Path, write: bool = True) -> dict:
    """Write ``HTML_summary/index.html`` for one generic design; return its landing entry.

    With ``write=False`` nothing is written: only the entry is returned (``scoreboard.py``).
    """
    design = load_json(design_dir / "design.json")
    results = load_json(design_dir / "optiland_analysis" / "results.json")
    comparison_file = load_json(design_dir / "comparison.json")
    documents = {"results.json": results}
    rows = evaluate_rows(comparison_file, documents)
    counts = tally_counts(rows)
    run = zemax_run_page.build(design_dir)
    # Before a Zemax run, RayCrafter's refusal of the file is all there is to show of it
    refused = None if run else zemax_run_page.refused_before_zemax(design_dir)
    entry = {
        "design": design,
        "counts": counts,
        "rows": verdicts(rows),
        "dir_name": design_dir.name,
    }
    if run:
        entry["counts"], entry["rows"] = run["counts"], run["rows"]
        if "raycrafter_counts" in run:
            entry["raycrafter_counts"] = run["raycrafter_counts"]
            entry["raycrafter_rows"] = run["raycrafter_rows"]
        if "zemax_spread" in run:
            entry["zemax_spread"] = run["zemax_spread"]["landing"]
    if refused:
        entry["raycrafter_counts"] = refused["raycrafter_counts"]
        entry["raycrafter_rows"] = refused["raycrafter_rows"]
    if not write:
        return entry

    body = move_layout_first(
        (design_dir / "HTML_summary" / "template.html").read_text(encoding="utf-8")
    )
    if "import_refused" in results:
        body = raycrafter_layout_html(design_dir) + without_optiland_sections(body)
    body = template_verdicts_drilldown(body, rows)
    body = (
        body.replace("@@ZEMAX_RUN@@", run["html"] if run else refused["html"] if refused else "")
        .replace("@@TALLY@@", tally_html(counts))
        .replace("@@VERDICT_ROWS@@", verdict_rows_html(rows))
        .replace("@@EXCLUDED@@", excluded_html(results))
        .replace("@@LENS_ROWS@@", lens_rows_html(results))
        .replace("@@SD_ROWS@@", semi_diameter_rows_html(results))
    )
    body = move_section_before(body, "zemax-run", "reproduce")
    frame = FRAME_PATH.read_text(encoding="utf-8")
    page = (
        frame.replace("@@TITLE@@", html.escape(design["title"]))
        .replace(
            "@@TOOLS@@",
            f"Optiland and {tools_label(run['versions'])}"
            if run and "raycrafter_counts" in run
            else f"Optiland and {tools_label(refused['versions'])}"
            if refused
            else "Optiland",
        )
        .replace("@@ZEMAX_SOURCE@@", OUR_RUN_SOURCE if run else AUTHORS_SOURCE)
        .replace("@@LEDE@@", design["lede"])
        .replace("@@OPTILAND_VERSION@@", html.escape(design["optiland_version"]))
        .replace("@@META@@", meta_html(design, results, run))
        .replace("@@NAV@@", navigation_html(body))
        .replace(
            "@@NOT_WORKING@@",
            not_working_html(
                design,
                run["failing"] if run else refused["failing"] if refused else None,
                zemax_run=bool(run),
            ),
        )
        .replace("@@BODY@@", body)
    )
    if run and "zemax_spread" in run:
        page = zemax_spread.insert_callout(page, run["zemax_spread"]["callout"])
    if 'id="viewer"' not in body:  # drop the 3D viewer script when the page has no viewer
        page = re.sub(r"<!--VIEWER-->.*?<!--/VIEWER-->", "", page, flags=re.S)
    page = page.replace("$GENERATED", date.today().isoformat())
    page = link_upstream_issues(page)
    page = insert_design_progress(page, design_dir)
    page = insert_downloads(page, design_dir)
    write_page((design_dir / "HTML_summary" / "index.html"), page)
    return entry
