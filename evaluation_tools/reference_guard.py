"""Refuse a commit that changes or deletes Zemax reference output.

The files in ``Zemax_reference_output/`` and ``Authors_reference_output/`` are ground truth: they
are added, never edited. This module looks at what is staged for the commit and fails if any
such file is modified or deleted. Two things are still allowed:

- **New files**, e.g. a first Zemax run of a design, or analyses added to its settings.
- **Moves into** ``superseded/``, which ``export_zmx.py`` makes when a newer RayCrafter writes a
  different ``.zmx`` (the old Zemax output then belongs to the old file).
- **A new run over an old one**, if the old file is staged unchanged in
  ``<design>/superseded/<name>/<path>``: ``make_zemax_reference.py`` copies the old run there
  first when the settings changed, so nothing is lost.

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


def reference_problems(
    changes: list[list[str]], kept: set[str] | frozenset[str] = frozenset()
) -> list[str]:
    """One line for each staged change that alters existing reference output; empty if none.

    Parameters
    ----------
    changes : list of list of str
        As returned by ``staged_changes``.
    kept : set of str
        Paths whose old content is staged under ``superseded/`` (``kept_in_superseded``).
    """
    problems = []
    for status, *paths in changes:
        old_path = paths[0]
        if not REFERENCE_FOLDER.search(old_path):
            continue
        kind = status[0]
        if kind in "AC":
            continue
        if kind in "MD" and old_path in kept:
            continue
        if kind == "R" and SUPERSEDED_FOLDER.search(paths[1]):
            continue
        what = {"M": "modified", "D": "deleted", "R": "moved", "T": "changed type"}.get(kind, kind)
        problems.append(f"{what}: {old_path}")
    return problems


def main() -> int:
    """Check the staged changes; print what is wrong and return 1 if any reference output changed."""
    changes = staged_changes(Path.cwd())
    problems = reference_problems(changes, kept_in_superseded(Path.cwd(), changes))
    if not problems:
        return 0
    print("Zemax reference output is ground truth and is never edited (CLAUDE.md, Rules):")
    for problem in problems:
        print(f"  {problem}")
    print("A new run goes beside the old one: make_zemax_reference.py sets the old one aside.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
