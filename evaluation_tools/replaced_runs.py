"""Remove Zemax runs that a newer run has replaced, once git has them.

A replaced run is first set aside whole in ``<design>/superseded/<name>/`` (``export_zmx.py`` when
the export changed, ``make_zemax_reference.py`` when its settings did). Once the new run is in, that
second copy is of no use, as git keeps the old one: ``DEVELOPING.md`` ("An old Zemax run") says how
to get it back. ``make_zemax_reference.py`` and ``compare_zemax.py`` remove it themselves. For what
they left (Zemax was run on a PC without git)::

    uv run python -m evaluation_tools.replaced_runs           # say what would go
    uv run python -m evaluation_tools.replaced_runs --remove

Nothing is removed unless every file of it is in the last commit, byte for byte, somewhere in the
design's folder. If git cannot be asked, everything stays. A folder with a ``WHY_KEPT.md`` stays.

Only the standard library: it also runs on the Zemax PC.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_FOLDER = "Zemax_reference_output"
SUPERSEDED_FOLDER = "superseded"
WHY_KEPT = "WHY_KEPT.md"
GIT_TIMEOUT_S = 120


def in_last_commit(folder: Path, design_dir: Path) -> bool:
    """Whether every file in ``folder`` is in the last commit, unchanged, in the design's folder.

    The path may differ: a run just moved to ``superseded/`` is in git where it was before. Files
    that are untracked, ignored, changed or only staged are not in the commit. False too if git
    cannot be asked (none installed, no repository, no commit) or the folder has no file.
    """
    files = [path for path in folder.rglob("*") if path.is_file()]
    if not files:
        return False

    def git(*arguments: str, given: str | None = None) -> str:
        return subprocess.run(
            ["git", *arguments],
            cwd=design_dir,
            input=given,
            capture_output=True,
            encoding="utf-8",
            check=True,
            timeout=GIT_TIMEOUT_S,
        ).stdout

    try:
        listed = git("ls-tree", "-r", "-z", "HEAD")  # of this folder only
        # hash-object treats line endings as a commit would; it reads relative paths from the top
        names = "".join(f"{path.absolute().as_posix()}\n" for path in files)
        present = git("hash-object", "--stdin-paths", given=names).split()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return False
    committed = {entry.split("\t", 1)[0].split()[2] for entry in listed.split("\0") if entry}
    return len(present) == len(files) and set(present) <= committed


def remove_if_in_git(folder: Path) -> bool:
    """Remove ``<design>/superseded/<name>/`` if git has all of it; return whether it was removed.

    Files that cannot be deleted (held open on Windows) are left for the next time.
    """
    superseded = folder.parent
    if (folder / WHY_KEPT).exists() or not in_last_commit(folder, superseded.parent):
        return False
    shutil.rmtree(folder, ignore_errors=True)
    if not any(superseded.iterdir()):
        superseded.rmdir()
    return not folder.exists()


def replaced_runs(design_dir: Path) -> list[Path]:
    """The runs in ``superseded/`` that a newer run has replaced and nothing says to keep.

    None while the design waits for Zemax, or, if it was made in RayCrafter, for its comparison:
    ``superseded/`` is what says that a new export is waiting (``pages/raycrafter_page.py``).
    """
    if not (design_dir / OUTPUT_FOLDER / "run.json").exists():
        return []
    comparison = design_dir / "raycrafter_analysis" / "zemax_comparison.json"
    if design_dir.parent.name == "from_raycrafter" and not comparison.exists():
        return []
    return [
        folder
        for folder in sorted((design_dir / SUPERSEDED_FOLDER).glob("*"))
        if folder.is_dir() and not (folder / WHY_KEPT).exists()
    ]


def main() -> None:
    """Run the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--remove", action="store_true", help="remove them; else only list them")
    options = parser.parse_args()

    for design_dir in sorted(REPO_ROOT.glob("designs/*/*")):
        for folder in replaced_runs(design_dir):
            name = folder.relative_to(REPO_ROOT)
            if options.remove:
                done = remove_if_in_git(folder)
            else:
                done = in_last_commit(folder, design_dir)
            verb = "removed" if options.remove else "would be removed"
            print(f"{name}: {verb if done else 'stays: git does not have all of it'}")


if __name__ == "__main__":
    main()
