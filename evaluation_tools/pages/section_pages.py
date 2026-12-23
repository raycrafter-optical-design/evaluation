"""The three section pages (made in Zemax, made in RayCrafter, black boxes) and the landing tiles.

Each section page is ``designs/<kind>/index.html`` and holds that kind's part of the table of
designs: the same rows and count chips as the landing page used to show, from ``pages/landing.py``.
The black-box page has a sub-section for each black box, with that box's designs under it. A
design says which box it belongs to in its ``design.json`` (``"black_box": "<name>"``); without
that, a design is its own box, named after its folder (``designs/blackbox/<lens>/``).
"""

from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

from evaluation_tools.designs import BLACKBOX, FROM_RAYCRAFTER, FROM_ZEMAX
from evaluation_tools.pages import failures_page, site_frame, why_differ
from evaluation_tools.pages.landing import (
    BENCHES_GROUP,
    BENCHES_HEADING,
    RAYCRAFTER_GROUPS,
    glance_row_html,
    group_key,
    group_row_html,
    is_waiting,
    records_of,
    section_kind,
    summary_html,
    with_tiers,
)
from evaluation_tools.pages.output import write_page

BLACKBOX_KIND = BLACKBOX  # the black-box kind's folder name

SECTION_TITLES = {
    FROM_ZEMAX: "From Zemax",
    FROM_RAYCRAFTER: "From RayCrafter",
    BLACKBOX_KIND: "Black boxes",
}

SECTION_LEDES = {
    FROM_ZEMAX: (
        "Designs made in Zemax. Can Optiland, and RayCrafter where it can load the file, read the "
        "Zemax file and give what Zemax gives? Each count is of the rows of that tool's "
        "comparison, as on the design's page."
    ),
    FROM_RAYCRAFTER: (
        "Designs made in RayCrafter, grouped by what each tests. Does the Zemax file RayCrafter "
        "exports give, in Zemax, what RayCrafter says it should? A design Zemax has not been run "
        "on has no page yet."
    ),
    BLACKBOX_KIND: (
        "A vendor's black-box lens, which only Zemax can trace, compared through a surrogate "
        "fitted to rays through it. RayCrafter builds each design from its surrogate parts. "
        "Optiland cannot read a vendor's Zemax black box (no program other than Zemax can), so it "
        "is not compared. One sub-section for each black box, with its designs under it."
    ),
}

NO_BLACK_BOXES = (
    '<section id="none-yet"><p>No black box has been tested yet. When one is, it gets a '
    "sub-section here, with each of its designs under it.</p></section>"
)

EMPTY_SECTION = "<p>No designs yet.</p>"


def section_entries(entries: list[dict], kind: str) -> list[dict]:
    """The entries listed in one section, in the order they were built (``landing.section_kind``)."""
    return [entry for entry in entries if section_kind(entry) == kind]


# The verdict rows behind each key of counts in an entry (``comparison.verdicts``)
ROWS_OF_COUNTS = {"counts": "rows", "raycrafter_counts": "raycrafter_rows"}


def sum_counts(entries: list[dict], key: str) -> dict[str, int]:
    """The match, partial, fail, Zemax unsure and can-be-improved rows summed over the entries
    that have ``key`` counts (``comparison.tally_counts``), and the severity of their Fails
    (``landing.with_tiers``)."""
    summed = {
        status: sum(entry[key].get(status, 0) for entry in entries if key in entry)
        for status in (
            "match",
            "partial",
            "fail",
            "unsure",
            "improvable",
            "definition",
            "another view",
        )
    }
    rows = [row for entry in entries if key in entry for row in entry.get(ROWS_OF_COUNTS[key], [])]
    return with_tiers(summed, rows)


def black_box_name(entry: dict) -> str:
    """The black box a design belongs to: ``black_box`` in its design.json, else its folder name.
    The benches made in RayCrafter with a vendor's black box are one sub-section of their own."""
    if entry["design"].get("group") == BENCHES_GROUP:
        return BENCHES_HEADING
    return entry["design"].get("black_box") or entry["dir_name"]


def tile_counts(kind: str, entries: list[dict]) -> list[tuple[str, dict[str, int]]]:
    """The (tool, summed counts) lines of one kind's tile."""
    if kind == FROM_ZEMAX:
        lines = []
        if any("raycrafter_counts" in entry for entry in entries):
            lines.append(("RayCrafter", sum_counts(entries, "raycrafter_counts")))
        return lines + [("Optiland", sum_counts(entries, "counts"))]
    if kind == FROM_RAYCRAFTER:
        return [("RayCrafter", sum_counts(entries, "raycrafter_counts"))] if entries else []
    if not entries:
        return []
    # Optiland is not compared on a black box: it cannot read one (evaluation #225, WP3f)
    return (
        [("RayCrafter", sum_counts(entries, "raycrafter_counts"))]
        if any("raycrafter_counts" in entry for entry in entries)
        else []
    )


def tile_note(kind: str, members: list[dict]) -> str:
    """The one line under the number of designs in a tile."""
    if kind == FROM_ZEMAX:
        return "Made in Zemax; RayCrafter and Optiland run against it."
    if kind == FROM_RAYCRAFTER:
        waiting = sum(1 for entry in members if "raycrafter_counts" not in entry)
        suffix = f"; {waiting} awaiting a Zemax run" if waiting else ""
        return f"Made in RayCrafter, exported and run in Zemax{suffix}."
    if not members:
        return "None yet."
    boxes = len({black_box_name(entry) for entry in members} - {BENCHES_HEADING})
    benches = sum(1 for entry in members if entry["design"].get("group") == BENCHES_GROUP)
    waiting = sum(1 for entry in members if is_waiting(entry))
    suffix = f"; {waiting} awaiting a Zemax run" if waiting else ""
    plural = "es" if boxes != 1 else ""
    bench_note = (
        f", and {benches} bench{'es' if benches != 1 else ''} made in RayCrafter" if benches else ""
    )
    return (
        f"{boxes} black box{plural}, tested through a surrogate in RayCrafter{bench_note}{suffix}."
    )


def tool_records(members: list[dict], records: list[dict]) -> dict[str, list[dict]]:
    """The records (``failures_page.collect``) of a section's designs, by tool line:
    "RayCrafter", and "Optiland" (none for the black boxes, where it is not compared)."""
    lines: dict[str, list[dict]] = {"RayCrafter": [], "Optiland": []}
    for entry in members:
        for tool, mine in records_of(entry, records).items():
            lines[tool] += mine
    return lines


def summaries_html(kind: str, members: list[dict], records: list[dict]) -> str:
    """Each tool's summary of a section: its problems first, then its row counts
    (``landing.summary_html``)."""
    by_tool = tool_records(members, records)
    return "".join(
        summary_html(tool, why_differ.headline(by_tool[tool]), counts)
        for tool, counts in tile_counts(kind, members)
    )


def tile_html(
    kind: str, entries: list[dict], root_prefix: str = "", records: list[dict] | None = None
) -> str:
    """One tile of the landing page: the kind's name, its number of designs and, for each tool,
    its problems and its row counts (``records``: every record of ``failures_page.collect``)."""
    members = section_entries(entries, kind)
    noun = "design" if len(members) == 1 else "designs"
    counts = summaries_html(kind, members, records or [])
    return (
        f'<a class="tile" href="{root_prefix}designs/{kind}/index.html">'
        f"<h2>{html.escape(SECTION_TITLES[kind])}</h2>"
        f'<span class="n">{len(members)} <small>{noun}</small></span>'
        f"<p>{tile_note(kind, members)}</p>{counts}</a>"
    )


def table_html(rows: list[str]) -> str:
    """A table of design rows (and group heading rows), as the landing page's was."""
    return (
        '<div class="scroll"><table class="glance">\n'
        "  <thead><tr><th>Design</th><th>Against Zemax</th></tr></thead>\n  <tbody>\n"
        + "\n".join(rows)
        + "\n  </tbody></table></div>"
    )


def rows_from_section_page(entries: list[dict], kind: str, records: list[dict]) -> list[str]:
    """Design rows whose links are relative to ``designs/<kind>/index.html``."""
    return [
        row.replace(f'href="designs/{kind}/', 'href="')
        for row in (glance_row_html(entry, records, depth=2) for entry in entries)
    ]


def section_summary_html(kind: str, members: list[dict], records: list[dict]) -> str:
    """The top of a section page: each tool's problems and row counts over the section."""
    if not members:
        return ""
    return (
        f'<section id="summary" class="section-summary">{summaries_html(kind, members, records)}'
        "</section>\n"
    )


def zemax_body(entries: list[dict], records: list[dict] | None = None) -> str:
    """The table of designs made in Zemax. ``records``: as ``build_section_pages`` takes them."""
    records = records or []
    members = section_entries(entries, FROM_ZEMAX)
    if not members:
        return EMPTY_SECTION
    rows = rows_from_section_page(members, FROM_ZEMAX, records)
    return (
        section_summary_html(FROM_ZEMAX, members, records)
        + f'<section id="designs">\n{table_html(rows)}\n</section>'
    )


def raycrafter_body(entries: list[dict], records: list[dict] | None = None) -> str:
    """The table of designs made in RayCrafter, under the headings of ``RAYCRAFTER_GROUPS``.
    ``records``: as ``build_section_pages`` takes them."""
    records = records or []
    members = section_entries(entries, FROM_RAYCRAFTER)
    rows: list[str] = []
    for key, title in [*RAYCRAFTER_GROUPS.items(), (None, "Other")]:
        group = [entry for entry in members if group_key(entry) == key]
        if group:
            rows.append(group_row_html(title))
            rows += rows_from_section_page(group, FROM_RAYCRAFTER, records)
    if not rows:
        return EMPTY_SECTION
    return (
        section_summary_html(FROM_RAYCRAFTER, members, records)
        + f'<section id="designs">\n{table_html(rows)}\n</section>'
    )


def blackbox_body(entries: list[dict], records: list[dict] | None = None) -> str:
    """One sub-section for each black box, each with a table of its designs. ``records``: as
    ``build_section_pages`` takes them."""
    records = records or []
    members = section_entries(entries, BLACKBOX_KIND)
    if not members:
        return NO_BLACK_BOXES
    names = sorted(
        {black_box_name(entry) for entry in members}, key=lambda n: (n == BENCHES_HEADING, n)
    )
    parts = []
    for name in names:
        designs = [entry for entry in members if black_box_name(entry) == name]
        rows = [
            row.replace(f'href="designs/{FROM_RAYCRAFTER}/', f'href="../{FROM_RAYCRAFTER}/')
            for row in rows_from_section_page(designs, BLACKBOX_KIND, records)
        ]
        anchor = re.sub(r"[^A-Za-z0-9_-]+", "-", name).strip("-")
        parts.append(
            f'<section id="box-{anchor}" class="blackbox-group">\n  <h2>{html.escape(name)}</h2>\n'
            f"{table_html(rows)}\n</section>"
        )
    return section_summary_html(BLACKBOX_KIND, members, records) + "\n\n".join(parts)


BODIES = {FROM_ZEMAX: zemax_body, FROM_RAYCRAFTER: raycrafter_body, BLACKBOX_KIND: blackbox_body}


def build_section_pages(
    entries: list[dict], root: Path, records: list[dict] | None = None
) -> list[Path]:
    """Write ``designs/<kind>/index.html`` for each kind; return the paths written.

    ``records`` are those of ``failures_page.collect`` (each partial or fail row with its cause),
    collected here if not given.
    """
    if records is None:
        records = failures_page.collect(entries, root)
    written = []
    for kind, body in BODIES.items():
        page = site_frame.render_page(
            key=kind,
            depth=2,
            title=f"{SECTION_TITLES[kind]}: Optiland and RayCrafter against Zemax",
            eyebrow="RayCrafter evaluation",
            heading=SECTION_TITLES[kind],
            lede=SECTION_LEDES[kind],
            body=body(entries, records),
            date=date.today().isoformat(),
        )
        folder = root / "designs" / kind
        folder.mkdir(parents=True, exist_ok=True)
        write_page(folder / "index.html", page)
        written.append(folder / "index.html")
    return written
