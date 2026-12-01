"""Generate the HTML summaries: one page per design, plus the landing page.

Usage (from the repository root)::

    uv run python -m evaluation_tools.build_summary

For each design in ``designs/from_zemax/<name>/`` this fills ``HTML_summary/template.html`` from
the design's result files (see ``pages/bespoke_page.py`` and ``pages/generic_page.py``) to give
``HTML_summary/index.html``. It then writes ``index.html`` in the repository root, listing the
designs by kind, and the redirect pages at the designs' old addresses. The output is committed,
so GitHub Pages needs no build step.

A design in ``designs/from_raycrafter/`` has no page builder yet: it is named in a warning and
left off the landing page.
"""

from __future__ import annotations

import sys
from pathlib import Path

from evaluation_tools.designs import (
    FROM_RAYCRAFTER,
    FROM_ZEMAX,
    REPO_ROOT,
    design_folders,
    load_json,
)
from evaluation_tools.pages import bespoke_page, generic_page
from evaluation_tools.pages.landing import build_landing
from evaluation_tools.pages.redirects import write_redirects


def main(root: Path = REPO_ROOT) -> None:
    """Rebuild every design page, the landing page and the redirects.

    Parameters
    ----------
    root : pathlib.Path
        The repository root.
    """
    for design_dir in design_folders(FROM_RAYCRAFTER, root):
        print(f"WARNING: no page builder yet for {design_dir}; not built", file=sys.stderr)

    entries = []
    for design_dir in design_folders(FROM_ZEMAX, root):
        # A design with "analysis": "generic" was analysed by from_zemax/analyze_zmx.py.
        generic = load_json(design_dir / "design.json").get("analysis") == "generic"
        build_design = generic_page.build_design if generic else bespoke_page.build_design
        entry = build_design(design_dir)
        entries.append(entry | {"kind": FROM_ZEMAX})
        print("wrote", design_dir / "HTML_summary" / "index.html")
    build_landing(entries, root)
    print("wrote", root / "index.html")
    for path in write_redirects(root):
        print("wrote", path)


if __name__ == "__main__":
    main()
