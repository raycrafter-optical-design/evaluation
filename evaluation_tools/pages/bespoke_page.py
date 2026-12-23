"""The page of a design that has its own analysis script (SMOD4.5).

Reads ``comparison.json``, ``optiland_analysis/results.json``, ``Authors_reference_output/
zemax_digitised.json`` and, where there is one, ``raycrafter_analysis/raycrafter_results.json``,
and fills the design's ``HTML_summary/template.html``.
"""

from __future__ import annotations

import html
import json
from datetime import date
from pathlib import Path

from evaluation_tools.designs import load_json
from evaluation_tools.pages import zemax_run_page, zemax_spread
from evaluation_tools.pages.comparison import (
    evaluate_rows,
    format_value,
    tallies_html,
    tally_counts,
    template_verdicts_drilldown,
    verdict_head_html,
    verdict_rows_html,
    verdicts,
)
from evaluation_tools.pages.concise import more_html, split_more
from evaluation_tools.pages.design_layout import move_layout_first, move_section_before
from evaluation_tools.pages.downloads import insert_downloads
from evaluation_tools.pages.output import write_page
from evaluation_tools.pages.progress_section import insert_design_progress
from evaluation_tools.pages.row_links import link_label
from evaluation_tools.pages.upstream_links import link_upstream_issues, upstream_links_html
from evaluation_tools.raycrafter_label import raycrafter_label


def lens_rows_html(rows: list[dict]) -> str:
    """Table body for the lens data section."""
    out = []
    for r in rows:
        if r["zemax"] == 0:
            thickness = "∞"
        elif r.get("thickness") is None:
            thickness = "—"
        else:
            thickness = format_value(r["thickness"], 4)
        indices = r["n"] or [None, None, None]
        is_glass = r["material"] not in ("Air", "MIRROR")
        index_text = [f"{x:.5f}" if (x is not None and is_glass) else "" for x in indices]
        kind = r["type"] + (" (stop)" if r["stop"] else "")
        out.append(
            "      <tr>"
            f'<td class="num">{r["zemax"]}</td>'
            f"<td>{html.escape(r['comment'])}</td>"
            f"<td>{html.escape(kind)}</td>"
            f'<td class="num">{format_value(r["radius"])}</td>'
            f'<td class="num">{thickness}</td>'
            f'<td class="mono">{html.escape(r["material"])}</td>'
            + "".join(f'<td class="num">{x}</td>' for x in index_text)
            + "</tr>"
        )
    return "\n".join(out)


AGAINST_OUR_RUN = "Every failing row of the tables below, against our own Zemax run."


def not_working_html(failing: dict[str, list[dict]], footnote: str = AGAINST_OUR_RUN) -> str:
    """The box at the top of the page: every failing row of each tool, from the verdicts.

    ``failing`` maps a tool's name to its failing rows (``zemax_run_page.failing_rows``), and
    ``footnote`` says what they are. Empty if nothing fails.
    """
    items = "".join(
        f"<li>{tool}: {link_label(html.escape(entry['label']), entry['label'], tool.lower())}, "
        f"{html.escape(entry['what'])}</li>"
        for tool, entries in failing.items()
        for entry in entries
    )
    if not items:
        return ""
    return (
        '<section id="not-working" style="padding-block:1.4rem .4rem;border-bottom:0">'
        '<div class="callout"><strong class="h">Not working on this page</strong>'
        f"<ul>{items}</ul>"
        f'<p class="src">{footnote}</p>'
        "</div></section>\n\n"
    )


def known_causes_items(design: dict) -> str:
    """The list items of what is known about the failures, written by hand in ``design.json``
    (``not_working``: what and cause, with detail and issue where there are any); empty if
    there are none.

    Raises
    ------
    ValueError
        If an item has no ``what`` or no ``cause``, naming the design.
    """
    items = []
    for number, item in enumerate(design.get("not_working", []), start=1):
        missing = [key for key in ("what", "cause") if not item.get(key)]
        if missing:
            raise ValueError(
                f"{design.get('name', '?')}: not_working item {number} in design.json has no "
                f"{' or '.join(missing)}"
            )
        shown, hidden = split_more(item.get("detail", ""))
        issue = item.get("issue")
        items.append(
            f"<li><b>{item['what']}</b> {shown} "
            f"<i>Cause: {item['cause']}</i> "
            f"{upstream_links_html(issue) if issue else ''}"
            f"{more_html(hidden)}</li>"
        )
    return "".join(items)


def known_causes_html(design: dict) -> str:
    """The box "What we know about them" below the "Not working" box (``known_causes_items``);
    empty if the design has nothing written."""
    items = known_causes_items(design)
    if not items:
        return ""
    style = "padding-block:0 .4rem;border-bottom:0"
    return (
        f'<section id="known-causes" style="{style}"><div class="callout info">'
        f'<strong class="h">What we know about them</strong><ul>{items}</ul></div></section>'
    )


def versions_text(design: dict, results: dict, raycrafter_results: dict | None) -> str:
    """Which versions made the numbers, for a page's footer. Optiland's results made before
    they recorded their version are of the design's ``optiland_version``."""
    optiland = results.get("versions", {}).get("optiland") or design["optiland_version"]
    text = f"Optiland {optiland}"
    if raycrafter_results is not None:
        used = raycrafter_results["versions"]
        text += (
            f"; RayCrafter {used['raycrafter']} (commit {used['raycrafter_commit'][:10]}, "
            f"with Optiland {used['optiland']})"
        )
    return html.escape(text)


def meta_versions_html(
    design: dict, results: dict, raycrafter_results: dict | None, run: dict | None
) -> str:
    """The versions in the row of small facts under a bespoke page's title: Optiland's and
    RayCrafter's as their results recorded them, and the OpticStudio of our own Zemax run."""
    optiland = results.get("versions", {}).get("optiland") or design["optiland_version"]
    parts = [f"optiland <b>{html.escape(optiland)}</b>"]
    run_versions = run.get("versions", {}) if run else {}
    # The RayCrafter rows shown come from our Zemax run's comparison where there is one
    raycrafter_versions = (
        run_versions
        if "raycrafter_commit" in run_versions
        else (raycrafter_results or {}).get("versions", {})
    )
    if "raycrafter_commit" in raycrafter_versions:
        parts.append(raycrafter_label(raycrafter_versions))
    if "opticstudio" in run_versions:
        parts.append(f"Zemax <b>{html.escape(run_versions['opticstudio'])}</b> (our run)")
    return "\n    ".join(f"<span>{part}</span>" for part in parts)


def chart_data(results: dict, zemax_digitised: dict, raycrafter_results: dict | None) -> dict:
    """Data for the two SVG charts: Zemax curves (digitised), Optiland's points and, where
    there are any, RayCrafter's."""
    data = {}
    if raycrafter_results is not None:
        wavefront = raycrafter_results["wavefront"]
        data = {
            "r_deg": wavefront["deg"],
            "r_wfe": wavefront["rms_waves"],
            "r_strehl": wavefront["strehl"],
        }
    return data | {
        "zdeg": zemax_digitised["field_deg"],
        "z_wfe": zemax_digitised["rms_wfe_waves"],
        "z_strehl": zemax_digitised["strehl"],
        "o_wdeg": results["rms"]["deg_wfe"],
        "o_wfe": results["rms"]["wfe_waves"],
        "o_sdeg": results["strehl"]["deg"],
        "o_strehl": results["strehl"]["fft"],
    }


def build_design(design_dir: Path, write: bool = True) -> dict:
    """Write ``HTML_summary/index.html`` for one design and return its landing-page entry.

    With ``write=False`` nothing is written: only the entry is returned (``scoreboard.py``).
    """
    design = load_json(design_dir / "design.json")
    results = load_json(design_dir / "optiland_analysis" / "results.json")
    digitised = load_json(design_dir / "Authors_reference_output" / "zemax_digitised.json")
    comparison_file = load_json(design_dir / "comparison.json")
    documents = {"results.json": results, "zemax_digitised.json": digitised}
    raycrafter_path = design_dir / "raycrafter_analysis" / "raycrafter_results.json"
    raycrafter = load_json(raycrafter_path) if raycrafter_path.exists() else None
    if raycrafter is not None:
        documents["raycrafter_results.json"] = raycrafter
    rows = evaluate_rows(comparison_file, documents)
    counts = tally_counts(rows)
    entry = {
        "design": design,
        "counts": counts,
        "rows": verdicts(rows),
        "dir_name": design_dir.name,
    }
    counts_by_tool = {"Optiland": counts}
    adjustments = ""
    if raycrafter is not None:
        entry["raycrafter_counts"] = tally_counts(rows, "raycrafter_result")
        entry["raycrafter_rows"] = verdicts(rows, "raycrafter_result")
        counts_by_tool["RayCrafter"] = entry["raycrafter_counts"]
        adjustments = "".join(f"<li>{html.escape(line)}</li>" for line in raycrafter["adjustments"])

    run = zemax_run_page.build(design_dir)
    if run:  # our own Zemax run replaces the verdicts read off the authors' plots
        entry["counts"], entry["rows"] = run["counts"], run["rows"]
        if "raycrafter_counts" in run:
            entry["raycrafter_counts"] = run["raycrafter_counts"]
            entry["raycrafter_rows"] = run["raycrafter_rows"]
        if "zemax_spread" in run:
            entry["zemax_spread"] = run["zemax_spread"]["landing"]
    if not write:
        return entry
    template = move_layout_first(
        (design_dir / "HTML_summary" / "template.html").read_text(encoding="utf-8")
    )
    template = template_verdicts_drilldown(template, rows)
    if run:  # the box of what fails comes straight after the header, above the layout
        box = not_working_html(run["failing"]) + known_causes_html(design)
        template = template.replace("</header>\n", "</header>\n\n" + box, 1)
    page = (
        template.replace("@@ZEMAX_RUN@@", run["html"] if run else "")
        .replace("@@TITLE@@", html.escape(design["name"]))
        .replace("@@TALLIES@@", tallies_html(counts_by_tool))
        .replace("@@VERDICT_HEAD@@", verdict_head_html(rows))
        .replace("@@VERDICT_ROWS@@", verdict_rows_html(rows))
        .replace("@@RAYCRAFTER_ADJUSTMENTS@@", adjustments)
        .replace("$LENS_ROWS", lens_rows_html(results["lens_table"]))
        .replace("$GENERATED", date.today().isoformat())
        .replace("$ZEMAX_RUN_WHEN", html.escape(run["when"]) if run else "date not recorded")
        .replace("$VERSIONS", versions_text(design, results, raycrafter))
        .replace("$META_VERSIONS", meta_versions_html(design, results, raycrafter, run))
        .replace("@@CHART_DATA@@", json.dumps(chart_data(results, digitised, raycrafter)))
    )
    page = move_section_before(link_upstream_issues(page), "zemax-run", "reproduce")
    if run and "zemax_spread" in run:
        page = zemax_spread.insert_callout(page, run["zemax_spread"]["callout"])
    page = insert_design_progress(page, design_dir)
    page = insert_downloads(page, design_dir)
    write_page((design_dir / "HTML_summary" / "index.html"), page)
    return entry
