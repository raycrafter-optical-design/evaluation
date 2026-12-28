"""Refuse a commit that changes or deletes Zemax reference output.

The files in ``Zemax_reference_output/`` and ``Authors_reference_output/`` are ground truth: they
are added, never edited. This module looks at what is staged for the commit and fails if any
such file is modified or deleted. Still allowed:

- **New files**, e.g. a first Zemax run of a design, or analyses added to its settings.
- **Moves into** ``superseded/``, which ``export_zmx.py`` makes when a newer RayCrafter writes a
  different ``.zmx`` (the old Zemax output then belongs to the old file).
- **A new run over an old one**: its ``run.json`` is staged with another date or time (for one
  added step, ``<step>/<step>_run.json``, and only that step's folder). Git keeps the old run.
  Or the old file is staged unchanged in ``<design>/superseded/<name>/<path>``.
- **Removing a whole run from** ``superseded/`` (``replaced_runs.py``), if the design has a run.

For anything else done on purpose, skip the hook for that one commit and say why in the commit
message::

    SKIP=reference-output-unchanged git commit

It uses the standard library alone, so the pre-commit hook needs no environment::

    python -m evaluation_tools.reference_guard
"""

from __future__ import annotations

import functools
import json
import re
import subprocess
import sys
from pathlib import Path

REFERENCE_FOLDER = re.compile(r"(^|/)(Zemax|Authors)_reference_output/")
SUPERSEDED_FOLDER = re.compile(r"(^|/)superseded/")
# <design>/superseded/<name>/..., and <design>/Zemax_reference_output/[<step>/]...
SUPERSEDED_RUN = re.compile(r"^((.+?)/superseded/[^/]+)/")
CURRENT_RUN = re.compile(r"^(.+?/Zemax_reference_output)/(?:([^/]+)/)?")


def staged_changes(repo: Path) -> list[list[str]]:
    """The staged changes, as ``[status, path]`` or ``[status, old path, new path]`` for a move.

    Parameters
    ----------
    repo : pathlib.Path
        Any folder inside the git repository.
    """
    output = subprocess.run(
        ["git", "diff", "--cached", "--name-status", "-M", "-z"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    fields = output.split("\0")

    changes = []
    index = 0
    while index < len(fields) and fields[index]:
        status = fields[index]
        # A move (R) or copy (C) is followed by two paths, anything else by one.
        path_count = 2 if status[0] in "RC" else 1
        changes.append([status, *fields[index + 1 : index + 1 + path_count]])
        index += 1 + path_count
    return changes


def blob(repo: Path, revision: str) -> str | None:
    """The id of a file's content at ``revision`` (``HEAD:path`` or ``:path`` for the index)."""
    found = subprocess.run(
        ["git", "rev-parse", "--verify", "-q", revision],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    return found.stdout.strip() or None


def kept_in_superseded(repo: Path, changes: list[list[str]]) -> set[str]:
    """Reference files that are changed or deleted but whose old content is staged, unchanged,
    as a new file under ``<design>/superseded/<name>/`` (the old run, set aside)."""
    added = [paths[0] for status, *paths in changes if status[0] == "A"]
    kept = set()
    for new_path in added:
        before, found, after = new_path.partition("/superseded/")
        if not found or "/" not in after:
            continue
        old_path = f"{before}/{after.split('/', 1)[1]}"
        if blob(repo, f"HEAD:{old_path}") and blob(repo, f"HEAD:{old_path}") == blob(
            repo, f":{new_path}"
        ):
            kept.add(old_path)
    return kept


def when_run(repo: Path, revision: str) -> tuple | None:
    """The date and time in a run's record at ``revision`` (as for ``blob``); None if it is not
    there or cannot be read."""
    found = subprocess.run(["git", "show", revision], cwd=repo, capture_output=True)
    try:
        record = json.loads(found.stdout.decode("utf-8"))
        return record.get("date"), record.get("time")
    except (ValueError, AttributeError):
        return None


def replaced_by_a_new_run(repo: Path, changes: list[list[str]]) -> set[str]:
    """Reference files that are changed or deleted because their whole run was: a newer run is
    staged in its place, or a whole run is gone from ``superseded/`` and the design has another."""

    @functools.cache
    def is_new(record: str) -> bool:
        before, after = when_run(repo, f"HEAD:{record}"), when_run(repo, f":{record}")
        return None not in (before, after) and before != after

    @functools.cache
    def is_gone(folder: str, design: str) -> bool:
        left = subprocess.run(
            ["git", "ls-files", "-z", "--", f":(top,literal){folder}"],
            cwd=repo,
            capture_output=True,
            check=True,
        ).stdout
        return not left and bool(blob(repo, f":{design}/Zemax_reference_output/run.json"))

    replaced = set()
    for status, *paths in changes:
        path = paths[0]
        if status[0] not in "MDR":
            continue
        if old_run := SUPERSEDED_RUN.match(path):
            if is_gone(*old_run.groups()):
                replaced.add(path)
        elif run := CURRENT_RUN.match(path):
            output, step = run.groups()
            if is_new(f"{output}/run.json") or (
                step and is_new(f"{output}/{step}/{step}_run.json")
            ):
                replaced.add(path)
    return replaced


def reference_problems(
    changes: list[list[str]], kept: set[str] | frozenset[str] = frozenset()
) -> list[str]:
    """One line for each staged change that alters existing reference output; empty if none.

    Parameters
    ----------
    changes : list of list of str
        As returned by ``staged_changes``.
    kept : set of str
        Paths that may change: their old content is staged under ``superseded/``
        (``kept_in_superseded``), or their whole run was replaced (``replaced_by_a_new_run``).
    """
    problems = []
    for status, *paths in changes:
        old_path = paths[0]
        if not REFERENCE_FOLDER.search(old_path):
            continue
        kind = status[0]
        if kind in "AC":
            continue
        if kind in "MDR" and old_path in kept:
            continue
        if kind == "R" and SUPERSEDED_FOLDER.search(paths[1]):
            continue
        what = {"M": "modified", "D": "deleted", "R": "moved", "T": "changed type"}.get(kind, kind)
        problems.append(f"{what}: {old_path}")
    return problems


def main() -> int:
    """Check the staged changes; print what is wrong and return 1 if any reference output changed."""
    changes = staged_changes(Path.cwd())
    allowed = kept_in_superseded(Path.cwd(), changes) | replaced_by_a_new_run(Path.cwd(), changes)
    problems = reference_problems(changes, allowed)
    if not problems:
        return 0
    print("Zemax reference output is ground truth and is never edited (CLAUDE.md, Rules):")
    for problem in problems:
        print(f"  {problem}")
    print("Only a whole new run (make_zemax_reference.py) may replace an old one.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
