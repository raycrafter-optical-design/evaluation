"""A design page's own progress graph: ``progress/by_design/<design folder name>.png`` in the
repository root, written by ``2026_RayCrafter/track_progress.py`` (outside this repository).

The graph is shown in a collapsed "Progress" section at the end of the page, and only where the
file exists.
"""

from __future__ import annotations

import html
from pathlib import Path

BY_DESIGN_FOLDER = Path("progress") / "by_design"

CAPTION = "RayCrafter's failing and partial rows on this design, over time."


def progress_figure_path(design_dir: Path) -> Path:
    """Where the design's graph is, whether or not it exists (the repository root is three
    folders above ``designs/<kind>/<name>``)."""
    return design_dir.parents[2] / BY_DESIGN_FOLDER / f"{design_dir.name}.png"


def progress_section_html(design_dir: Path) -> str:
    """The collapsed "Progress" section with the design's graph, or "" if there is no graph."""
    if not progress_figure_path(design_dir).is_file():
        return ""
    source = f"../../../../{BY_DESIGN_FOLDER.as_posix()}/{html.escape(design_dir.name)}.png"
    return (
        '<section id="progress">\n'
        '  <details class="drilldown"><summary>Progress</summary>\n'
        f'    <figure><div class="plate"><img src="{source}" alt="{html.escape(CAPTION)}"></div>'
        f"<figcaption>{html.escape(CAPTION)}</figcaption></figure>\n"
        "  </details>\n</section>\n\n"
    )


def insert_design_progress(page: str, design_dir: Path) -> str:
    """``page`` with the progress section before its footer (nothing added without a graph)."""
    section = progress_section_html(design_dir)
    for marker in ("<footer", "</main>"):
        if section and marker in page:
            return page.replace(marker, section + marker, 1)
    return page
