"""The "Failures by cause" page, ``failures/index.html``.

It lists every partial and fail row of the landing page's counts (the rows ``scoreboard.py``
prints) and groups them by the quantity they are of and by what they are due to
(``failure_causes.py``). Three figures show the pattern (``failures_plots.py``): bars of rows by
kind of cause, a quantity-by-kind heat map and a design-by-quantity matrix; below them each cause
has a collapsible list, a line for each row linked to its place on the design's page, under the
cause's one name (``problem_names.py``). RayCrafter is the main section; Optiland and the
black-box surrogates are tabs (``failures/tabs.js``).

No verdict is worked out here: the rows are those of the entries ``build_summary.build_entries``
returns, and the causes are those the design's page records, else what the row's note says.
"""

from __future__ import annotations

import html
from collections import Counter
from datetime import date
from pathlib import Path

from evaluation_tools import failures_plots
from evaluation_tools.failure_causes import (
    GROUPS,
    LINEAR_MAPPING,
    NONE,
    cause_record,
    quantity_of,
    recorded_causes,
)
from evaluation_tools.pages import severity, site_frame, why_differ
from evaluation_tools.pages.comparison import STATUS_CLASS, STATUS_LABEL
from evaluation_tools.pages.landing import page_link
from evaluation_tools.pages.output import write_page
from evaluation_tools.pages.row_links import page_ids, target_of


def scoreboard():
    """The ``scoreboard`` module, imported when needed: it imports ``build_summary``, which
    imports this page's builder."""
    from evaluation_tools import scoreboard as module

    return module


FIGURES = (
    ("bars", "cause_bars", "Rows by cause"),
    ("heat", "heat_map", "Quantity against cause"),
    ("matrix", "design_matrix", "Design against quantity"),
)
TALL = ' class="tall"'  # a figure with a row of the grid to itself, at its full height
LEDE = (
    "Every partial and fail row, grouped by what it is of and what it is due to. A cause is "
    "what the design's page records, or the row's note; where neither names one, the row is "
    "listed under <b>No cause recorded</b>. A cause not yet located names the issue that "
    "investigates it."
)


LINEAR_MAPPING_EXPLAINER = (
    '<div class="callout warn" id="linear-mapping">'
    '<strong class="h">Zemax\'s FFT MTF: linear pupil mapping '
    '(<a href="https://github.com/raycrafter-optical-design/evaluation/issues/141">'
    "evaluation #141</a>)</strong>"
    "<p>Zemax's FFT MTF takes a shortcut: it treats each ray's direction as changing in a "
    "straight line across the pupil. RayCrafter traces the real directions, so here it is the "
    "more exact of the two. The gap between them follows how far Zemax's shortcut is off "
    "(correlation 0.98 over 58 fields). Where forcing RayCrafter onto the shortcut brings a "
    "design within the match limit, its MTF rows are a <b>Match</b> tagged <i>Zemax "
    "shortcut</i> and are not listed here.</p>"
    "<p>The rows listed here are the designs where it does not: a rim cuts the pupil, or the "
    "worst field is a sampling artefact, so the shortcut explains only part of the gap and the "
    "row keeps its verdict.</p>"
    "</div>"
)


def difference_of(row: dict, tool: str) -> str:
    """The key number of a row: its difference from Zemax, with its unit."""
    if tool == "raycrafter" and "raycrafter_difference_text" in row:
        return row["raycrafter_difference_text"]
    return row.get("difference") or row.get("difference_text") or ""


def collect(entries: list[dict], root: Path) -> list[dict]:
    """One record for each row that does not match, of every tool.

    Parameters
    ----------
    entries : list of dict
        From ``build_summary.build_entries``.
    root : pathlib.Path
        The repository root, where the built design pages are read for each row's anchor.

    Returns
    -------
    list of dict
        ``tool``, ``design``, ``title``, ``kind`` (of design), ``label``, ``result``, ``tier``
        (a Fail's severity, ``pages/severity.py``; None for any other row), ``ratio`` (a Fail's
        difference over S, as text), ``quantity``, ``cause`` (the key of
        ``failure_causes.CAUSES``), ``issue``, ``cause_kind``, ``cause_name``, ``group`` (the
        cause's kind, or ``NONE``), ``difference`` and ``href`` (the row's place on its design's
        page).
    """
    records = []
    for entry in entries:
        scores = scoreboard().design_scores(entry)
        recorded = recorded_causes(entry["design"])
        page_path = root / page_link(entry)
        ids = page_ids(page_path.read_text(encoding="utf-8")) if page_path.exists() else []
        for tool, scored in scores["tools"].items():
            for row in scored["rows"]:
                cause = cause_record(row, tool, recorded)
                anchor = target_of(
                    row["label"], "raycrafter" if tool == "raycrafter" else "optiland", ids
                )
                records.append(
                    {
                        "tool": tool,
                        "design": entry["dir_name"],
                        "title": entry["design"]["title"],
                        "kind": entry["kind"],
                        "label": row["label"],
                        "result": row["result"],
                        "tier": severity.tier_of(row),
                        "ratio": severity.ratio_text(row) if row["result"] == "fail" else "",
                        "quantity": quantity_of(row["label"]),
                        "cause": cause.key,
                        "issue": cause.issue,
                        "cause_kind": cause.kind,
                        "cause_name": cause.name,
                        "group": cause.kind or NONE,
                        "difference": difference_of(row, tool),
                        "href": f"../{page_link(entry)}" + (f"#{anchor}" if anchor else ""),
                    }
                )
    return records


def counts_by(records: list[dict], key: str) -> dict[str, dict[str, int]]:
    """``{key value: {"fail": n, "partial": n}}`` over the records."""
    table: dict[str, Counter] = {}
    for record in records:
        table.setdefault(record[key], Counter())[record["result"]] += 1
    return {name: {"fail": c["fail"], "partial": c["partial"]} for name, c in table.items()}


def cause_quantity_counts(records: list[dict]) -> dict[str, dict[str, dict[str, int]]]:
    """``{quantity: {kind of cause: {"fail": n, "partial": n}}}`` for a table of the counts."""
    table: dict[str, dict[str, Counter]] = {}
    for record in records:
        if record["result"] == "unsure":  # listed apart, not a failure (evaluation #160)
            continue
        cell = table.setdefault(record["quantity"], {}).setdefault(record["group"], Counter())
        cell[record["result"]] += 1
    return {
        quantity: {cause: {"fail": c["fail"], "partial": c["partial"]} for cause, c in row.items()}
        for quantity, row in table.items()
    }


def row_html(record: dict, show_design: bool = True) -> str:
    """One row of a cause's list: its verdict (a Fail's as its severity, with its ratio to S),
    design, quantity and key number, as one line."""
    tier = record.get("tier")
    chip_class = severity.TIER_CLASS[tier] if tier else STATUS_CLASS[record["result"]]
    chip_text = severity.TIER_LABEL[tier] if tier else STATUS_LABEL[record["result"]]
    hover = f' title="Fail, {html.escape(record["ratio"])}"' if tier else ""
    difference = f"Δ {html.escape(record['difference'])}" if record["difference"] else ""
    return (
        f'<li><span class="chip {chip_class}"{hover}>{chip_text.lower()}</span> '
        f'<a href="{html.escape(record["href"])}">{html.escape(record["title"])}</a> '
        f'<span class="src">{html.escape(record["label"])}</span> '
        f'<span class="num">{difference}</span></li>'
    )


def cause_header_html(records: list[dict]) -> str:
    """The heading of a cause's group: its one name (with its issue, linked), its kind and its
    counts."""
    first = records[0]
    fails = sum(r["result"] == "fail" for r in records)
    partials = len(records) - fails
    name = why_differ.cause_name_html(first["cause_name"], first["issue"], depth=1)
    kind = (
        f' <span class="src">{html.escape(first["cause_kind"])}</span>'
        if first["cause_kind"]
        else ""
    )
    return (
        f"<summary><b>{name}</b>{kind} "
        f'<span class="count bad">{fails} fail</span> '
        f'<span class="count warn">{partials} partial</span></summary>'
    )


def cause_lists_html(records: list[dict]) -> str:
    """A collapsible list for each cause, by kind (``failure_causes.GROUPS``) and then by the
    rows it covers, the most first; open only for "no cause recorded" and Zemax's linear pupil
    mapping; failing rows first in each."""
    groups: dict[tuple[str, str, str], list[dict]] = {}
    for record in records:
        key = (record["group"], record["cause_name"], record["issue"])
        groups.setdefault(key, []).append(record)
    order = list(GROUPS)
    parts = []
    for (group_name, _name, _issue), group in sorted(
        groups.items(),
        key=lambda g: (
            order.index(g[0][0]),
            -sum(r["result"] == "fail" for r in g[1]),
            -len(g[1]),
            g[0][1],
        ),
    ):
        group.sort(key=lambda r: (r["result"] != "fail", r["design"], r["label"]))
        linear_mapping = any(r["cause"] == LINEAR_MAPPING for r in group)
        opened = " open" if group_name == NONE or linear_mapping else ""
        items = "\n".join(row_html(record) for record in group)
        parts.append(
            f'<details class="cause"{opened}>{cause_header_html(group)}'
            f'<ul class="rowlist">\n{items}\n</ul></details>'
        )
    return "\n".join(parts)


def unsure_html(records: list[dict]) -> str:
    """The rows where Zemax's own two methods differ by more than the scale S, so that Zemax
    cannot referee them: a list of their own, outside the failures (evaluation #160)."""
    if not records:
        return ""
    items = "\n".join(row_html(record) for record in sorted(records, key=lambda r: r["design"]))
    return (
        f'<details class="cause"><summary><b>Zemax unsure</b> '
        f'<span class="count unsure">{len(records)} rows</span></summary>'
        "<p>Zemax's own FFT and Huygens MTFs (or Strehl numbers) differ by more than S for these "
        f'rows, so neither is a reference.</p><ul class="rowlist">\n{items}\n</ul></details>'
    )


def tool_section_html(tool: str, records: list[dict], figure_names: dict[str, str]) -> str:
    """One tool's section: its three figures, then its lists by cause, then the rows where Zemax
    is unsure (counted apart, not failures)."""
    name = dict(scoreboard().TOOLS)[tool]
    unsure = [r for r in records if r["result"] == "unsure"]
    records = [r for r in records if r["result"] != "unsure"]
    fails = sum(r["result"] == "fail" for r in records)
    partials = len(records) - fails
    unexplained = sum(r["cause"] == NONE for r in records)
    split = severity.split_text(Counter(r["tier"] for r in records if r.get("tier")))
    split = f' <span class="count-tiers">({split})</span>' if split else ""
    summary = (
        f'<p class="failsummary"><span class="count bad">{fails} fail</span>{split} '
        f'<span class="count warn">{partials} partial</span>'
        f" · <b>{unexplained}</b> with no cause recorded</p>"
    )
    explainer = (
        LINEAR_MAPPING_EXPLAINER if any(r["cause"] == LINEAR_MAPPING for r in records) else ""
    )
    # The design matrix has a line for each design: a row of the grid to itself, its full height
    figures = "".join(
        f'<figure{TALL if key == "matrix" else ""}><div class="plate">'
        f'<img src="figs/{figure_names[key]}" alt="{html.escape(title)}: {name}"></div></figure>'
        for key, _function, title in FIGURES
    )
    return (
        f'<section class="toolpane" id="tool-{tool}" data-tool="{tool}">'
        f"<h2>{html.escape(name)}</h2>{summary}{explainer}"
        f'<div class="figgrid">{figures}</div>'
        f"<h3>Rows by cause</h3>\n{cause_lists_html(records)}{unsure_html(unsure)}</section>"
    )


def build_figures(records: list[dict], folder: Path) -> dict[str, dict[str, str]]:
    """Draw every figure of every tool that has rows, into ``folder``; return their file names,
    ``{tool: {figure key: file name}}``."""
    folder.mkdir(exist_ok=True)
    names: dict[str, dict[str, str]] = {}
    for tool, tool_name in scoreboard().TOOLS:
        mine = [r for r in records if r["tool"] == tool and r["result"] != "unsure"]
        if not mine:
            continue
        names[tool] = {}
        for key, function, title in FIGURES:
            file_name = f"{key}_{tool}.png"
            getattr(failures_plots, function)(
                mine, folder / file_name, f"{tool_name}: {title.lower()}"
            )
            names[tool][key] = file_name
    return names


def tile_html(records: list[dict]) -> str:
    """The landing page's tile: for each tool the page has a tab for, its problems (causes) and
    its partial and fail rows, and how many have no cause recorded (in muted ink: a gap in the
    record, not a failure of its own)."""
    lines = []
    problems = 0
    unexplained = 0
    for tool, name in scoreboard().TOOLS:
        mine = [r for r in records if r["tool"] == tool and r["result"] != "unsure"]
        if not mine:
            continue
        fails = sum(r["result"] == "fail" for r in mine)
        causes = len(why_differ.problems_of(mine))
        problems += causes
        unexplained += sum(r["cause"] == NONE for r in mine)
        lines.append(
            f'<div class="tool-summary"><span class="tool-label">{name}</span>'
            f'<div class="headline">{why_differ.plural(causes, "cause")} → '
            f'<span class="count bad">{fails} fail</span>, '
            f'<span class="count warn">{len(mine) - fails} partial</span> rows</div></div>'
        )
    if unexplained:
        lines.append(
            f'<p class="count-extra">{why_differ.plural(unexplained, "row")} with no cause '
            "recorded</p>"
        )
    return (
        '<a class="tile" href="failures/index.html"><h2>Failures by cause</h2>'
        f'<span class="n">{problems} <small>causes</small></span>'
        "<p>Every partial and fail row of each tool, grouped by what it is due to.</p>"
        + "".join(lines)
        + "</a>"
    )


def build_failures_page(entries: list[dict], root: Path) -> Path:
    """Write ``failures/index.html``, its figures and tabs script's page; return the page path."""
    records = collect(entries, root)
    folder = root / "failures"
    figure_names = build_figures(records, folder / "figs")
    tool_names = dict(scoreboard().TOOLS)
    tabs = [tool for tool in tool_names if tool in figure_names]
    bar = "".join(
        f'<button type="button" class="tab" data-tool="{tool}">{tool_names[tool]} '
        f"({sum(r['tool'] == tool and r['result'] != 'unsure' for r in records)})</button>"
        for tool in tabs
    )
    sections = "".join(
        tool_section_html(tool, [r for r in records if r["tool"] == tool], figure_names[tool])
        for tool in tabs
    )
    body = f'<div class="tabbar" role="tablist">{bar}</div>\n{sections}\n<script src="tabs.js"></script>'
    page = site_frame.render_page(
        key="failures",
        depth=1,
        title="Failures by cause",
        eyebrow="RayCrafter evaluation",
        heading="Failures by cause",
        lede=LEDE,
        body=body,
        date=date.today().isoformat(),
    )
    path = folder / "index.html"
    write_page(path, page)
    return path
