"""Sections of the page of a design made in RayCrafter that say what it is about: what is
tested, what fails, and Zemax's own pictures of the layout."""

from __future__ import annotations

import html
from pathlib import Path

from evaluation_tools.from_raycrafter.export_record import RECORD_FILE, fingerprint
from evaluation_tools.from_raycrafter.folds import LAYOUTS_FOLDER, zemax_layouts
from evaluation_tools.pages.zemax_run import figure_html

ISSUES = "https://github.com/raycrafter-optical-design/raycrafter/issues"
VIEW_CAPTIONS = {
    "view_x0_y0": "Zemax: seen from the side (z right, y up).",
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
    return f"""<section id="tested">
  <h2>What is tested</h2>
  <p>{html.escape(design["tests"])}</p>
  <p>Issue: {links}.</p>
</section>

"""


def not_working_html(design: dict, rows: list[dict]) -> str:
    """The box at the top of a page: every failing row, and what is known about the failures
    (``findings`` in ``design.json``). Empty if nothing fails."""
    failing = [entry for entry in rows if entry["result"] == "fail"]
    if not failing:
        return ""
    items = "".join(
        f"<li>{html.escape(entry['label'])}: differs by {html.escape(str(entry['difference']))}</li>"
        for entry in failing
    )
    findings = "".join(f"<p>{html.escape(text)}</p>" for text in design.get("findings", []))
    return (
        '<section style="border-bottom:0;padding-bottom:0">'
        '<div class="callout"><strong class="h">Not working on this page</strong>'
        f"<ul>{items}</ul>{findings}</div></section>"
    )


def zemax_layouts_html(design_dir: Path, results: dict) -> str:
    """Zemax's 3D layout beside RayCrafter's own, for a folded design whose pictures are of the
    present export."""
    layouts = zemax_layouts(design_dir)
    if layouts is None or "layout_3d" not in results["figs"]:
        return ""
    if layouts["zmx_sha256"] != fingerprint(design_dir / layouts["zmx"]):
        raise ValueError(f"{design_dir.name}: the pictures are of another export ({RECORD_FILE})")
    views = [
        figure_html(LAYOUTS_FOLDER, f"{name}.png", caption)
        for name, caption in VIEW_CAPTIONS.items()
    ]
    ours = figure_html(
        "raycrafter_analysis",
        results["figs"]["layout_3d"],
        "RayCrafter's 3D scene from the side, the end and above.",
    )
    pairs = "\n".join(
        '  <div class="pair">\n' + "\n".join(views[i : i + 2]) + "\n  </div>"
        for i in range(0, len(views), 2)
    )
    return f"""<section id="folded-layout">
  <h2>The folded layout</h2>
{ours}
{pairs}
</section>

"""
