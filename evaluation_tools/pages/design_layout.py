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


def move_section_before(body: str, section_id: str, before_id: str) -> str:
    """Move ``<section id="section_id">`` so that it comes just before ``<section id="before_id">``.

    So that the sections of a page made from a template come in the same order as the pages made
    in RayCrafter: the run's section on how Zemax was run goes before the reproduction. A page
    without either section, or with a section that holds nested sections, is unchanged.
    """
    pattern = re.compile(rf'<section id="{re.escape(section_id)}"[^>]*>.*?</section>\n*', re.S)
    match = pattern.search(body)
    if match is None or match[0].count("<section") != 1:
        return body
    without = body[: match.start()] + body[match.end() :]
    anchor = f'<section id="{before_id}"'
    if without.count(anchor) != 1:
        return body
    cut = without.index(anchor)
    return without[:cut] + match[0].rstrip("\n") + "\n\n" + without[cut:]
