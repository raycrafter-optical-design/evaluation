"""The landing page, ``index.html`` in the repository root: a short intro, a tile for each kind of
design with its counts, and the summary graphs in ``progress/``.

The graphs are written by ``2026_RayCrafter/track_progress.py`` (outside this repository); it
copies ``progress_normalised.png`` and ``progress_totals.png`` into
``progress/`` here (and one graph per design, ``progress/by_design/``, shown on its page).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from evaluation_tools.pages import failures_page, section_pages, site_frame
from evaluation_tools.pages.output import write_page
from evaluation_tools.raycrafter_label import raycrafter_label
from evaluation_tools.versions import versions

INTRO_START = (
    'For each optical design, how closely does <a href="https://github.com/optiland/optiland">'
    'Optiland</a>, and <a href="https://github.com/raycrafter-optical-design/raycrafter">'
    "RayCrafter</a> built on it, reproduce what Zemax OpticStudio gives? "
)
INTRO_END = (
    "The designs are in three groups: made in Zemax, made in RayCrafter, and vendors' black boxes."
)


def intro_html(pinned: dict[str, str]) -> str:
    """The lede, saying which RayCrafter is pinned; a page's results may be from an earlier
    one, and each page names its own."""
    return (
        f"{INTRO_START}Pinned: {raycrafter_label(pinned)}; each page names the RayCrafter "
        f"its results came from. {INTRO_END}"
    )


def progress_html() -> str:
    """The summary graphs: written by ``track_progress.py`` into ``progress/``."""
    return (
        '<section id="progress" class="progress">\n  <h2>Progress</h2>\n'
        "  <p>The first graph does not grow as designs are added: rows as a share of all rows, "
        "and how many designs have no failing row or match on every row.</p>\n"
        '    <figure><div class="plate"><img src="progress/progress_normalised.png" '
        'alt="Failing and partial rows as a share of all rows, and designs with no failing row or '
        'every row matching, over time, for RayCrafter and Optiland"></div>'
        "<figcaption>Normalised progress: share of rows, and designs passing.</figcaption></figure>\n"
        '    <figure><div class="plate"><img src="progress/progress_totals.png" '
        'alt="Rows not matching Zemax over time, for RayCrafter and Optiland, and the number of '
        'designs compared"></div>'
        "<figcaption>Failing and partial rows over time, all designs.</figcaption></figure>\n"
        "</section>"
    )


def build_landing(entries: list[dict], root: Path) -> None:
    """Write ``index.html`` in the repository root: a short intro, a tile for each kind of design
    (``section_pages.tile_html``) and the summary graphs.

    Parameters
    ----------
    entries : list of dict
        Built designs: ``design`` (its design.json), ``kind``, ``dir_name``, ``counts`` (Optiland's;
        designs made in Zemax only) and, where RayCrafter was compared, ``raycrafter_counts``.
    root : pathlib.Path
        The repository root.
    """
    tiles = "".join(section_pages.tile_html(kind, entries) for kind in section_pages.SECTION_TITLES)
    tiles += failures_page.tile_html(failures_page.collect(entries, root))
    body = (
        f'<section id="kinds">\n  <div class="tiles">{tiles}</div>\n'
        "  <p>Each page gives the verdict first (match, partial or fail, from stated tolerances), "
        'then the evidence. <a href="upstream/index.html">Upstream issues found</a> lists what we '
        "found in Optiland and where each report stands.</p>\n</section>\n\n" + progress_html()
    )
    page = site_frame.render_page(
        key="home",
        depth=0,
        title="Optiland and RayCrafter against Zemax",
        eyebrow="RayCrafter evaluation",
        heading="Optiland and RayCrafter against Zemax",
        lede=intro_html(versions()),
        body=body,
        date=date.today().isoformat(),
    )
    write_page(root / "index.html", page)
