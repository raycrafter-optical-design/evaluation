"""The small tags on a verdict row: "Zemax shortcut" and "can be improved" (evaluation #160).

* **Zemax shortcut**: the row is a Match because its difference is fully explained by a verified
  Zemax approximation (route c, ``pages/linear_mapping``).
* **can be improved**: the difference is above the two programs' numerical precision and is not
  explained by such a shortcut (``rows.is_improvable``), so the gap is on our side. The tag links
  the issue the row's note cites, where it cites one (``failure_causes.issues_in``): a RayCrafter
  issue, an evaluation issue or an Optiland problem on the upstream page.
"""

from __future__ import annotations

import html

from evaluation_tools.failure_causes import issue_url, issues_in
from evaluation_tools.pages.rows import is_improvable, summary_of

IMPROVE_TEXT = "can be improved"
SHORTCUT_TEXT = "Zemax shortcut"


def issue_of(entry: dict) -> str:
    """The first issue the row's note cites ("" if none), as ``failure_causes.issues_in`` names it."""
    found = issues_in(summary_of(entry.get("note", "")))
    return found[0] if found else ""


def tags_html(entry: dict, depth: int = 0) -> str:
    """The tags of a verdict row as HTML ("" if it has none).

    Parameters
    ----------
    entry : dict
        A verdict row (``result``, ``route``, ``note``, ...).
    depth : int
        How many folders the page is below the repository root, for a link to the upstream page.
    """
    tags = []
    if entry.get("route") == "shortcut":
        tags.append(f'<span class="tag shortcut">{SHORTCUT_TEXT}</span>')
    if is_improvable(entry):
        issue = issue_of(entry)
        text = IMPROVE_TEXT
        if issue:
            url = issue_url(issue)
            if url.startswith("upstream/"):
                url = "../" * depth + url
            text = f'{IMPROVE_TEXT}: <a href="{html.escape(url)}">{html.escape(issue)}</a>'
        tags.append(f'<span class="tag improve">{text}</span>')
    return "".join(tags)
