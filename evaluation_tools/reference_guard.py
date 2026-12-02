"""Refuse a commit that changes or deletes Zemax reference output.

The files in ``Zemax_reference_output/`` and ``Authors_reference_output/`` are ground truth: they
are added, never edited. This module looks at what is staged for the commit and fails if any
such file is modified or deleted. Two things are still allowed:

- **New files**, e.g. a first Zemax run of a design, or analyses added to its settings.
- **Moves into** ``superseded/``, which ``export_zmx.py`` makes when a newer RayCrafter writes a
  different ``.zmx`` (the old Zemax output then belongs to the old file).

When a person has deliberately re-run Zemax over an existing output, skip the hook for that one
commit and say why in the commit message::

    SKIP=reference-output-unchanged git commit

It uses the standard library alone, so the pre-commit hook needs no environment::

    python -m evaluation_tools.reference_guard
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REFERENCE_FOLDER = re.compile(r"(^|/)(Zemax|Authors)_reference_output/")
SUPERSEDED_FOLDER = re.compile(r"(^|/)superseded/")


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


def reference_problems(changes: list[list[str]]) -> list[str]:
    """One line for each staged change that alters existing reference output; empty if none.

    Parameters
    ----------
    changes : list of list of str
        As returned by ``staged_changes``.
    """
    problems = []
    for status, *paths in changes:
        old_path = paths[0]
        if not REFERENCE_FOLDER.search(old_path):
            continue
        kind = status[0]
        if kind in "AC":
            continue
        if kind == "R" and SUPERSEDED_FOLDER.search(paths[1]):
            continue
        what = {"M": "modified", "D": "deleted", "R": "moved", "T": "changed type"}.get(kind, kind)
        problems.append(f"{what}: {old_path}")
    return problems


def main() -> int:
    """Check the staged changes; print what is wrong and return 1 if any reference output changed."""
    problems = reference_problems(staged_changes(Path.cwd()))
    if not problems:
        return 0
    print("Zemax reference output is ground truth and is never edited (CLAUDE.md, Rules):")
    for problem in problems:
        print(f"  {problem}")
    print(
        "If a person deliberately re-ran Zemax over it, commit with "
        "SKIP=reference-output-unchanged and say why in the commit message."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
