"""The landing page, ``index.html`` in the repository root: a short intro, a tile for each kind of
design with its counts, and the progress charts (``progress_section.py``).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from evaluation_tools import progress
from evaluation_tools.pages import (
    failures_page,
    progress_section,
    section_pages,
    severity,
    site_frame,
    why_differ,
)
from evaluation_tools.pages.output import write_page
from evaluation_tools.raycrafter_label import raycrafter_label
from evaluation_tools.versions import versions

INTRO = (
    'How closely do <a href="https://github.com/optiland/optiland">Optiland</a>, and '
    '<a href="https://github.com/raycrafter-optical-design/raycrafter">RayCrafter</a> built on '
    "it, reproduce what Zemax OpticStudio gives? Each design was made in Zemax, made in "
    "RayCrafter, or is a vendor's black box."
)


def meta_html(pinned: dict[str, str]) -> str:
    """The line under the lede: which RayCrafter and Optiland are pinned. A page's results may
    be from an earlier RayCrafter, and each page names its own."""
    return (
        f"<span>pinned: {raycrafter_label(pinned)}</span>"
        f"<span>optiland <b>{pinned['optiland']}</b></span>"
        "<span>each page names its own</span>"
    )


LEGEND = (
    '<section id="legend">\n  <h2>What the verdicts mean</h2>\n'
    "  <p>Each quantity has a scale <b>S</b>, the smallest difference that matters. "
    "<b>Match</b>: within S/100, within numerical precision, or explained by a <i>Zemax "
    "shortcut</i>. <b>Partial</b>: within S. <b>Fail</b>: beyond. Not counted in these: "
    "<b>Zemax unsure</b> (its own two methods differ by more than S) and <b>different "
    "definition</b> (the tool means another quantity).</p>\n"
    f"  <p>{severity.MEANING}</p>\n"
    '  <details class="more"><summary>More detail</summary>A row is a different definition only '
    "where the same quantity is also scored like for like. "
    "S is the depth of focus "
    "(wavelength / NA squared) for focus and axial positions, the Airy radius (0.61 wavelength / "
    "NA) for ray positions, 10 % for an RMS spot, 1 % for focal length and f-number, 0.01 waves "
    "(or 1 % of Zemax's value where larger) for RMS wavefront, 0.05 for the Strehl ratio and "
    "0.03 for the MTF. The NA and the wavelength are Zemax's own. Every other quantity keeps "
    "its earlier limit as both precision and S. One scale serves RayCrafter, Optiland and the "
    "surrogates (evaluation #160). Each limit and its reason is in "
    "<code>evaluation_tools/pages/tolerances.py</code>. The severity of a Fail is set against "
    "the same S; its factor, and why, are there too (evaluation #225).</details>\n"
    "</section>"
)


def build_landing(entries: list[dict], root: Path, records: list[dict] | None = None) -> None:
    """Write ``index.html`` in the repository root: a short intro, a tile for each kind of design
    (``section_pages.tile_html``) and the progress charts.

    Parameters
    ----------
    entries : list of dict
        Built designs: ``design`` (its design.json), ``kind``, ``dir_name``, ``counts`` (Optiland's;
        designs made in Zemax only) and, where RayCrafter was compared, ``raycrafter_counts``.
    root : pathlib.Path
        The repository root.
    records : list of dict, optional
        Each partial or fail row with its cause (``failures_page.collect``); collected if not
        given.
    """
    if records is None:
        records = failures_page.collect(entries, root)
    tiles = "".join(
        section_pages.tile_html(kind, entries, records=records)
        for kind in section_pages.SECTION_TITLES
    )
    tiles += failures_page.tile_html(records)
    body = (
        f"{why_differ.panel_html(records)}\n\n"
        f'<section id="kinds">\n  <div class="tiles">{tiles}</div>\n'
        "  <p>Each page gives the verdict first (match, partial or fail, from stated tolerances; "
        "a fail as a discrepancy or a failure), "
        'then the evidence. <a href="upstream/index.html">Upstream issues found</a> lists what we '
        "found in Optiland and where each report stands.</p>\n"
        f"</section>\n\n{LEGEND}\n\n" + progress_section.summary_html(progress.load(root))
    )
    page = site_frame.render_page(
        key="home",
        depth=0,
        title="Optiland and RayCrafter against Zemax",
        eyebrow="RayCrafter evaluation",
        heading="Optiland and RayCrafter against Zemax",
        lede=INTRO,
        meta=meta_html(versions()),
        body=body,
        date=date.today().isoformat(),
    )
    write_page(root / "index.html", page)
