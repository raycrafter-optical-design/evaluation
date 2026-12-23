"""The small tag on a verdict row: "Zemax shortcut" (evaluation #160).

**Zemax shortcut**: the row is a Match because its difference is fully explained by a verified
Zemax approximation (route c, ``pages/linear_mapping``).

The pages once also tagged every row beyond numerical precision "can be improved"
(``rows.is_improvable``). On a Partial or Fail it said nothing the verdict did not, and readers
could not tell what it meant, so it is no longer shown (#225, log.md 2026-12-23); the scoreboard
still counts it.
"""

from __future__ import annotations

SHORTCUT_TEXT = "Zemax shortcut"


def tags_html(entry: dict) -> str:
    """The tags of a verdict row as HTML ("" if it has none).

    Parameters
    ----------
    entry : dict
        A verdict row (``result``, ``route``, ``note``, ...).
    """
    if entry.get("route") == "shortcut":
        return f'<span class="tag shortcut">{SHORTCUT_TEXT}</span>'
    return ""
