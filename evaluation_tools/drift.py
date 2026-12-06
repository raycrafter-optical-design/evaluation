"""The drift guard: rows whose difference from Zemax grew more than 2x since the previous pin
(RayCrafter's pinned commit or Optiland's version).

A looser Match (S / 100 rather than the numerical precision) could otherwise let a difference grow
without anyone noticing, so on each move of the RayCrafter pin every row whose difference grew by
more than a factor of two is listed, even if it is still a Match (evaluation #160).

Where the previous numbers come from: ``verdict_rows.json`` in the repository root, written by
``build_summary`` and committed with the pages. It holds every row's numerical difference and the
RayCrafter pin and Optiland version it was built with. The previous stored result is the newest
commit of that file whose pin or Optiland version differs from those in use, read from git history
(``git show``); so rebuilding after the move is committed still shows the move, and a rebuild with
no move shows nothing.

A row is listed only if its new difference is also above the numerical precision of its
quantity (``route_b``): growth inside rounding is not drift.

Usage (from the repository root)::

    uv run python -m evaluation_tools.drift          # print the drifted rows
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.versions import versions

SNAPSHOT_NAME = "verdict_rows.json"
GROWTH_FACTOR = 2.0
HISTORY_LIMIT = 40  # commits of the snapshot looked back through for a different pin
TOOLS = (
    ("counts", "rows", "optiland"),
    ("counts", "rows", "surrogate"),
    ("raycrafter_counts", "raycrafter_rows", "raycrafter"),
)


def row_key(tool: str, entry: dict, label: str) -> str:
    """The key of a row in the snapshot: tool, design (kind and folder) and the row's label."""
    return f"{tool}|{entry['kind']}/{entry['dir_name']}|{label}"


def snapshot_of(entries: list[dict], pin: str, optiland_version: str = "") -> dict:
    """Every row of every design that has a finite numerical difference, with the pin that made it.

    Parameters
    ----------
    entries : list of dict
        From ``build_summary.build_entries`` (rows as ``comparison.verdicts`` keeps them).
    pin : str
        The RayCrafter commit in use (``versions.versions()["raycrafter_commit"]``).
    optiland_version : str
        The Optiland version in use (``versions.versions()["optiland"]``).

    Returns
    -------
    dict
        ``raycrafter_pin``, ``optiland_version`` and ``rows``:
        ``{key: {"delta", "route_b", "result"}}``.
    """
    rows: dict[str, dict] = {}
    for entry in entries:
        for counts_key, rows_key, tool in TOOLS:
            if counts_key not in entry:
                continue
            if tool == "optiland" and entry["kind"] == "blackbox":
                continue
            if tool == "surrogate" and entry["kind"] != "blackbox":
                continue
            for row in entry.get(rows_key, []):
                delta = row.get("delta")
                if isinstance(delta, float) and math.isfinite(delta):
                    rows[row_key(tool, entry, row["label"])] = {
                        "delta": delta,
                        "route_b": row.get("route_b", 0.0),
                        "result": row["result"],
                    }
    return {"raycrafter_pin": pin, "optiland_version": optiland_version, "rows": rows}


def write_snapshot(entries: list[dict], root: Path = REPO_ROOT) -> Path:
    """Write ``verdict_rows.json`` for the entries just built; return its path."""
    path = root / SNAPSHOT_NAME
    in_use = versions()
    snapshot = snapshot_of(entries, in_use["raycrafter_commit"], in_use["optiland"])
    path.write_text(json.dumps(snapshot, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _git(root: Path, *arguments: str) -> str | None:
    """The output of a git command in ``root``, or None if it fails (no git, no history)."""
    try:
        run = subprocess.run(
            ["git", "-C", str(root), *arguments], capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return run.stdout


def previous_snapshot(root: Path, pin: str, optiland_version: str | None = None) -> dict | None:
    """The newest stored snapshot (git history of ``verdict_rows.json``) made with another pin
    than ``pin``, or (if given) another Optiland version than ``optiland_version``; None if there
    is none."""
    commits = _git(root, "log", f"-{HISTORY_LIMIT}", "--format=%H", "--", SNAPSHOT_NAME)
    for commit in (commits or "").split():
        text = _git(root, "show", f"{commit}:{SNAPSHOT_NAME}")
        if not text:
            continue
        snapshot = json.loads(text)
        if snapshot.get("raycrafter_pin") != pin:
            return snapshot
        stored_optiland = snapshot.get("optiland_version")  # absent in the first snapshots
        if optiland_version is not None and stored_optiland not in (None, optiland_version):
            return snapshot
    return None


def grown(current: dict, previous: dict, factor: float = GROWTH_FACTOR) -> list[dict]:
    """The rows in both snapshots whose difference grew by more than ``factor`` and is above its
    numerical precision, largest growth first.

    Returns
    -------
    list of dict
        ``key``, ``before``, ``after`` (the differences), ``result`` (now) and ``was`` (before).
    """
    found = []
    for key, now in current["rows"].items():
        before = previous["rows"].get(key)
        if before is None:
            continue
        if now["delta"] > factor * before["delta"] and now["delta"] > now["route_b"]:
            found.append(
                {
                    "key": key,
                    "before": before["delta"],
                    "after": now["delta"],
                    "result": now["result"],
                    "was": before["result"],
                }
            )
    return sorted(found, key=lambda each: each["after"] / max(each["before"], 1e-300), reverse=True)


def drifted(entries: list[dict], root: Path = REPO_ROOT) -> tuple[list[dict], bool]:
    """The rows that grew more than 2x since the previous stored result, and whether there was a
    previous result to compare with (False: nothing to say, as at the first build)."""
    in_use = versions()
    pin, optiland_version = in_use["raycrafter_commit"], in_use["optiland"]
    previous = previous_snapshot(root, pin, optiland_version)
    if previous is None:
        return [], False
    return grown(snapshot_of(entries, pin, optiland_version), previous), True


def drift_text(found: list[dict], compared: bool) -> str:
    """The drifted rows as text, for the scoreboard."""
    if not compared:
        return "Drift guard: no earlier stored result with another pin to compare with."
    if not found:
        return "Drift guard: no row's difference grew more than 2x since the previous pin."
    lines = [f"Drift guard: {len(found)} rows grew more than 2x since the previous pin:"]
    for each in found:
        tool, design, label = each["key"].split("|", 2)
        lines.append(
            f"  {tool:<10} {design}: {label}: {each['before']:.3g} to {each['after']:.3g} "
            f"({each['was']} to {each['result']})"
        )
    return "\n".join(lines)


def main() -> None:
    """Print the drifted rows (builds every design without writing pages)."""
    from evaluation_tools.build_summary import build_entries

    print(drift_text(*drifted(build_entries(write=False))))


if __name__ == "__main__":
    main()
