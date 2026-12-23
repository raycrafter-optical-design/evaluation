"""Generate the HTML summaries: one page per design, plus the landing page.

Usage (from the repository root)::

    uv run python -m evaluation_tools.build_summary

For each design in ``designs/from_zemax/<name>/`` this fills ``HTML_summary/template.html`` from
the design's result files (see ``pages/bespoke_page.py`` and ``pages/generic_page.py``) to give
``HTML_summary/index.html``. It then writes ``index.html`` in the repository root (a tile for
each kind of design), a page for each kind (``designs/<kind>/index.html``), the upstream issues
page (``upstream/index.html``) and the redirect pages at the designs' old addresses. The output is
git-ignored: ``publish_pages.py`` publishes it.

For each design in ``designs/from_raycrafter/<name>/`` it writes ``HTML_summary/index.html`` from
``raycrafter_analysis/zemax_comparison.json`` (see ``pages/raycrafter_page.py``); one that Zemax
has not been run on is listed on the landing page without a page.
"""

from __future__ import annotations

import sys
from pathlib import Path

from evaluation_tools import drift
from evaluation_tools.designs import (
    BLACKBOX,
    FROM_RAYCRAFTER,
    FROM_ZEMAX,
    REPO_ROOT,
    design_folders,
    load_json,
)
from evaluation_tools.pages import bespoke_page, blackbox_page, generic_page, raycrafter_page
from evaluation_tools.pages.failures_page import build_failures_page
from evaluation_tools.pages.failures_page import collect as collect_causes
from evaluation_tools.pages.home_page import build_landing
from evaluation_tools.pages.redirects import write_redirects
from evaluation_tools.pages.section_pages import build_section_pages
from evaluation_tools.pages.upstream_page import build_upstream_page


def build_design(design_dir: Path, write: bool = True) -> dict:
    """Build one design, whichever kind it is, and return its landing-page entry."""
    kind = design_dir.parent.name
    if kind == FROM_RAYCRAFTER:
        return raycrafter_page.build_design(design_dir, write=write)
    if kind == BLACKBOX:
        return blackbox_page.build_design(design_dir, write=write)
    # A design with "analysis": "generic" was analysed by from_zemax/analyze_zmx.py.
    generic = load_json(design_dir / "design.json").get("analysis") == "generic"
    return (generic_page if generic else bespoke_page).build_design(design_dir, write=write)


def build_entries(root: Path = REPO_ROOT, write: bool = True) -> list[dict]:
    """Build every design and return its landing-page entry, with ``kind`` added.

    Parameters
    ----------
    root : pathlib.Path
        The repository root.
    write : bool
        Write each design's ``HTML_summary/index.html``. ``scoreboard.py`` passes False, to read
        the verdicts without touching the pages.

    Returns
    -------
    list of dict
        The entries, designs made in Zemax first, as ``pages/landing.card_html`` takes them.
    """
    entries = []
    for design_dir in design_folders(FROM_ZEMAX, root):
        entry = build_design(design_dir, write=write)
        entries.append(entry | {"kind": FROM_ZEMAX})
        if write:
            print("wrote", design_dir / "HTML_summary" / "index.html")
    for design_dir in design_folders(FROM_RAYCRAFTER, root):
        entry = build_design(design_dir, write=write)
        entries.append(entry | {"kind": FROM_RAYCRAFTER})
        if not write:
            continue
        if "raycrafter_counts" in entry:
            print("wrote", design_dir / "HTML_summary" / "index.html")
        else:
            print(f"{design_dir.name}: no comparison with Zemax yet; no page", file=sys.stderr)
    for design_dir in design_folders(BLACKBOX, root):
        entry = build_design(design_dir, write=write)
        entries.append(entry | {"kind": BLACKBOX})
        if not write:
            continue
        if "raycrafter_counts" in entry:
            print("wrote", design_dir / "HTML_summary" / "index.html")
        else:
            print(
                f"{design_dir.name}: not compared with Zemax yet; no page",
                file=sys.stderr,
            )
    return entries


def main(root: Path = REPO_ROOT) -> None:
    """Rebuild every design page, the landing page and the redirects.

    Parameters
    ----------
    root : pathlib.Path
        The repository root.
    """
    entries = build_entries(root)
    records = collect_causes(entries, root)  # each partial or fail row with its cause
    build_landing(entries, root, records)  # reads the previous snapshot before it is replaced below
    print("wrote", drift.write_snapshot(entries, root))
    print("wrote", root / "index.html")
    for path in [
        *build_section_pages(entries, root, records),
        build_upstream_page(root),
        build_failures_page(entries, root),
    ]:
        print("wrote", path)
    for path in write_redirects(root):
        print("wrote", path)


if __name__ == "__main__":
    main()
