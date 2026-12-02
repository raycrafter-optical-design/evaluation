"""Redirect pages at the addresses designs had before they were sorted by kind.

Designs used to be at ``designs/<name>/``; the made-in-Zemax ones are now at
``designs/from_zemax/<name>/``. Optiland's issues link to two of the old page addresses
(optiland/optiland#865, #1247 and #1248), so those two keep a page that sends the reader on.
The other designs' old addresses were linked from nowhere and have been dropped.
"""

from __future__ import annotations

from pathlib import Path

from evaluation_tools.designs import DESIGNS_FOLDER, FROM_ZEMAX

# Old addresses that other projects link to. New designs have no old address, so add none.
MOVED_FROM_ZEMAX = (
    "SMOD4.5",
    "twinkle_excitation",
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
