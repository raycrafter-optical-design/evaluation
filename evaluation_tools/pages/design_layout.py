"""Moves a design's own layout section to the top of its page.

Every page starts with the picture of what is being tested (its 2D layout), so that the reader
knows the design before the verdict. The templates of the designs made in Zemax put it where
they please; this module moves it, after the page's header and before everything else.
"""

from __future__ import annotations

import re

LAYOUT_SECTION = re.compile(r'<section id="layout"[^>]*>.*?</section>\n*', flags=re.S)
HEADER_END = "</header>"


def move_layout_first(body: str) -> str:
    """Move ``<section id="layout">`` to the top of ``body``.

    The top is just after the page's ``</header>`` if it has one, else the start of the text. A
    body with no layout section, or with one that holds nested sections (which this cannot move
    safely), is returned unchanged.

    Parameters
    ----------
    body : str
        A template's HTML, before its placeholders are filled.

    Returns
    -------
    str
        The same HTML with the layout section first.
    """
    match = LAYOUT_SECTION.search(body)
    if match is None or match[0].count("<section") != 1:
        return body
    without = body[: match.start()] + body[match.end() :]
    block = match[0].rstrip("\n") + "\n\n"
    if HEADER_END in without:
        cut = without.index(HEADER_END) + len(HEADER_END) + 1
        return without[:cut] + "\n" + block + without[cut:].lstrip("\n")
    return block + without
