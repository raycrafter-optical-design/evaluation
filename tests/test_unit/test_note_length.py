"""No row note, box paragraph, lede or caption on a page may run on (evaluation_tools/note_length.py).

Rob, 2026-12-05: text had built up that nobody could take in. A visible block is at most
``MAX_VISIBLE_CHARACTERS`` long; derivations, secondary numbers and method detail go behind
``<!--more-->`` (or ``DETAIL_MARK`` in a row note) and show collapsed under "More detail".
"""

from pathlib import Path

import pytest

from evaluation_tools.designs import DESIGN_KINDS, REPO_ROOT, design_folders
from evaluation_tools.note_length import MAX_VISIBLE_CHARACTERS, long_blocks, visible_blocks
from evaluation_tools.pages.concise import expand_more
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    detail_html,
    detail_of,
    join_notes,
    summary_of,
    with_detail,
)

# Blocks that may be longer than the limit, as (page path relative to the repository, the start of
# the block): each with the reason. There are none; add one only for text that cannot be cut.
EXCEPTIONS: dict[tuple[str, str], str] = {}

PAGES = [
    folder / "HTML_summary" / "index.html"
    for kind in DESIGN_KINDS
    for folder in design_folders(kind, REPO_ROOT)
    if (folder / "HTML_summary" / "index.html").exists()
] + [
    REPO_ROOT / "index.html",
    REPO_ROOT / "upstream" / "index.html",
    *(REPO_ROOT / "designs" / kind / "index.html" for kind in (*DESIGN_KINDS, "blackbox")),
]


def test_text_inside_details_does_not_count():
    page = "<p>short</p><details><summary>More detail</summary><p>" + "x" * 900 + "</p></details>"

    assert long_blocks(page) == []
    assert [text for _, text in visible_blocks(page)] == ["short"]


def test_a_long_paragraph_a_long_row_note_and_a_long_cell_are_found():
    long_text = "word " * 100
    page = (
        f"<p>{long_text}</p>"
        f'<table><tr><td><a href="#x">label</a><span class="src">{long_text}</span></td>'
        f"<td>{long_text}</td></tr></table>"
    )

    kinds = sorted(kind for kind, _ in long_blocks(page))

    assert kinds == ["note", "p", "td"]


def test_a_row_notes_text_is_not_counted_again_for_its_cell():
    page = '<table><tr><td>label<span class="src">' + "word " * 60 + "</span></td></tr></table>"

    assert long_blocks(page, limit=400) == []
    assert [kind for kind, _ in visible_blocks(page)] == ["note", "td"]


def test_a_note_keeps_its_summary_and_its_detail_apart():
    note = with_detail("The result.", "How it was got.")

    assert summary_of(note) == "The result."
    assert detail_of(note) == "How it was got."
    assert "How it was got." in detail_html(note)
    assert detail_html("No detail.") == ""


def test_joining_notes_joins_summaries_and_details_separately():
    joined = join_notes(
        f"First.{DETAIL_MARK}first detail", "", "Second", f"{DETAIL_MARK}second detail"
    )

    assert summary_of(joined) == "First. Second"
    assert detail_of(joined) == "first detail second detail"


def test_the_more_marker_splits_a_paragraph_and_a_list_item():
    page = "<p>Short<!--more-->Long <b>detail</b>.</p><ul><li>Item<!--more-->more</li></ul>"

    expanded = expand_more(page)

    assert '<p>Short</p><details class="more"><summary>More detail</summary>Long' in expanded
    assert '<li>Item<details class="more"><summary>More detail</summary>more</details></li>' in (
        expanded
    )
    assert "<!--more-->" not in expanded


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(Path(page).relative_to(REPO_ROOT)))
def test_no_visible_block_of_a_page_is_too_long(page):
    relative = str(page.relative_to(REPO_ROOT))
    too_long = [
        f"{kind} ({len(text)} characters): {text[:90]}..."
        for kind, text in long_blocks(page.read_text(encoding="utf-8"))
        if not any(relative == path and text.startswith(start) for path, start in EXCEPTIONS)
    ]

    assert not too_long, (
        f"Text over {MAX_VISIBLE_CHARACTERS} characters is visible on {relative}. Say what is "
        "compared, the result and the cause in a few short sentences, and put the rest behind "
        "<!--more--> (a design's prose) or DETAIL_MARK (a row note):\n" + "\n".join(too_long)
    )
