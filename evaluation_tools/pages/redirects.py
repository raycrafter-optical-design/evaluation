"""Redirect pages at the addresses designs had before they were sorted by kind.

Designs used to be at ``designs/<name>/``; the made-in-Zemax ones are now at
``designs/from_zemax/<name>/``. Other projects' issues link to the old page addresses, so each
old address keeps a page that sends the reader on.
"""

from __future__ import annotations

from pathlib import Path

from evaluation_tools.designs import DESIGNS_FOLDER, FROM_ZEMAX

# The designs that existed before the move. New designs have no old address, so add none.
MOVED_FROM_ZEMAX = (
    "SMOD4.5",
    "twinkle_collection",
    "twinkle_excitation",
    "twinkle_scan_lens",
    "twinkle_tube_lens",
)

REDIRECT_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Moved</title>
<meta http-equiv="refresh" content="0; url=@@TARGET@@">
<link rel="canonical" href="@@TARGET@@">
</head>
<body>
<p>This page has moved to <a href="@@TARGET@@">@@TARGET@@</a>.</p>
</body>
</html>
"""


def write_redirects(root: Path) -> list[Path]:
    """Write the redirect page for each moved design, and return the paths written.

    Parameters
    ----------
    root : pathlib.Path
        The repository root.
    """
    written = []
    for name in MOVED_FROM_ZEMAX:
        # Relative to the old page, which is in ``designs/<name>/HTML_summary/``.
        target = f"../../{FROM_ZEMAX}/{name}/HTML_summary/index.html"
        page = root / DESIGNS_FOLDER / name / "HTML_summary" / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(REDIRECT_TEMPLATE.replace("@@TARGET@@", target), encoding="utf-8")
        written.append(page)
    return written
