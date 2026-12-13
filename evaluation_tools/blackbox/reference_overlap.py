"""Two Zemax reference runs of one lens, compared at the field they have in common.

``Cousa_wide_field`` repeats ``Cousa``'s own-fields run at 3 deg (and adds 4 and 5 deg), with the
same settings, so that what it adds can be trusted as comparable: Zemax's numbers at 3 deg must be
the ones already in ``Cousa/Zemax_reference_output``. This reads a field's folder from both runs
and compares every number: the columns of each ``.csv`` that are numbers, and the numbers on the
lines of each ``.txt`` that name no file, date, title or field (those lines differ by design: the
shared field has another number in the second run, and Zemax's text carries the day).

The limit is a relative difference of ``TOLERANCE`` of the file's largest value: the same Zemax
on the same file is deterministic, so any real difference is far above it, while it allows the
last printed digit of a text file.

Run it on the Mac after the run is copied in::

    uv run python -m evaluation_tools.blackbox.reference_overlap Cousa Cousa_wide_field +3_deg
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

DESIGNS_FOLDER = Path(__file__).resolve().parents[2] / "designs" / "blackbox"
OWN_FIELDS = Path("Zemax_reference_output") / "own_fields"
TOLERANCE = 1e-6  # of the file's largest absolute value
NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
HEADER_WORDS = ("file", "date", "title", "time", "field", "version")


def csv_numbers(path: Path) -> list[float]:
    """Every cell of a CSV that is a number, row by row (text cells are skipped)."""
    values: list[float] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in list(csv.reader(handle))[1:]:
            for cell in row:
                try:
                    values.append(float(cell))
                except ValueError:
                    continue
    return values


def text_numbers(path: Path) -> list[float]:
    """The numbers on the lines of a Zemax text file that name no file, date or field."""
    values: list[float] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(word in line.lower() for word in HEADER_WORDS):
            continue
        values += [float(token) for token in NUMBER.findall(line)]
    return values


def file_difference(first: Path, second: Path) -> float | str:
    """The largest difference between two files' numbers, relative to the largest value.

    Returns a message instead if the two hold a different count of numbers.
    """
    read = csv_numbers if first.suffix == ".csv" else text_numbers
    one, two = read(first), read(second)
    if len(one) != len(two):
        return f"{len(one)} numbers against {len(two)}"
    if not one:
        return 0.0
    scale = max(max(abs(value) for value in one), 1e-300)
    return max(abs(a - b) for a, b in zip(one, two)) / scale


def compare_field(
    first_design: str, second_design: str, field: str
) -> list[tuple[str, float | str]]:
    """Every file of ``field_<field>`` that both designs' runs hold, with its difference.

    Parameters
    ----------
    first_design, second_design : str
        Design folders under ``designs/blackbox/``.
    field : str
        The shared field's folder suffix, as Zemax's files are named (``"+3_deg"``).

    Raises
    ------
    FileNotFoundError
        If a run, or the field's folder in it, is missing, or the two hold different files.
    """
    folders = [
        DESIGNS_FOLDER / name / OWN_FIELDS / f"field_{field}"
        for name in (first_design, second_design)
    ]
    for folder in folders:
        if not folder.is_dir():
            raise FileNotFoundError(f"{folder} is missing: has the run been copied in?")
    first_names, second_names = ({path.name for path in folder.iterdir()} for folder in folders)
    if first_names != second_names:
        raise FileNotFoundError(
            f"the runs' files differ: only in the first {sorted(first_names - second_names)}, "
            f"only in the second {sorted(second_names - first_names)}"
        )
    names = sorted(first_names)
    return [(name, file_difference(folders[0] / name, folders[1] / name)) for name in names]


def main(arguments: list[str]) -> int:
    """Print each file's difference and a verdict; the exit status is 1 on a failure."""
    if len(arguments) != 3:
        print(__doc__)
        return 2
    results = compare_field(*arguments)
    failed = [name for name, value in results if isinstance(value, str) or value > TOLERANCE]
    for name, value in results:
        shown = value if isinstance(value, str) else f"{value:.2e}"
        print(f"{'FAIL' if name in failed else 'ok  '} {name}: {shown}")
    bad = bool(failed) or not results
    print(
        f"{'OVERLAP FAIL' if bad else 'OVERLAP PASS'}: {len(results)} files, "
        f"limit {TOLERANCE:g} of the largest value"
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
