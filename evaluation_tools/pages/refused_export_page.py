"""The page of a design made in RayCrafter whose exported file Zemax refuses
(``from_raycrafter/zemax_refusal.py``): one Fail row with Zemax's message, and no other row."""

from __future__ import annotations

import html
from pathlib import Path

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE
from evaluation_tools.pages.raycrafter_sections import design_layout_html, tested_html
from evaluation_tools.pages.rows import failed
from evaluation_tools.pages.zemax_run_page import run_when, table_html
from evaluation_tools.raycrafter_label import version_callout

RAYCRAFTER = "https://github.com/raycrafter-optical-design/raycrafter"
REPOSITORY = "https://github.com/raycrafter-optical-design/evaluation/blob/main"
REFUSED_LABEL = "Zemax opens the file RayCrafter exports"


def is_refused(results: dict) -> bool:
    """Whether a ``zemax_comparison.json`` is of a file Zemax refuses."""
    return "zemax_refused" in results


def refused_rows(results: dict) -> list[dict]:
    """The one row. A row for each number never computed would count one refusal many times."""
    return [failed(REFUSED_LABEL, "refused", f"Zemax: “{results['zemax_refused']}”")]


def refused_body_html(design_dir: Path, design: dict, results: dict, rows: list[dict]) -> str:
    """The page's sections: the design, what it tests, the row, and how Zemax was run."""
    record = load_json(design_dir / RECORD_FILE)
    commit = record["versions"]["raycrafter_commit"]
    folder = f"{REPOSITORY}/designs/from_raycrafter/{design_dir.name}"
    layout = design_layout_html(design_dir, design, results)
    return f"""{layout}{tested_html(design)}<section id="verdict">
  <h2>RayCrafter against Zemax</h2>
  {version_callout(results["versions"])}
  <p>The <code>.zmx</code> was exported at
  <a href="{RAYCRAFTER}/commit/{commit}">{commit[:8]}</a>. Zemax does not accept it, so it gave no
  number, and nothing else is compared.</p>
{table_html(rows)}
</section>

<section id="zemax-run" style="border-bottom:0">
  <h2>How Zemax was run</h2>
  <p>By <code>make_zemax_reference.py</code>, the same way for every design, on
  {html.escape(run_when(design_dir) or results["zemax_run"])}, on
  <code>{html.escape(record["zmx"])}</code> exactly as exported. What was asked for, and why:
  <a href="{folder}/zemax_analyses.md">zemax_analyses.md</a>.</p>
</section>
"""
