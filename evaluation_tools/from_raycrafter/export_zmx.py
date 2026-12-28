"""Export designs made in RayCrafter as ``.zmx``, and check that the exports are current.

Usage (from the repository root)::

    uv run python -m evaluation_tools.from_raycrafter.export_zmx             # export every design
    uv run python -m evaluation_tools.from_raycrafter.export_zmx <name> ...  # export only these
    uv run python -m evaluation_tools.from_raycrafter.export_zmx --check     # write nothing

RayCrafter does the exporting. The ``.zmx`` goes beside the ``.raycrafter``, under the same name,
with ``zmx_export.json`` (see ``export_record.py``).

A design whose export has not changed is left alone. If it has, and Zemax has been run on the old
one, the old export, its record, its Zemax output and layout pictures are first moved to
``superseded/<commit>_<fingerprint>/``: a Zemax output is only of the file it was made from. They stay
there, as the sign that a new export waits for Zemax, until ``compare_zemax.py`` has compared the
new run (``replaced_runs.py``).
"""

from __future__ import annotations

import argparse
import math
import re
import tempfile
import warnings
from pathlib import Path

from optiland.paraxial_path import ParaxialDomainWarning
from raycrafter import Bench

from evaluation_tools.designs import load_json, single_file
from evaluation_tools.from_raycrafter import black_box_export
from evaluation_tools.from_raycrafter.export_record import (
    RECORD_FILE,
    ZEMAX_OUTPUT_FOLDER,
    design_folders_made_in_raycrafter,
    fingerprint,
    record_problems,
    write_record,
    zemax_output_is_stale,
)
from evaluation_tools.from_raycrafter.folds import LAYOUTS_FOLDER
from evaluation_tools.versions import versions

SUPERSEDED_FOLDER = "superseded"
# What a ZMX file cannot hold that changes nothing optical: a RayCrafter warning that lists only
# these is expected. Anything else it says it left out is not.
COSMETIC_LEFT_OUT = [
    "- the fields' colours",
    "- the number of rays drawn for each field",
    "- the names given to elements (only mirrors keep theirs, in plain ASCII)",
    "- the tolerances",
    "- which gaps are locked",
    "- the open apertures (they block no light, so the file has no surface there)",
    "- which side of the axis each field is on (the design is the same on both sides, so only the "
    "size of each angle or height is written, once)",
]
NUMBER_TOLERANCE = 1e-10  # relative; another platform rounds the last digits differently


def export_text(project: Path) -> str:
    """What RayCrafter writes as the ``.zmx`` of a project, with plain line endings.

    RayCrafter's warning of what the file leaves out is passed on, unless it lists only what is
    cosmetic or what the project's ``design.json`` expects (``export_leaves_out``).
    """
    description = project.parent / "design.json"
    settings = load_json(description) if description.exists() else {}
    expected = settings.get("export_leaves_out", [])
    # A flat window has no focal length: RayCrafter's check for an afocal output divides by its
    # zero power (numpy's warning). A design that has one says so, and only that is let through.
    expected_numpy = settings.get("export_expected_numpy_warnings", [])
    # A tilted plate: RayCrafter's export reads first-order values (the afocal check, the exit
    # pupil), which Optiland warns take the plate as straight (raycrafter #425). Only a design
    # with a tilted plate says it expects this.
    expects_first_order_warning = bool(settings.get("export_expected_first_order_warning"))
    bench = Bench(empty=True)
    bench.load_project(project)

    def written(to_export: Bench) -> str:
        with tempfile.TemporaryDirectory() as folder:
            exported = Path(folder) / "export.zmx"
            with warnings.catch_warnings(record=True) as raised:
                warnings.simplefilter("always")
                to_export.save_zmx(exported)
            for warning in raised:
                if str(warning.message) in expected_numpy:
                    continue
                if expects_first_order_warning and issubclass(
                    warning.category, ParaxialDomainWarning
                ):
                    continue
                if not only_expected(str(warning.message), expected):
                    warnings.warn(warning.message, warning.category, stacklevel=3)
            return exported.read_text(encoding="utf-8")  # reading makes line endings plain

    if black_box_export.black_boxes(bench):  # RayCrafter refuses a box: see that module
        return black_box_export.export_with_boxes(bench, written)
    return written(bench)


def only_expected(message: str, expected: list[str] | None = None) -> bool:
    """Whether a warning of RayCrafter's export lists nothing left out but what is cosmetic, or
    what the design says it expects to be."""
    left_out = [line.strip() for line in message.splitlines() if line.strip().startswith("- ")]
    allowed = COSMETIC_LEFT_OUT + (expected or [])
    return bool(left_out) and all(item in allowed for item in left_out)


def same_export(first: str, second: str) -> bool:
    """Whether two exports are the same file, but for rounding in the last digits of numbers."""
    first_lines, second_lines = first.splitlines(), second.splitlines()
    if len(first_lines) != len(second_lines):
        return False
    for first_line, second_line in zip(first_lines, second_lines):
        first_words, second_words = first_line.split(), second_line.split()
        if len(first_words) != len(second_words):
            return False
        if not all(map(_same_word, first_words, second_words)):
            return False
    return True


def _same_word(first: str, second: str) -> bool:
    if first == second:
        return True
    try:
        return math.isclose(float(first), float(second), rel_tol=NUMBER_TOLERANCE)
    except ValueError:
        return False


def export_problems(design_dir: Path) -> list[str]:
    """Everything that says the ``.zmx`` is not what this RayCrafter makes of the design."""
    problems = record_problems(design_dir)
    if problems:
        return problems
    record = load_json(design_dir / RECORD_FILE)
    present = (design_dir / record["zmx"]).read_text(encoding="utf-8")
    if not same_export(present, export_text(design_dir / record["raycrafter"])):
        problems.append("this RayCrafter writes a different .zmx: export it again")
    return problems


def pinned_versions() -> dict[str, str]:
    """The versions in use.

    Raises
    ------
    SystemExit
        If RayCrafter is not at a clean commit, as nobody could then make the export again.
    """
    in_use = versions()
    if not re.fullmatch(r"[0-9a-f]{40}", in_use["raycrafter_commit"]):
        raise SystemExit(f"RayCrafter is not at a pinned commit: {in_use['raycrafter_commit']}")
    return in_use


def set_old_export_aside(design_dir: Path) -> Path:
    """Move an export that Zemax was run on, its record, the Zemax output and the pictures of
    Zemax's layout (which are of that export too) to ``superseded/``."""
    record = load_json(design_dir / RECORD_FILE)
    name = f"{record['versions']['raycrafter_commit'][:8]}_{record['zmx_sha256'][:8]}"
    folder = design_dir / SUPERSEDED_FOLDER / name
    folder.mkdir(parents=True)
    for moved in (record["zmx"], RECORD_FILE, ZEMAX_OUTPUT_FOLDER, LAYOUTS_FOLDER):
        if (design_dir / moved).exists():  # the layouts only of folded designs, once saved
            (design_dir / moved).rename(folder / moved)
    return folder


def export_design(design_dir: Path) -> str:
    """Export one design if its export is not current; return what was done."""
    if not export_problems(design_dir):
        return "unchanged"
    in_use = pinned_versions()
    project = single_file(design_dir, ".raycrafter")
    text = export_text(project)  # before anything is moved: it may fail
    record_path = design_dir / RECORD_FILE
    zmx = project.with_suffix(".zmx")

    done = "exported"
    if record_path.exists() and (design_dir / ZEMAX_OUTPUT_FOLDER).exists():
        record = load_json(record_path)
        old_zmx = design_dir / record["zmx"]
        if not old_zmx.exists() or fingerprint(old_zmx) != record["zmx_sha256"]:
            raise SystemExit(
                f"{design_dir.name}: Zemax was run, but {old_zmx.name} is no longer the file that "
                "was exported. Restore it from git first."
            )
        if not same_export(text, old_zmx.read_text(encoding="utf-8")):
            done = f"exported; the old export is in {set_old_export_aside(design_dir)}"
        else:
            # Only the project's text differs: keep the very file Zemax was run on.
            text = old_zmx.read_text(encoding="utf-8")
            done = "record updated: the export is the same"
    zmx.write_text(text, encoding="utf-8", newline="\n")
    write_record(project, zmx, in_use)
    return done


def main() -> int:
    """Run the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("designs", nargs="*", help="design folders; every one if none is named")
    parser.add_argument("--check", action="store_true", help="only check; write nothing")
    options = parser.parse_args()

    folders = design_folders_made_in_raycrafter()
    unknown = set(options.designs) - {folder.name for folder in folders}
    if unknown:
        raise SystemExit(f"no such design: {', '.join(sorted(unknown))}")
    if options.designs:
        folders = [folder for folder in folders if folder.name in options.designs]

    failed = False
    for design_dir in folders:
        if options.check:
            problems = export_problems(design_dir)
            if zemax_output_is_stale(design_dir):
                problems.append("the Zemax output is of another export")
            failed = failed or bool(problems)
            print(f"{design_dir.name}: {'; '.join(problems) or 'current'}")
        else:
            print(f"{design_dir.name}: {export_design(design_dir)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
