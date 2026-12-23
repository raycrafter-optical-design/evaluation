"""The "Not working on this page" box at the top of a design's page, grouped by problem (#225).

One item for each problem (each cause, ``failure_causes.cause_record``): its one name, linked;
how many rows it fails, in words ("1 problem → 3 Fails"), and those rows on one line, each
linked to its place on the page; then what is wrong in plain words, from the design's own
``not_working`` entry for that cause (its ``cause``, and the visible part of its ``detail``).
A Fail with no cause stays an item of its own, as before. An entry of ``not_working`` that
explains no row now shown (written before rows were named, or about a row that is not compared)
is listed after them, as the old box "What we know about them" listed it.

The rows come from the verdicts, so the box cannot disagree with the tables. Partial rows are
named under their cause where the cause also fails a row, or where the design's page records
it; they are never listed on their own.

An entry may also name a field of Zemax's own run, ``"zemax_field": "own_fields/field_+1_deg"``
(a folder of ``Zemax_reference_output/``): the item then quotes Zemax's RMS wavefront (from its
Zernike listing, integrated over the rays) and RMS spot there, read from the files, so that a
reader can see why a tool declines a diffraction calculation there.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from evaluation_tools import problem_names
from evaluation_tools.failure_causes import NONE, Cause, cause_record, recorded_causes
from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.pages.concise import more_html, split_more
from evaluation_tools.pages.row_links import link_label
from evaluation_tools.pages.rows import linked, summary_of
from evaluation_tools.pages.upstream_links import upstream_links_html
from evaluation_tools.pages.why_differ import cause_name_html, plural, spawn_phrase

AGAINST_OUR_RUN = "Every Fail of the tables below, against our own Zemax run, grouped by problem."
DESIGN_PAGE_DEPTH = 4  # designs/<kind>/<name>/HTML_summary/index.html
# The diffraction limit by Maréchal's criterion: a Strehl ratio of 0.8 is an RMS wavefront of
# about 0.07 waves. Quoted beside Zemax's own RMS wavefront where a tool declines diffraction.
MARECHAL_WAVES = 0.07
# Issue references, for a bracket that cites nothing else
REFERENCES = re.compile(
    r"(?:(?:issue|problem) \d+|(?:raycrafter|evaluation) #\d+|optiland#\d+)[,;]?\s*"
)


def check_entries(design: dict) -> None:
    """Raise ValueError, naming the design, if a ``not_working`` entry has no ``what`` or no
    ``cause``."""
    for number, item in enumerate(design.get("not_working", []), start=1):
        missing = [key for key in ("what", "cause") if not item.get(key)]
        if missing:
            raise ValueError(
                f"{design.get('name', '?')}: not_working item {number} in design.json has no "
                f"{' or '.join(missing)}"
            )


def zemax_numbers_html(design_dir: Path | None, folder: str) -> str:
    """Zemax's own RMS wavefront and RMS spot in one field folder of its run, as a sentence;
    "" where the files are not there."""
    if design_dir is None or not folder:
        return ""
    where = zemax_reference.reference_folder(design_dir) / folder
    zernike, spot = where / "zernike_standard.txt", where / "spot.txt"
    if not (zernike.exists() and spot.exists()):
        return ""
    wavefront_waves = zemax_reference.zernike_rms_waves(zernike)  # integrated over the rays
    if wavefront_waves is None:
        return ""
    spot_um = zemax_reference.spot_rms_mm(spot) * 1000
    field = folder.rsplit("field_", 1)[-1].replace("_deg", " degree").lstrip("+")
    return (
        f" Zemax's own run at {html.escape(field)}: RMS wavefront {wavefront_waves:.1f} waves "
        f"(diffraction-limited is below {MARECHAL_WAVES:g} waves), RMS spot {spot_um:.1f} µm."
    )


def entry_matches(item: dict, cause: Cause) -> bool:
    """Whether a ``not_working`` entry is the record of this cause."""
    reference = item.get("ref") or (f"problem {item['issue']}" if item.get("issue") else "")
    if reference and cause.issue:
        return problem_names.canonical(reference) == cause.issue
    return bool(item.get("name")) and item.get("name") == cause.name and not cause.issue


def without_own_reference(text: str, cause: Cause) -> str:
    """A cause's text without a closing bracket that only cites the cause's own issue, which the
    item's name already gives ("... wrong (issue 3)." -> "... wrong.")."""
    if not cause.issue:
        return text
    number = cause.issue.split()[-1].lstrip("#")
    match = re.search(r"\s*\(([^()]*)\)\.?\s*$", text)
    if not match:
        return text
    inside = re.sub(r"<[^>]+>", "", match.group(1))
    only_references = not REFERENCES.sub("", inside).strip(" ,;")
    if only_references and re.search(rf"(?:#|issue |problem ){number}\b", inside):
        return text[: match.start()] + "."
    return text


def short_label(label: str) -> str:
    """A row's title up to its first comma ("Strehl ratio, FFTPSF as it comes" -> "Strehl
    ratio"), for the one line of rows."""
    return label.split(",", 1)[0]


def rows_line_html(rows: list[tuple[str, str, dict]]) -> str:
    """The rows of a problem on one line: "Optiland: OPD of every ray, Strehl ratio (2 rows),
    ...", each linked to its row on the page (the first of rows with the same short title), its
    full title and what is wrong in the link's tooltip; a Partial is marked "(partial)"."""
    by_tool: dict[str, list[tuple[str, str, dict]]] = {}
    for tool, link_tool, row in rows:
        by_tool.setdefault(tool, []).append((tool, link_tool, row))
    parts = []
    for tool, mine in by_tool.items():
        grouped: dict[tuple[str, str], list[dict]] = {}
        for _tool, link_tool, row in mine:
            key = (short_label(row["label"]), row["result"])
            grouped.setdefault(key, []).append(row | {"link_tool": link_tool})
        links = []
        for (short, result), same in grouped.items():
            first = same[0]
            text = html.escape(short) + (f" ({len(same)} rows)" if len(same) > 1 else "")
            text += " (partial)" if result == "partial" else ""
            link = link_label(text, first["label"], first["link_tool"])
            tip = "; ".join(f"{r['label']}: {r.get('what', '')}" for r in same)
            links.append(link.replace("<a ", f'<a title="{html.escape(tip)}" ', 1))
        parts.append(f"{tool}: {', '.join(links)}")
    return "; ".join(parts)


def entry_text_html(item: dict, cause: Cause, design_dir: Path | None) -> str:
    """What is wrong, in plain words: the entry's cause (less its own issue, which the name
    gives), the visible part of its detail, Zemax's own numbers where it names a field, and the
    rest of the detail collapsed."""
    shown, hidden = split_more(item.get("detail", ""))
    text = without_own_reference(item["cause"], cause)
    text = text[:1].upper() + text[1:]  # a cause may be written mid-sentence ("not located; ...")
    numbers = zemax_numbers_html(design_dir, item.get("zemax_field", ""))
    return f'<div class="why">{text} {shown}{numbers}</div>{more_html(hidden)}'


def problem_item_html(
    cause: Cause, rows: list[tuple[str, str, dict]], items: list[dict], design_dir: Path | None
) -> str:
    """One problem's item: its name and kind, "1 problem → N Fails" and its rows, then what is
    wrong (its ``not_working`` entries; else the first row's note)."""
    fails = sum(row["result"] == "fail" for _t, _l, row in rows)
    partials = len(rows) - fails
    name = cause_name_html(cause.name, cause.issue, DESIGN_PAGE_DEPTH)
    kind = f' <span class="kind">{html.escape(cause.kind)}</span>' if cause.kind else ""
    spawn_class = "spawn" if fails else "spawn partial"
    if items:
        why = "".join(entry_text_html(item, cause, design_dir) for item in items)
    else:
        note = summary_of(rows[0][2].get("note", ""))
        note = note[:1].upper() + note[1:]  # a note may start mid-sentence ("a black box ...")
        why = f'<div class="why">{linked(note)}</div>' if note else ""
    return (
        f'<li class="problem"><div><b>{name}</b>{kind}</div>'
        f'<div><span class="{spawn_class}">{spawn_phrase(1, fails, partials)}</span>: '
        f"{rows_line_html(rows)}</div>{why}</li>"
    )


def loose_item_html(tool: str, link_tool: str, row: dict) -> str:
    """A Fail with no cause recorded: an item of its own, as the box always listed it."""
    return (
        f"<li>{tool}: {link_label(html.escape(row['label']), row['label'], link_tool)}, "
        f"{html.escape(row.get('what', ''))}</li>"
    )


def known_item_html(item: dict, design_dir: Path | None = None) -> str:
    """An entry of ``not_working`` that explains no row shown: what, detail and cause, and
    Zemax's own numbers where it names a field (a field not comparable, for instance)."""
    shown, hidden = split_more(item.get("detail", ""))
    issue = item.get("issue")
    numbers = zemax_numbers_html(design_dir, item.get("zemax_field", ""))
    return (
        f"<li><b>{item['what']}</b> {shown} <i>Cause: {item['cause']}</i>{numbers} "
        f"{upstream_links_html(issue) if issue else ''}{more_html(hidden)}</li>"
    )


def group_rows(
    design: dict, rows_by_tool: dict[str, list[dict]], link_tools: dict[str, str] | None = None
) -> tuple[list[tuple[Cause, list[tuple[str, str, dict]]]], list[tuple[str, str, dict]]]:
    """The partial and fail rows grouped by cause, the causes in the order their first row is
    met (tools in the order given), then the most Fails first; and the Fails with no cause.

    Parameters
    ----------
    design : dict
        The design's ``design.json``.
    rows_by_tool : dict
        ``{tool's name on the page: rows}``, each row ``label``, ``result``, ``what`` and
        ``note``.
    link_tools : dict, optional
        The ``tool`` that ``row_links.link_label`` is given for each tool (default its name in
        lower case).
    """
    recorded = recorded_causes(design)
    groups: dict[Cause, list[tuple[str, str, dict]]] = {}
    loose: list[tuple[str, str, dict]] = []
    for tool, rows in rows_by_tool.items():
        link_tool = (link_tools or {}).get(tool, tool.lower())
        lookup = "raycrafter" if tool == "RayCrafter" else "optiland"
        for row in rows:
            if row["result"] not in ("fail", "partial"):
                continue
            cause = cause_record(row, lookup, recorded)
            if cause.key == NONE:
                if row["result"] == "fail":
                    loose.append((tool, link_tool, row))
                continue
            groups.setdefault(cause, []).append((tool, link_tool, row))
    order = list(groups)
    ranked = sorted(
        groups.items(),
        key=lambda item: (
            -sum(row["result"] == "fail" for _t, _l, row in item[1]),
            order.index(item[0]),
        ),
    )
    return ranked, loose


def box_html(
    design: dict,
    rows_by_tool: dict[str, list[dict]],
    footnote: str = AGAINST_OUR_RUN,
    design_dir: Path | None = None,
    link_tools: dict[str, str] | None = None,
    findings: str = "",
) -> str:
    """The box at the top of a design's page (see the module docstring); "" if nothing is
    wrong and nothing is written.

    Parameters
    ----------
    design : dict
        The design's ``design.json``.
    rows_by_tool : dict
        ``{tool's name on the page: its partial and fail rows}`` (``label``, ``result``,
        ``what``, ``note``), in the order the page shows the tools.
    footnote : str
        What the rows are.
    design_dir : pathlib.Path, optional
        The design's folder, for Zemax's own numbers (``zemax_field``).
    link_tools : dict, optional
        As ``group_rows`` takes it.
    findings : str
        HTML put after the list (a design made in RayCrafter's ``findings``).

    Raises
    ------
    ValueError
        If a ``not_working`` entry has no ``what`` or no ``cause``.
    """
    check_entries(design)
    entries = design.get("not_working", [])
    groups, loose = group_rows(design, rows_by_tool, link_tools)
    used: set[int] = set()
    items = []
    fails = 0
    shown_problems = 0
    for cause, rows in groups:
        matched = [i for i, item in enumerate(entries) if entry_matches(item, cause)]
        has_fail = any(row["result"] == "fail" for _t, _l, row in rows)
        if not has_fail and not matched:
            continue  # a Partial with a cause from its note only: on the table and failures page
        used.update(matched)
        fails += sum(row["result"] == "fail" for _t, _l, row in rows)
        shown_problems += has_fail
        items.append(problem_item_html(cause, rows, [entries[i] for i in matched], design_dir))
    items += [loose_item_html(*row) for row in loose]
    fails += len(loose)
    known = [known_item_html(item, design_dir) for i, item in enumerate(entries) if i not in used]
    if not items and not known and not findings:
        return ""
    if fails or not rows_by_tool:  # no rows at all (no Zemax run): what is written is the list
        heading = "Not working on this page"
        summary = f"{spawn_phrase(shown_problems, fails - len(loose))}" if shown_problems else ""
        if loose:
            summary += ("; " if summary else "") + f"{plural(len(loose), 'Fail')} with no cause"
        callout = "callout"
    else:
        heading, summary, callout = "What does not match on this page", "", "callout warn"
    lead = f'<p class="spawn-summary"><b>{summary}</b></p>' if summary else ""
    known_html = (
        f'<p class="src">Also known:</p><ul>{"".join(known)}</ul>' if known and items else ""
    )
    listed = f"<ul>{''.join(items)}</ul>" if items else f"<ul>{''.join(known)}</ul>"
    note = f'<p class="src">{footnote}</p>' if fails else ""
    return (
        '<section id="not-working" style="padding-block:1.4rem .4rem;border-bottom:0">'
        f'<div class="{callout}"><strong class="h">{heading}</strong>{lead}'
        f"{listed}{known_html}{findings}{note}</div></section>\n\n"
    )
