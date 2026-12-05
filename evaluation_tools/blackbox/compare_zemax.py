"""Compare a black-box lens's surrogate, in Optiland, with our own Zemax run of the box (#33).

Run on any computer, from the repository root::

    uv run python -m evaluation_tools.blackbox.compare_zemax designs/blackbox/SL50-2P2

The comparison is ``from_zemax/compare_optiland.py``'s, quantity by quantity, with the Optiland
system built by ``surrogate_system.py`` (Zemax's surfaces, the surrogate on the box) instead of
read from a ``.zmx``. It writes ``optiland_analysis/zemax_comparison.json`` and its figures, and
adds to the JSON:

``surrogate``
    Which surrogate file made the numbers (its name, SHA-256 and wavelengths).
``vendor_file``
    What Optiland does with the vendor's own lens file, the file as authored: it has no black-box
    surface, so it is expected to refuse it. The files are the ``.zmx`` in the design's
    git-ignored ``vendor/`` (``make_zemax_reference.py`` leaves a copy of the archive's there
    when it unpacks it; a vendor's loose download may be there too); without one nothing is
    recorded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import warnings
from pathlib import Path
from typing import Any

from evaluation_tools.blackbox import surrogate_file, surrogate_system
from evaluation_tools.from_zemax import compare_optiland
from evaluation_tools.from_zemax.zemax_settings import SETTINGS_FILE

COMPARISON = Path("optiland_analysis") / "zemax_comparison.json"
README = Path("optiland_analysis") / "README.md"


def vendor_files_in_optiland(design_dir: Path) -> list[dict[str, Any]]:
    """Load each vendor lens file of the design in Optiland as released.

    Returns
    -------
    list of dict
        For each ``.zmx`` in ``vendor/`` (none if there is none): ``file`` (its name), whether it
        is the one in the archive (``in_archive``), and ``refused`` (Optiland's message) or
        ``loaded`` (True).
    """
    from optiland.fileio import load_zemax_file

    settings = json.loads((design_dir / SETTINGS_FILE).read_text(encoding="utf-8"))
    records = []
    for path in sorted((design_dir / "vendor").glob("*")):
        if path.suffix.lower() != ".zmx":
            continue
        record: dict[str, Any] = {"file": path.name, "in_archive": path.name == settings["zmx"]}
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                load_zemax_file(str(path))
        except Exception as error:  # noqa: BLE001 (any refusal is the result)
            record["refused"] = f"{type(error).__name__}: {str(error).splitlines()[0][:160]}"
        else:
            record["loaded"] = True
        records.append(record)
    return records


def surrogate_record(path: Path) -> dict[str, Any]:
    """Which surrogate made the numbers."""
    surrogate = surrogate_file.read(path)
    wavelengths = [entry.um for entry in surrogate.wavelengths]
    return {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "name": surrogate.name,
        "provenance": surrogate.provenance,
        "wavelengths_um": [min(wavelengths), max(wavelengths)],
        "sampled_wavelengths": len(wavelengths),
    }


def write_readme(design_dir: Path) -> None:
    """List every file of ``optiland_analysis/``, as the repository's rule asks."""
    folder = design_dir / "optiland_analysis"
    files = sorted(
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if path.is_file() and path.name != "README.md"
    )
    lines = [
        f"# Surrogate in Optiland: {design_dir.name}",
        "",
        "Written by `python -m evaluation_tools.blackbox.compare_zemax`: the black box's "
        "surrogate (`evaluation_tools/blackbox/`), as one surface of an Optiland system with "
        "Zemax's other surfaces, compared with `../Zemax_reference_output/`. Not the vendor's "
        "file: Optiland cannot read a black box (`vendor_files` in the JSON).",
        "",
        "| File | What |",
        "|---|---|",
    ]
    what = {
        "zemax_comparison.json": "both tools' numbers side by side, the surrogate used, and "
        "what Optiland does with the vendor's files",
    }
    for name in files:
        description = what.get(name, "figure (see the design's page)")
        lines.append(f"| `{name}` | {description} |")
    (design_dir / README).write_text("\n".join(lines) + "\n", encoding="utf-8")


def compare(design_dir: Path, surrogates: Path = surrogate_system.SURROGATES) -> Path:
    """Write the comparison of one black-box design; return the JSON's path."""
    surrogate = surrogate_system.surrogate_path(design_dir, surrogates)
    compare_optiland.main(design_dir, loader=surrogate_system.loader(surrogates))
    path = design_dir / COMPARISON
    results = json.loads(path.read_text(encoding="utf-8"))
    results["surrogate"] = surrogate_record(surrogate)
    vendor = vendor_files_in_optiland(design_dir)
    if vendor:
        results["vendor_files"] = vendor
    path.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    write_readme(design_dir)
    return path


def main() -> None:
    """Run the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("designs", nargs="+", type=Path, help="designs/blackbox/<lens> folders")
    parser.add_argument(
        "--surrogates",
        type=Path,
        default=surrogate_system.SURROGATES,
        help="the folder of the surrogate files, <lens>.json",
    )
    arguments = parser.parse_args()
    for design_dir in arguments.designs:
        print("wrote", compare(design_dir, arguments.surrogates))


if __name__ == "__main__":
    main()
