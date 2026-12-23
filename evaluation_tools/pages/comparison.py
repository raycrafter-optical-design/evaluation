"""Score a tool's numbers against Zemax's and lay the verdict table out as HTML.

A design's ``comparison.json`` lists rows. Each names Zemax's values and one or both tools'
values (as ``"file.json:key/key/index"`` references into the result files) with tolerances;
the status of each (match, partial, fail) is computed here and never typed in.
"""

from __future__ import annotations

import html
import math
import re
from collections.abc import Callable

from evaluation_tools.pages.row_links import link_label
from evaluation_tools.pages.rows import ANOTHER_VIEW, DEFINITION, NOT_COUNTED, is_improvable

STATUS_LABEL = {
    "match": "Match",
    "partial": "Partial",
    "fail": "Fail",
    "unsure": "Zemax unsure",
    DEFINITION: "Different definition",
    ANOTHER_VIEW: "Not counted",
}
STATUS_CLASS = {
    "match": "ok",
    "partial": "warn",
    "fail": "bad",
    "unsure": "unsure",
    DEFINITION: "definition",
    ANOTHER_VIEW: "definition",
}


def resolve(reference: str, documents: dict[str, dict]) -> float:
    """Look up ``"file.json:key/key/index"`` in the loaded JSON ``documents``.

    Keys are separated by ``/`` (wavelength keys such as ``1.1`` contain a dot). A key that
    parses as an integer indexes a list; negative values count from the end.
    """
    file_name, _, key_path = reference.partition(":")
    node = documents[file_name]
    for key in key_path.split("/"):
        node = node[int(key)] if isinstance(node, list) else node[key]
    return float(node)


def classify(zemax: list[float], optiland: list[float], row: dict) -> tuple[str, float]:
    """Return ``(status, worst_difference)`` for one comparison row.

    ``abs`` rows compare absolute differences against ``tol`` and ``partial_tol``. ``ratio``
    rows compare optiland/zemax, so ``tol`` is a relative tolerance around 1 and ``partial_tol``
    is the largest acceptable ratio (and its inverse).

    A value that is not a number fails (its worst difference is NaN), and so does a ratio that
    is zero, negative or infinite (its worst difference is infinite): the tool has the sign
    wrong, or gives nothing where Zemax gives something.
    """
    pairs = list(zip(zemax, optiland, strict=True))
    if not all(math.isfinite(z) and math.isfinite(o) for z, o in pairs):
        return "fail", math.nan
    if row["mode"] == "abs":
        worst = max(abs(o - z) for z, o in pairs)
        if worst <= row["tol"]:
            return "match", worst
        return ("partial" if worst <= row["partial_tol"] else "fail"), worst
    if any(z == 0 or o / z <= 0 for z, o in pairs):
        return "fail", math.inf
    worst = max(max(o / z, z / o) for z, o in pairs)
    if worst <= 1 + row["tol"]:
        return "match", worst
    return ("partial" if worst <= row["partial_tol"] else "fail"), worst


def format_number(value: float, decimals: int) -> str:
    """Format with a true minus sign, as the tables use."""
    return f"{value:.{decimals}f}".replace("-", "−")


def format_value(value: float | None, decimals: int = 3) -> str:
    """Number for the lens table: ``∞`` for None, trailing zeros trimmed."""
    if value is None:
        return "∞"
    return f"{value:.{decimals}f}".rstrip("0").rstrip(".")


def score(zemax: list[float], values: list[float], row: dict) -> tuple[str, str, str]:
    """One tool's ``(status, values as text, difference as text)`` against Zemax."""
    status, worst = classify(zemax, values, row)
    text = " / ".join(format_number(value, row["decimals"]) for value in values)
    if math.isnan(worst):
        difference = "no number"
    elif math.isinf(worst):
        difference = "sign differs"
    elif row["mode"] == "abs":
        difference = "<0.0001" if worst < 0.0001 else f"{worst:.4f}".rstrip("0").rstrip(".")
    elif worst < 1.1:
        difference = f"{(worst - 1) * 100:.2f}%"
    elif worst < 2:
        difference = f"{(worst - 1) * 100:.0f}%"
    else:
        difference = f"{worst:.0f}×" if worst >= 10 else f"about {worst:.0f}×"
    return status, text, difference


def evaluate_rows(comparison: dict, documents: dict[str, dict]) -> list[dict]:
    """Add values and a computed ``result`` to every row of ``comparison.json``.

    ``result``, ``optiland_text`` and ``difference_text`` are Optiland's. A row that also
    names RayCrafter values gets ``raycrafter_result``, ``raycrafter_text`` and
    ``raycrafter_difference_text``.
    """
    evaluated = []
    for row in comparison["rows"]:
        row = dict(row)
        if "status" in row:  # judged by eye, no numbers
            row["result"] = row["status"]
            row["zemax_text"] = row["optiland_text"] = "see below"
            row["difference_text"] = "—"
        else:
            if "zemax_path" in row:
                zemax = [resolve(p, documents) for p in row["zemax_path"]]
            else:
                zemax = row["zemax"]
            row["zemax_text"] = " / ".join(format_number(v, row["decimals"]) for v in zemax)
            optiland = [resolve(p, documents) for p in row["optiland"]]
            row["result"], row["optiland_text"], row["difference_text"] = score(
                zemax, optiland, row
            )
            if "raycrafter" in row:
                raycrafter = [resolve(p, documents) for p in row["raycrafter"]]
                (
                    row["raycrafter_result"],
                    row["raycrafter_text"],
                    row["raycrafter_difference_text"],
                ) = score(zemax, raycrafter, row)
        evaluated.append(row)
    return evaluated


def has_raycrafter(rows: list[dict]) -> bool:
    """True if any row compares RayCrafter as well as Optiland."""
    return any("raycrafter_result" in row for row in rows)


def verdict_head_html(rows: list[dict]) -> str:
    """The header row of the verdict table, to match ``verdict_rows_html``."""
    if has_raycrafter(rows):
        headings = ["Quantity", "Zemax", "Optiland", "RayCrafter"]
        numeric = {"Zemax", "Optiland", "RayCrafter"}
    else:
        headings = ["Quantity", "Zemax", "Optiland", "Difference", "Result"]
        numeric = {"Zemax", "Optiland", "Difference"}
    cells = "".join(
        f'<th class="num">{name}</th>' if name in numeric else f"<th>{name}</th>"
        for name in headings
    )
    return f"<tr>{cells}</tr>"


def _chip_html(status: str) -> str:
    return f'<span class="chip {STATUS_CLASS[status]}">{STATUS_LABEL[status]}</span>'


def _tool_cell_html(text: str, difference: str, status: str) -> str:
    """One tool's cell: its values, then how far from Zemax they are and the verdict."""
    return (
        f'<td class="num">{text}<span class="src">Δ {difference} {_chip_html(status)}</span></td>'
    )


def verdict_rows_html(rows: list[dict], both: bool | None = None) -> str:
    """The table body of the verdict table: one column for each tool where RayCrafter is
    compared too, else Optiland's values, difference and result. ``both`` says so for a part
    of a table (default: as the rows say)."""
    if both is None:
        both = has_raycrafter(rows)
    lines = []
    for row in rows:
        source = row.get("zemax_source", "")
        label = link_label(html.escape(row["label"]), row["label"])
        if source:
            label += f'<span class="src">Zemax: {html.escape(source)}</span>'
        start = f'    <tr><td>{label}</td><td class="num">{row["zemax_text"]}</td>'
        if not both:
            lines.append(
                f'{start}<td class="num">{row["optiland_text"]}</td>'
                f'<td class="num">{row["difference_text"]}</td>'
                f"<td>{_chip_html(row['result'])}</td></tr>"
            )
            continue
        optiland = _tool_cell_html(row["optiland_text"], row["difference_text"], row["result"])
        raycrafter = '<td class="num"><span class="src">not compared</span></td>'
        if "raycrafter_result" in row:
            raycrafter = _tool_cell_html(
                row["raycrafter_text"],
                row["raycrafter_difference_text"],
                row["raycrafter_result"],
            )
        lines.append(f"{start}{optiland}{raycrafter}</tr>")
    return "\n".join(lines)


def tally_counts(rows: list[dict], key: str = "result") -> dict[str, int]:
    """Number of rows with each status, of those that have ``key`` ("result" for Optiland,
    "raycrafter_result" for RayCrafter).

    ``match``, ``partial`` and ``fail`` count the rows as the landing page shows them; ``unsure``
    counts the rows where Zemax's own two methods differ by more than S (Zemax cannot referee),
    separately, and so does ``definition`` for the rows whose quantity the tool defines
    differently (``pages/definitions.py``); ``improvable`` counts the rows flagged "can be
    improved" (any status but those two: ``rows.is_improvable``), and so overlaps the others
    (evaluation #160).
    """
    counts = {
        "match": 0,
        "partial": 0,
        "fail": 0,
        "unsure": 0,
        "improvable": 0,
        DEFINITION: 0,
        ANOTHER_VIEW: 0,
    }
    for row in rows:
        if key in row:
            counts[row[key]] += 1
            # The tables of comparison.json have no precision beyond their match limit: a
            # row there is improvable exactly where it is not a match.
            view = row if key == "result" else {"result": row[key]}
            counts["improvable"] += is_improvable(view)
    return counts


# What else a verdict keeps of its row, for the "Failures by cause" page (``pages/failures_page.py``).
VERDICT_EXTRAS = (
    "difference",
    "tolerance",
    "note",
    "delta",
    "route_b",
    "route",
    "flag",
    "fail_limit",
    "fail_ratio",
)


def verdicts(rows: list[dict], key: str = "result") -> list[dict]:
    """The label and status of each row that has ``key``, as counted by ``tally_counts``.

    Kept in each design's landing-page entry (``rows`` for Optiland, ``raycrafter_rows`` for
    RayCrafter), so that ``scoreboard.py`` can name the rows behind the counts, and the failures
    page can group them by cause.
    """
    return [
        {"label": row["label"], "result": row[key]}
        | {name: row[name] for name in VERDICT_EXTRAS if name in row}
        for row in rows
        if key in row
    ]


def drilldown_html(table_of: Callable[[list[dict]], str], rows: list[dict]) -> str:
    """A verdict table with its partial and fail rows always visible, and the matching rows in a
    drill-down, closed by default; each row is shown once (#225, WP7).

    A failure is never hidden (CLAUDE.md, "Failures must be prominent"): the rows that do not
    match come first, outside any drill-down, then those not scored because the tool defines the
    quantity differently, in a visible table of their own. The rows that match are in a
    ``<details>`` that the reader opens for the detail.

    Parameters
    ----------
    table_of : callable
        Makes the HTML table of the rows it is given.
    rows : list of dict
        The verdict rows, each with a ``result``, and a ``raycrafter_result`` where RayCrafter
        is compared too. A row is shown outside the drill-down if either tool does not match.
    """
    different = [row for row in rows if row["result"] in NOT_COUNTED]
    open_rows = [
        row
        for row in rows
        if row["result"] not in ("match", *NOT_COUNTED)
        or row.get("raycrafter_result", "match") != "match"
        or row.get("route") == "shortcut"
    ]
    if open_rows:
        visible = (
            '  <p class="src">Not matching (partial, fail, Zemax unsure), and the rows that match '
            "only through a Zemax shortcut.</p>\n" + table_of(open_rows)
        )
    else:
        scored = "scored row" if different else "row"
        visible = f'  <p class="src">Every {scored} matches Zemax.</p>'
    if different:
        visible += (
            '\n  <p class="src">Not scored: the tool defines these differently from Zemax, so the '
            "difference is not an error, but expect it if you compare the two numbers; or the "
            "row is another view of one that is scored.</p>\n" + table_of(different)
        )
    shown = {id(row) for row in open_rows + different}
    matching = [row for row in rows if id(row) not in shown]
    if not matching:
        return visible
    count = len(matching)
    more = "more " if shown else ""
    return (
        f"{visible}\n"
        f'  <details class="drilldown"><summary>{count} {more}{"row" if count == 1 else "rows"}, '
        f"all matching</summary>\n{table_of(matching)}\n  </details>"
    )


# A verdict table written into a design's template: its header, then the rows to fill in.
TEMPLATE_VERDICT_TABLE = re.compile(
    r'<div class="scroll"><table>\s*(<thead>.*?</thead>)\s*<tbody>\s*@@VERDICT_ROWS@@\s*'
    r"</tbody></table></div>",
    flags=re.S,
)


def template_verdicts_drilldown(body: str, rows: list[dict]) -> str:
    """Put the verdict table of a template (``@@VERDICT_ROWS@@``) in its drill-down form; a
    template with no such table is returned unchanged. The header is kept as the template
    wrote it (``@@VERDICT_HEAD@@`` is filled in later)."""
    both = has_raycrafter(rows)

    def block(match: re.Match[str]) -> str:
        head = match[1]
        return drilldown_html(
            lambda part: (
                f'  <div class="scroll"><table>\n  {head}\n  <tbody>\n'
                f"{verdict_rows_html(part, both)}\n  </tbody></table></div>"
            ),
            rows,
        )

    return TEMPLATE_VERDICT_TABLE.sub(block, body)


def tally_html(counts: dict[str, int]) -> str:
    """The tally boxes: matching, partial and failing (with how the Fails split by severity,
    where ``counts`` has it), then (where there are any) the rows where
    Zemax is unsure and those defined differently, which are counted apart (evaluation #160,
    #225)."""
    labels = {
        "match": "matching",
        "partial": "partial",
        "fail": "failing",
        "unsure": "Zemax unsure",
        DEFINITION: "different definition",
        ANOTHER_VIEW: "another view, not counted",
    }
    colours = {
        "match": "ok",
        "partial": "warn",
        "fail": "bad",
        "unsure": "unsure",
        DEFINITION: "muted",
        ANOTHER_VIEW: "muted",
    }
    shown = [k for k in labels if k in ("match", "partial", "fail") or counts.get(k, 0)]
    return "".join(
        f'<div><b style="color:var(--{colours[k]})">{counts.get(k, 0)}</b>'
        f"<span>{labels[k]}{_tiers_text(counts) if k == 'fail' else ''}</span></div>"
        for k in shown
    )


def _tiers_text(counts: dict[str, int]) -> str:
    """ ": 5 Failures, 2 Discrepancies" after "failing", where the counts carry the severity of
    their Fails (``pages/severity.py``, added by the caller); "" otherwise."""
    parts = []
    for key, one, many in (
        ("failure", "Failure", "Failures"),
        ("discrepancy", "Discrepancy", "Discrepancies"),
    ):
        count = counts.get(key, 0)
        if count and counts.get("fail"):
            parts.append(f"{count} {one if count == 1 else many}")
    return f": {', '.join(parts)}" if parts else ""


def tallies_html(counts_by_tool: dict[str, dict[str, int]]) -> str:
    """A row of tally boxes for each tool, under its name."""
    return "".join(
        f'<p class="tally-name">{html.escape(name)}</p><div class="tally">{tally_html(counts)}</div>'
        for name, counts in counts_by_tool.items()
    )
