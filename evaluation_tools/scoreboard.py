"""Print what the landing page shows, as text: each design's match / partial / fail counts and the
rows that do not match.

The counts are match / partial / fail, then in brackets the rows that "can be improved" (beyond the
two programs' numerical precision and not a Zemax shortcut) and those where Zemax is unsure (its own
two methods differ by more than the scale S), as the landing page shows them (evaluation #160). A
last line is the drift guard (``drift.py``): rows whose difference grew more than 2x since the
previous RayCrafter pin.

Usage (from the repository root)::

    uv run python -m evaluation_tools.scoreboard              # counts, and RayCrafter's non-matches
    uv run python -m evaluation_tools.scoreboard --optiland   # Optiland's non-matches as well
    uv run python -m evaluation_tools.scoreboard --json       # the same, as JSON

It reads the verdicts exactly as ``build_summary.py`` does (``build_summary.build_entries``), but
writes nothing, so it can be run at any time to see how far the designs are from matching Zemax,
for example before and after a move of the RayCrafter pin. No verdict is worked out here.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evaluation_tools import drift
from evaluation_tools.build_summary import build_entries
from evaluation_tools.designs import BLACKBOX, REPO_ROOT

STATUSES = ("match", "partial", "fail", "unsure", "improvable", "definition", "another view")
# A black-box lens's counts are of its surrogate (in Optiland), held to #33's limits, not of
# Optiland as released, so they are kept apart from Optiland's
TOOLS = (("raycrafter", "RayCrafter"), ("optiland", "Optiland"), ("surrogate", "Surrogate"))


def design_scores(entry: dict) -> dict:
    """One design's scores, from its landing-page entry (see ``pages/landing.card_html``).

    Parameters
    ----------
    entry : dict
        An entry from ``build_summary.build_entries``.

    Returns
    -------
    dict
        ``design`` (the folder name), ``kind``, and for each tool that was compared with Zemax
        (``optiland``, ``raycrafter``, or ``surrogate`` for a black-box lens) its ``counts``
        and the ``rows`` that do not match, each a dict with ``label`` and ``result``. A design
        made in RayCrafter that Zemax has not been run on has no tools.
    """
    scores = {"design": entry["dir_name"], "kind": entry["kind"], "tools": {}}
    sources = {
        "surrogate" if entry["kind"] == BLACKBOX else "optiland": ("counts", "rows"),
        "raycrafter": ("raycrafter_counts", "raycrafter_rows"),
    }
    for tool, (counts_key, rows_key) in sources.items():
        if counts_key not in entry:
            continue
        # A row the tool defines differently is counted apart, and is not a failure (#225)
        not_matching = [
            row
            for row in entry.get(rows_key, [])
            if row["result"] not in ("match", "definition", "another view")
        ]
        scores["tools"][tool] = {"counts": entry[counts_key], "rows": not_matching}
    return scores


def totals(all_scores: list[dict], tool: str) -> dict[str, int]:
    """The counts of one tool, summed over every design it was compared on."""
    summed = dict.fromkeys(STATUSES, 0)
    for scores in all_scores:
        counts = scores["tools"].get(tool, {}).get("counts", {})
        for status in STATUSES:
            summed[status] += counts.get(status, 0)
    return summed


def counts_text(counts: dict[str, int]) -> str:
    """``match/partial/fail`` counts, aligned, then in brackets the rows that can be improved and
    those where Zemax is unsure (evaluation #160), where there are any."""
    text = " ".join(f"{counts.get(status, 0):>3}" for status in STATUSES[:3])
    extra = []
    if counts.get("improvable"):
        extra.append(f"{counts['improvable']} can be improved")
    if counts.get("unsure"):
        extra.append(f"{counts['unsure']} Zemax unsure")
    if counts.get("definition"):
        extra.append(f"{counts['definition']} defined differently")
    if counts.get("another view"):
        extra.append(f"{counts['another view']} another view, not counted")
    return f"{text} ({', '.join(extra)})" if extra else text


def report_text(all_scores: list[dict], list_optiland: bool = False) -> str:
    """The scoreboard as text: a table of counts, then the rows that do not match.

    Parameters
    ----------
    all_scores : list of dict
        From ``design_scores``.
    list_optiland : bool
        List the non-matching rows of Optiland and of the surrogates too, not only
        RayCrafter's.
    """
    width = max((len(scores["design"]) for scores in all_scores), default=10)
    header = f"{'design':<{width}}  {'kind':<15}" + "".join(
        f"  {name + ' m/p/f':<34}" for _tool, name in TOOLS
    )
    header = header.rstrip()
    lines = [header, "-" * len(header)]

    def line(design: str, kind: str, cells: list[str]) -> str:
        return (f"{design:<{width}}  {kind:<15}" + "".join(f"  {c:<34}" for c in cells)).rstrip()

    for scores in all_scores:
        cells = []
        for tool, _name in TOOLS:
            compared = scores["tools"].get(tool)
            cells.append(counts_text(compared["counts"]) if compared else f"{'—':>11}")
        lines.append(line(scores["design"], scores["kind"], cells))
    lines.append("-" * len(header))
    total_cells = [counts_text(totals(all_scores, tool)) for tool, _name in TOOLS]
    lines.append(line("total", "", total_cells))

    listed = TOOLS if list_optiland else TOOLS[:1]
    for tool, name in listed:
        lines += ["", f"{name}: rows that do not match"]
        for scores in all_scores:
            rows = scores["tools"].get(tool, {}).get("rows", [])
            for row in rows:
                lines.append(f"  {row['result']:<7}  {scores['design']}: {row['label']}")
    not_run = [scores["design"] for scores in all_scores if not scores["tools"]]
    if not_run:
        lines += ["", "Zemax not run yet: " + ", ".join(not_run)]
    return "\n".join(lines)


def main(argv: list[str] | None = None, root: Path = REPO_ROOT) -> None:
    """Print the scoreboard; see the module docstring for the options."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--optiland", action="store_true", help="list Optiland's rows as well")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    arguments = parser.parse_args(argv)
    entries = build_entries(root, write=False)
    all_scores = [design_scores(entry) for entry in entries]
    if arguments.json:
        json.dump(all_scores, sys.stdout, indent=1, ensure_ascii=False)
        print()
    else:
        print(report_text(all_scores, arguments.optiland))
        print()
        print(drift.drift_text(*drift.drifted(entries, root)))


if __name__ == "__main__":
    main()
