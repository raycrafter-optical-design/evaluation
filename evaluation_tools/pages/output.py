"""Writing a generated page to disk, the same way for every page."""

from __future__ import annotations

import re
from pathlib import Path

from evaluation_tools.pages.concise import expand_more
from evaluation_tools.pages.row_links import resolve_row_links

STYLE_LINK = re.compile(r'<link rel="stylesheet" href="((?:\.\./)*)style\.css">')


SHARED_SCRIPTS = ("lightbox.js", "open_in_raycrafter.js", "progress_charts.js")


def add_lightbox(page: str) -> str:
    """``page`` with the shared scripts loaded before ``</body>``: ``lightbox.js`` (click a
    figure to enlarge it), ``open_in_raycrafter.js`` (the "Open in RayCrafter" buttons,
    raycrafter #292) and ``progress_charts.js`` (the progress charts).

    The scripts sit beside ``style.css`` in the repository root, so their relative path is the
    stylesheet link's. A page with no such link (a fragment) is left alone.
    """
    link = STYLE_LINK.search(page)
    if not link:
        return page
    scripts = "".join(
        f'<script src="{link.group(1)}{name}"></script>\n'
        for name in SHARED_SCRIPTS
        if name not in page
    )
    return page.replace("</body>", scripts + "</body>", 1) if scripts else page


def write_page(path: Path, page: str) -> None:
    """Write ``page`` with no trailing spaces and one final newline, its ``<!--more-->`` markers
    made into collapsed "More detail" blocks (``concise.expand_more``).

    A placeholder that fills with nothing leaves its indentation behind; stripping it here keeps
    the generated pages exactly as the pre-commit hooks want them, so that rebuilding a page
    from unchanged data changes nothing.
    """
    page = add_lightbox(resolve_row_links(expand_more(page)))
    lines = [line.rstrip() for line in page.splitlines()]
    path.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")
