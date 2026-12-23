"""The progress charts of the landing page and of each design's page, from ``progress/history.json``
(``evaluation_tools/progress.py``): the numbers, as JSON, that ``progress_charts.js`` draws as SVG.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from evaluation_tools import progress
from evaluation_tools.designs import FROM_ZEMAX

TOOL_NAMES = {
    "raycrafter": "RayCrafter",
    "optiland": "Optiland",
    "surrogate": "Surrogate in Optiland",
}
# Checked with a colour-blindness validator on white; the grey line is also dashed. A Fail is a
# Failure or a Discrepancy (``pages/severity.py``): the two lines add up to the failing rows. The
# Discrepancy line has the colour of its chip (``--disc`` in style.css), dashed, so that it is
# told from the Failures' red without colour.
ROW_LINES = [
    {"name": "Failures", "colour": "#b3261e"},
    {"name": "Discrepancies", "colour": "#9a4a0c", "dashed": True},
    {"name": "partial", "colour": "#d98a00"},
]
DESIGN_LINES = [
    {"name": "compared", "colour": "#8a8175", "dashed": True},
    {"name": "no failing row", "colour": "#1b8a5a"},
    {"name": "every row matches", "colour": "#6a4ce2"},
]
SCOPES = [["all", "All designs"], ["zemax", "Made in Zemax (both tools)"]]
# The third entry is the unit the chart writes after a value
MEASURES = [["share", "Share of rows", "%"], ["rows", "Number of rows", ""]]

Series = list[list[float | None]]


def milliseconds(date: str) -> int:
    """An ISO date and time as JavaScript counts time."""
    return int(datetime.fromisoformat(date).timestamp() * 1000)


def tool_counts(point: dict, tool: str, scope: str = "all") -> list[list[int]]:
    """``[match, partial, fail, failure, discrepancy]`` of each design a tool has scored rows for
    at one point (``progress.score``)."""
    return [
        counts[tool]
        for design, counts in point["designs"].items()
        if any(counts.get(tool, ())) and (scope == "all" or design.startswith(f"{FROM_ZEMAX}/"))
    ]


def row_values(counts: list[list[int]], measure: str) -> list[float | None]:
    """The Failures, Discrepancies and partial rows (``ROW_LINES``), as a number or as a
    percentage of all rows."""
    summed = [sum(each[place] for each in counts) for place in range(5)]
    total = summed[progress.MATCH] + summed[progress.PARTIAL] + summed[progress.FAIL]
    if not total:
        return [None] * len(ROW_LINES)
    shown = [summed[progress.FAILURE], summed[progress.DISCREPANCY], summed[progress.PARTIAL]]
    if measure == "rows":
        return shown
    return [round(100 * value / total, 1) for value in shown]


def design_values(counts: list[list[int]]) -> list[float | None]:
    """How many designs were compared, have no failing row, and match on every row."""
    if not counts:
        return [None] * 3
    return [
        len(counts),
        sum(each[progress.FAIL] == 0 for each in counts),
        sum(each[progress.PARTIAL] == each[progress.FAIL] == 0 for each in counts),
    ]


def series(points: list[dict], values_at: Callable[[dict], list[float | None]]) -> Series:
    """One list of values for each line, over the points."""
    return [list(line) for line in zip(*(values_at(point) for point in points), strict=True)]


def charts_html(charts: list[dict], points: list[dict], controls: list[dict]) -> str:
    """The block ``progress_charts.js`` fills with its charts."""
    data = {
        "times": [milliseconds(point["date"]) for point in points],
        "end": milliseconds(points[-1]["until"]),
        "controls": controls,
        "charts": charts,
    }
    text = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    return (
        f'<div class="progress-charts"><script type="application/json">{text}</script>'
        "<noscript><p>The charts need JavaScript.</p></noscript></div>\n"
    )


def summary_html(points: list[dict]) -> str:
    """The landing page's section: both tools, every design ("" with no history)."""
    points = [point for point in points if point["designs"]]
    if not points:
        return ""
    charts = []
    for tool in ("raycrafter", "optiland"):
        views = {
            f"{scope}/{measure}": series(
                points, lambda point: row_values(tool_counts(point, tool, scope), measure)
            )
            for scope, _name in SCOPES
            for measure, _name, _unit in MEASURES
        }
        charts.append(
            {
                "title": f"{TOOL_NAMES[tool]}: rows not matching Zemax",
                "short": f"{TOOL_NAMES[tool]} rows",
                "group": "rows",
                "unit_of": "measure",
                "lines": ROW_LINES,
                "views": views,
            }
        )
    for tool in ("raycrafter", "optiland"):
        by_scope = {
            scope: series(points, lambda point: design_values(tool_counts(point, tool, scope)))
            for scope, _name in SCOPES
        }
        charts.append(
            {
                "title": f"{TOOL_NAMES[tool]}: designs",
                "short": f"{TOOL_NAMES[tool]} designs",
                "group": f"designs {tool}",
                "whole": True,
                "lines": DESIGN_LINES,
                "views": {
                    f"{scope}/{measure}": by_scope[scope]
                    for scope, _name in SCOPES
                    for measure, _name, _unit in MEASURES
                },
            }
        )
    controls = [
        {"name": "scope", "label": "Designs", "options": SCOPES},
        {"name": "measure", "label": "Measure", "options": MEASURES},
    ]
    return (
        '<section id="progress" class="progress">\n  <h2>Progress</h2>\n'
        '  <details class="drilldown" open><summary>Charts</summary>\n'
        "  <p>Every past result, scored with today's rules, so a step is a change in the results "
        "or the designs, not in how they are judged. A failing row is a Failure or a "
        "Discrepancy, as on the pages. Drag across a chart to zoom in; double-click "
        "to show all.</p>\n"
        '  <details class="more"><summary>More detail</summary>Optiland is run only on the designs '
        "made in Zemax; RayCrafter also on its own and the black boxes. The black boxes' "
        "surrogates in Optiland are not counted at any date: Optiland cannot read a black box. "
        "Two patent lenses that Optiland "
        "0.7.1 refuses count as one Failure each at every date: 0.7.0 read them, but with "
        "placeholder glass data. A row that scores again what another row of the same tool "
        "scores (another view) is not counted at any date. The rows added on 23 December to score "
        "both tools on the same quantities start there, as each tool had to be run again to make "
        "them: 66 of RayCrafter's (4 Discrepancies) and 30 of Optiland's (1 Discrepancy). "
        "The short dips in the number of designs are "
        "designs exported again by a newer RayCrafter and waiting for Zemax to be run on them. "
        "A result too old for today's code is left out "
        "(a few designs, before 4 December).</details>\n"
        f"{charts_html(charts, points, controls)}  </details>\n</section>"
    )


def design_section_html(points: list[dict], design: str) -> str:
    """The collapsed "Progress" section of one design (``kind/name``), "" with no history."""
    points = [point for point in points if point["designs"].get(design)]
    if not points:
        return ""
    # Only where this design's counts changed
    kept = [
        point
        for number, point in enumerate(points)
        if not number or point["designs"][design] != points[number - 1]["designs"][design]
    ]
    kept[-1] = kept[-1] | {"until": points[-1]["until"]}
    tools = [tool for tool in TOOL_NAMES if any(tool in p["designs"][design] for p in kept)]

    def values_of(tool: str) -> Series:
        return series(
            kept,
            lambda point: row_values(
                [point["designs"][design][tool]] if tool in point["designs"][design] else [],
                "rows",
            ),
        )

    charts = [
        {
            "title": f"{TOOL_NAMES[tool]}: rows not matching Zemax",
            "short": TOOL_NAMES[tool],
            "group": "rows",
            "whole": True,
            "lines": ROW_LINES,
            "views": {"": values_of(tool)},
        }
        for tool in tools
    ]
    return (
        '<section id="progress">\n'
        '  <details class="drilldown"><summary>Progress</summary>\n'
        "  <p>This design's past results, scored with today's rules.</p>\n"
        f"{charts_html(charts, kept, [])}  </details>\n</section>\n\n"
    )


def insert_design_progress(page: str, design_dir: Path) -> str:
    """``page`` with the progress section before its footer (nothing added with no history)."""
    root = design_dir.parents[2]
    design = f"{design_dir.parent.name}/{design_dir.name}"
    section = design_section_html(progress.load(root), design)
    for marker in ("<footer", "</main>"):
        if section and marker in page:
            return page.replace(marker, section + marker, 1)
    return page
