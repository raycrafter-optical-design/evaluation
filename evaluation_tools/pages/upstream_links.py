"""Links from a page's list of Optiland problems to where each stands upstream.

``upstream/upstream_issues.json`` says, for each numbered problem in
``upstream/optiland_issues_found.md``, which issues and pull requests in optiland/optiland are about it.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

UPSTREAM_PATH = Path(__file__).resolve().parent.parent.parent / "upstream" / "upstream_issues.json"


def upstream_links_html(issue_number: str) -> str:
    """ "Upstream: ..." line for local issue ``issue_number`` (links, or 'not yet filed')."""
    links = json.loads(UPSTREAM_PATH.read_text(encoding="utf-8"))["links"].get(issue_number, [])
    if not links:
        return '<span class="src">Upstream: not yet filed.</span>'
    parts = [
        f'<a href="{url}">{html.escape(label)}</a>' + (f" ({html.escape(note)})" if note else "")
        for label, url, note in links
    ]
    return f'<span class="src">Upstream: {", ".join(parts)}.</span>'


def link_upstream_issues(page: str) -> str:
    """Add an upstream line to every ``<li><b>N. ...`` entry of the page's issue list."""
    return re.sub(
        r"(<li><b>(\d+)\. .*?)(</li>)",
        lambda m: m.group(1) + " " + upstream_links_html(m.group(2)) + m.group(3),
        page,
        flags=re.S,
    )
