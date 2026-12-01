"""The record that ties an exported ``.zmx`` to the ``.raycrafter`` it was made from.

``export_zmx.py`` writes ``zmx_export.json`` beside the two files, with a fingerprint of each and
the versions that made the export. A changed design, or a ``.zmx`` edited or saved again by
Zemax, then no longer fits its record. This module only reads and compares, with the standard
library alone, so that the Zemax PC (which has no RayCrafter) and the pre-commit hook can use it::

    python -m evaluation_tools.from_raycrafter.export_record

That command checks every design in ``designs/from_raycrafter/``. It cannot tell whether a newer
RayCrafter would write a different file; ``export_zmx.py --check`` does.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from evaluation_tools.designs import DESIGNS_FOLDER, FROM_RAYCRAFTER, REPO_ROOT, load_json

RECORD_FILE = "zmx_export.json"
ZEMAX_OUTPUT_FOLDER = "Zemax_reference_output"


def fingerprint(path: Path) -> str:
    """The SHA-256 of a text file, with Windows line endings read as plain ones (git may change
    them, which changes nothing in the design)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def design_folders_made_in_raycrafter(root: Path = REPO_ROOT) -> list[Path]:
    """Every folder of ``designs/from_raycrafter/`` that holds a ``.raycrafter``, in name order.

    Not only those with a ``design.json``: a half-made design must not escape the check.
    """
    parent = root / DESIGNS_FOLDER / FROM_RAYCRAFTER
    return sorted({path.parent for path in parent.glob("*/*.raycrafter")})


def write_record(project: Path, zmx: Path, versions: dict[str, str]) -> None:
    """Write the record of one export, beside it."""
    record = {
        "raycrafter": project.name,
        "raycrafter_sha256": fingerprint(project),
        "zmx": zmx.name,
        "zmx_sha256": fingerprint(zmx),
        "versions": versions,
    }
    text = json.dumps(record, indent=1) + "\n"
    (zmx.parent / RECORD_FILE).write_text(text, encoding="utf-8", newline="\n")


def record_problems(design_dir: Path) -> list[str]:
    """What is wrong between a design, its export and their record; empty if they fit.

    Parameters
    ----------
    design_dir : pathlib.Path
        A folder in ``designs/from_raycrafter/``.
    """
    again = "export it again with export_zmx.py"
    projects = sorted(design_dir.glob("*.raycrafter"))
    if len(projects) != 1:
        return [f"expected one .raycrafter, found {len(projects)}"]
    if not (design_dir / RECORD_FILE).exists():
        return [f"no {RECORD_FILE}: {again}"]
    record = load_json(design_dir / RECORD_FILE)

    problems = []
    if projects[0].name != record["raycrafter"]:
        problems.append(f"the record is of {record['raycrafter']}, not {projects[0].name}")
    elif fingerprint(projects[0]) != record["raycrafter_sha256"]:
        problems.append(f"{projects[0].name} has changed since the export: {again}")
    zmx = design_dir / record["zmx"]
    if not zmx.exists():
        problems.append(f"{zmx.name} is missing: {again}")
    elif fingerprint(zmx) != record["zmx_sha256"]:
        problems.append(f"{zmx.name} is not the file that was exported: {again}")
    others = [p.name for p in design_dir.iterdir() if p.suffix.lower() == ".zmx" and p != zmx]
    if others:
        problems.append(f"other Zemax files beside the export: {', '.join(sorted(others))}")
    return problems


def zemax_output_is_stale(design_dir: Path) -> bool:
    """Whether Zemax has been run, but on a different export from the one here now."""
    run_file = design_dir / ZEMAX_OUTPUT_FOLDER / "run.json"
    if not run_file.exists() or not (design_dir / RECORD_FILE).exists():
        return False
    analysed = load_json(run_file).get("zmx_export", {})
    return analysed.get("zmx_sha256") != load_json(design_dir / RECORD_FILE)["zmx_sha256"]


def main() -> int:
    """Check every design; print what is wrong and return 1 if anything is."""
    failed = False
    for design_dir in design_folders_made_in_raycrafter():
        for problem in record_problems(design_dir):
            print(f"{design_dir.name}: {problem}", file=sys.stderr)
            failed = True
        if zemax_output_is_stale(design_dir):
            print(f"{design_dir.name}: Zemax output is of another export", file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
