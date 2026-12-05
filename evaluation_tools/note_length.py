"""Finds text blocks on a page that are too long to take in.

A page is for reading, so a row note, a box paragraph or a caption is held to a length limit
(``MAX_VISIBLE_CHARACTERS``). Text inside ``<details>`` does not count: that is where method
detail, derivations and secondary numbers go, collapsed. ``tests/test_unit/test_note_length.py``
runs this over every committed page so that accreted text cannot build up again.
"""

from __future__ import annotations

import re
from html import unescape
from html.parser import HTMLParser

MAX_VISIBLE_CHARACTERS = 400

# Elements whose text is one block to read. A row note is a ``span`` of class ``src``.
_BLOCK_TAGS = {
    "p",
    "li",
    "td",
    "th",
    "figcaption",
    "dd",
    "dt",
    "summary",
    "blockquote",
    "div",
    "section",
    "h1",
    "h2",
    "h3",
    "h4",
}
# Never visible prose: collapsed detail, code, drawings and scripts.
_SKIPPED_TAGS = {"details", "script", "style", "svg", "pre", "code", "noscript"}
_VOID_TAGS = {"br", "img", "hr", "meta", "link", "input", "col", "wbr"}


class _BlockCollector(HTMLParser):
    """Collects the visible text of each block element, outside ``<details>``."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[str, str]] = []
        self._stack: list[dict] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs) -> None:
        if tag in _VOID_TAGS:
            return
        attributes = dict(attrs)
        is_note = tag == "span" and "src" in (attributes.get("class") or "").split()
        entry = {
            "tag": tag,
            "text": [],
            "block": tag in _BLOCK_TAGS or is_note,
            "label": "note" if is_note else tag,
            "skip": tag in _SKIPPED_TAGS and tag != "code",
        }
        if tag in _SKIPPED_TAGS and tag != "code":
            self._skip_depth += 1
        self._stack.append(entry)

    def handle_endtag(self, tag) -> None:
        if tag in _VOID_TAGS or not any(item["tag"] == tag for item in self._stack):
            return
        while self._stack:
            entry = self._stack.pop()
            if entry["skip"]:
                self._skip_depth -= 1
            elif entry["block"]:
                text = re.sub(r"\s+", " ", unescape("".join(entry["text"]))).strip()
                if text:
                    self.blocks.append((entry["label"], text))
            if entry["tag"] == tag:
                break

    def handle_data(self, data) -> None:
        if self._skip_depth:
            return
        # Text counts once, towards the innermost block (a note's text is not also its cell's).
        for entry in reversed(self._stack):
            if entry["block"]:
                entry["text"].append(data)
                return


def visible_blocks(page_html: str) -> list[tuple[str, str]]:
    """Return ``(kind, text)`` for each visible block of a page, outside ``<details>``.

    Parameters
    ----------
    page_html : str
        The page's HTML.

    Returns
    -------
    list of tuple
        ``kind`` is the tag name, or ``"note"`` for a row note.
    """
    collector = _BlockCollector()
    collector.feed(page_html)
    collector.close()
    return collector.blocks


def long_blocks(page_html: str, limit: int = MAX_VISIBLE_CHARACTERS) -> list[tuple[str, str]]:
    """Return the visible blocks of a page that are longer than ``limit`` characters."""
    return [(kind, text) for kind, text in visible_blocks(page_html) if len(text) > limit]
