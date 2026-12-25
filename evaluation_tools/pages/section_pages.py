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
    count_parts,
    glance_row_html,
    group_key,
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
        "Testing the accuracy with which Optiland and RayCrafter can load Zemax files and "
        "replicate its output."
    ),
    FROM_RAYCRAFTER: (
        "Do RayCrafter optical designs give the same results when exported to Zemax?"
    ),
    BLACKBOX_KIND: (
        "Zemax can render vendors' lens prescriptions using encrypted \u201cblack boxes\u201d. "
        "RayCrafter cannot import these, but it is possible to build surrogates of them via Zemax "
        "that will import into RayCrafter. This page validates these so-called "
        "\u201cwhite boxes\u201d."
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
        waiting = sum(1 for entry in members if is_waiting(entry))
        suffix = f"; {waiting} awaiting a Zemax run" if waiting else ""
        return f"Made in Zemax; RayCrafter and Optiland run against it{suffix}."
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


# Opens and closes the groups of the made-in-RayCrafter page (``raycrafter_body``): the "Open all"
# and "Close all" buttons (hidden without the script, as they would do nothing), and the group a
# link points into (a group in the jump list, or a design's row), on load and on later clicks.
GROUPS_SCRIPT = """  <script>
  (function () {
    var groups = Array.prototype.slice.call(document.querySelectorAll("details.design-group"));
    Array.prototype.slice.call(document.querySelectorAll("[data-groups]")).forEach(function (button) {
      button.hidden = false;
      button.addEventListener("click", function () {
        var open = button.getAttribute("data-groups") === "open";
        groups.forEach(function (group) { group.open = open; });
      });
    });
    function openTarget() {
      var target = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
      for (var node = target; node; node = node.parentElement) {
        if (node.tagName === "DETAILS") { node.open = true; }
      }
      if (target) { target.scrollIntoView({block: target.tagName === "TR" ? "center" : "start"}); }
    }
    window.addEventListener("hashchange", openTarget);
    openTarget();
  })();
  </script>"""


def group_anchor(key: str | None) -> str:
    """The ``id`` of a group's drill-down on the made-in-RayCrafter page; "Other" for no group."""
    return f"group-{key or 'other'}"


def design_anchor(entry: dict) -> str:
    """The ``id`` of a design's row on its section page: a link to it opens the row's group."""
    return f"design-{entry['dir_name']}"


def group_counts_html(group: list[dict]) -> str:
    """A group's counts in its drill-down's summary: its number of designs (and how many await a
    Zemax run), then RayCrafter's rows summed over it, with the Fails' Failure / Discrepancy
    split (``sum_counts``, ``landing.count_parts``)."""
    waiting = sum(1 for entry in group if is_waiting(entry))
    noun = "design" if len(group) == 1 else "designs"
    designs = f"{len(group)} {noun}" + (f", {waiting} awaiting a Zemax run" if waiting else "")
    parts = [f'<span class="group-n">{designs}</span>']
    if waiting < len(group):
        parts.append(
            f'<span class="rows-line">{count_parts(sum_counts(group, "raycrafter_counts"))}</span>'
        )
    return "".join(parts)


def group_html(key: str | None, title: str, group: list[dict], records: list[dict]) -> str:
    """One group of designs made in RayCrafter as a drill-down: its title and counts as the
    summary, its rows in a table under it; open by default where the group has a Fail."""
    has_fail = sum_counts(group, "raycrafter_counts")["fail"] > 0
    rows = [
        row.replace(f'href="designs/{FROM_RAYCRAFTER}/', 'href="')
        for row in (
            glance_row_html(entry, records, depth=2, anchor=design_anchor(entry)) for entry in group
        )
    ]
    return (
        f'<details class="drilldown design-group" id="{group_anchor(key)}"'
        f"{' open' if has_fail else ''}>\n"
        f"  <summary><b>{html.escape(title)}</b>{group_counts_html(group)}</summary>\n"
        f"{table_html(rows)}\n</details>"
    )


def group_controls_html(groups: list[tuple[str | None, str, list[dict]]]) -> str:
    """The top of the made-in-RayCrafter table: a jump list of the groups (a group with a Fail
    marked by its count) and the "Open all" / "Close all" buttons."""
    links = []
    for key, title, group in groups:
        fails = sum_counts(group, "raycrafter_counts")["fail"]
        mark = f' <span class="count bad">{fails} fail</span>' if fails else ""
        links.append(f'<li><a href="#{group_anchor(key)}">{html.escape(title)}</a>{mark}</li>')
    return (
        '<nav class="group-jump" aria-label="Groups of designs">\n'
        '  <div class="group-buttons">'
        '<button type="button" data-groups="open" hidden>Open all</button>'
        '<button type="button" data-groups="close" hidden>Close all</button>'
        "<span>Groups with a Fail start open.</span></div>\n"
        f"  <ul>{''.join(links)}</ul>\n</nav>"
    )


def raycrafter_body(entries: list[dict], records: list[dict] | None = None) -> str:
    """The designs made in RayCrafter, a drill-down for each group of ``RAYCRAFTER_GROUPS`` (and
    "Other"), under a jump list of the groups and "Open all" / "Close all" buttons
    (``group_controls_html``). ``records``: as ``build_section_pages`` takes them."""
    records = records or []
    members = section_entries(entries, FROM_RAYCRAFTER)
    groups = []
    for key, title in [*RAYCRAFTER_GROUPS.items(), (None, "Other")]:
        group = [entry for entry in members if group_key(entry) == key]
        if group:
            groups.append((key, title, group))
    if not groups:
        return EMPTY_SECTION
    drilldowns = "\n".join(group_html(key, title, group, records) for key, title, group in groups)
    return (
        section_summary_html(FROM_RAYCRAFTER, members, records)
        + f'<section id="designs">\n{group_controls_html(groups)}\n{drilldowns}\n'
        + f"{GROUPS_SCRIPT}\n</section>"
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
