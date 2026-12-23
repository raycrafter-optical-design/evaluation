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
    """Give every ``<li><b>N. ...`` entry of the page's issue list the problem's one name in
    place of its number ("issue N", which ``problem_names.name_references`` shows by name when
    the page is written) and an upstream line."""

    def entry(match: re.Match) -> str:
        number = match.group(2)
        upstream = upstream_links_html(number).replace(
            '<span class="src">', f'<span class="src">issue {number} · ', 1
        )
        return f"<li><b>{match.group(3)}{match.group(4)} {upstream}{match.group(5)}"

    return re.sub(r"(<li><b>(\d+)\. )(.*?)(</b>.*?)(</li>)", entry, page, flags=re.S)
