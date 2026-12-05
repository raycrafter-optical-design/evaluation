"""Short visible prose with the rest collapsed: the ``<!--more-->`` marker.

A lede, finding or "what we know" item in ``design.json`` (or a paragraph of a design's
``template.html``) is a few short sentences: what is compared, the result and the cause. What does
not fit (derivations, secondary numbers, method) follows ``MORE_MARK`` and is shown collapsed under
"More detail". ``tests/test_unit/test_note_length.py`` keeps the visible text short.
"""

from __future__ import annotations

import re

MORE_MARK = "<!--more-->"


def split_more(text: str) -> tuple[str, str]:
    """The visible part of some HTML and the part after ``MORE_MARK`` ("" if there is none)."""
    visible, _, more = text.partition(MORE_MARK)
    return visible.strip(), more.strip()


def more_html(more: str) -> str:
    """The collapsed "More detail" block of some HTML ("" if there is none)."""
    if not more:
        return ""
    return f'<details class="more"><summary>More detail</summary>{more}</details>'


_MARKED = re.compile(
    r"<(p|li)([^>]*)>((?:(?!</\1>).)*?)" + re.escape(MORE_MARK) + r"(.*?)</\1>", re.S
)


def expand_more(page: str) -> str:
    """The page with each paragraph or list item that holds ``MORE_MARK`` split at it: the visible
    part, then the rest in a collapsed "More detail" (after the paragraph, inside the list item)."""

    def expand(found: re.Match) -> str:
        tag, attributes, visible, more = found.groups()
        block = more_html(more.strip())
        if tag == "p":
            return f"<p{attributes}>{visible.strip()}</p>{block}"
        return f"<li{attributes}>{visible.strip()}{block}</li>"

    return _MARKED.sub(expand, page)
