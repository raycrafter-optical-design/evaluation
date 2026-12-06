"""Compare a black-box lens's surrogate, in Optiland, with our own Zemax run of the box (#33).

Run on any computer, from the repository root::

    uv run python -m evaluation_tools.blackbox.compare_zemax designs/blackbox/SL50-2P2

The comparison is ``from_zemax/compare_optiland.py``'s, quantity by quantity, with the Optiland
system built by ``surrogate_system.py`` (Zemax's surfaces, the surrogate on the box) instead of
read from a ``.zmx``. It writes ``optiland_analysis/zemax_comparison.json`` and its figures, and
adds to the JSON:

``surrogate``
    Which surrogate file made the numbers (its name, SHA-256 and wavelengths) and its
    ``fit_checks``.
``vendor_files``
    What Optiland does with the vendor's own lens file, the file as authored: it has no black-box
    surface, so it is expected to refuse it. The files are the lens file in the vendor's archive
    (read without Zemax, ``from_zemax/zar_file.py``) and any loose ``.zmx`` the vendor offers, in
    the design's git-ignored ``vendor/``. Without the archive (a fresh clone) the earlier run's
    records are kept (``vendor_records``), or, if there are none, a record that the file was not
    checked: the failure of the file as authored must not drop off the page.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import warnings
from pathlib import Path
from typing import Any

from evaluation_tools.blackbox import surrogate_file, surrogate_system
from evaluation_tools.from_zemax import compare_optiland, zar_file
from evaluation_tools.from_zemax.zemax_settings import SETTINGS_FILE

COMPARISON = Path("optiland_analysis") / "zemax_comparison.json"
README = Path("optiland_analysis") / "README.md"


def vendor_files_in_optiland(design_dir: Path) -> list[dict[str, Any]]:
    """Load each vendor lens file of the design in Optiland as released.

    Returns
    -------
    list of dict
        The archive's lens file first (if the archive is at hand), then each loose ``.zmx`` in
        ``vendor/``: ``file`` (its name), whether it is the one in the archive (``in_archive``),
        whether it is the design's own file where there is no archive
        (``is_the_design_file``), and ``refused`` (Optiland's message) or ``loaded`` (True).
    """
    settings = json.loads((design_dir / SETTINGS_FILE).read_text(encoding="utf-8"))
    records = []
    archive = design_dir / settings.get("zar", "")
    if "zar" in settings and archive.is_file():
        lens = zar_file.read_archive(archive)[settings["zmx"]]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / settings["zmx"]
            path.write_bytes(lens)
            records.append({"file": path.name, "in_archive": True} | optiland_verdict(path))
    own_file = design_dir / settings["zmx"] if "zbb" in settings else None
    for path in sorted((design_dir / "vendor").glob("*")):
        if path.suffix.lower() == ".zmx":
            # A design with no archive (``zbb``) has its lens file loose: that is the file as
            # authored, not an extra download
            record = {"file": path.name, "in_archive": False} | optiland_verdict(path)
            if own_file is not None and path == own_file:
                record["is_the_design_file"] = True
            records.append(record)
    return records


def has_design_file(record: dict[str, Any]) -> bool:
    """Whether a ``vendor_files`` record is of the lens file the design is made from: the one in
    its archive, or its own loose file (a design with no archive)."""
    return bool(record["in_archive"] or record.get("is_the_design_file"))


def vendor_records(
    design_dir: Path, found: list[dict[str, Any]], earlier: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """The ``vendor_files`` to write: ``found`` by this run, unless the archive was not at hand.

    Parameters
    ----------
    design_dir : pathlib.Path
        The design folder (for the lens file's name in ``zemax_analyses.json``).
    found : list of dict
        ``vendor_files_in_optiland`` of this run.
    earlier : list of dict
        ``vendor_files`` of the comparison being replaced (empty if none).

    Returns
    -------
    list of dict
        ``found`` if it has the archive's lens file; otherwise the earlier records, each marked
        ``kept_from_earlier_run``; otherwise one record of the lens file, ``not_checked``.
    """
    if any(has_design_file(record) for record in found):
        return found
    if earlier:
        return [record | {"kept_from_earlier_run": True} for record in earlier]
    settings = json.loads((design_dir / SETTINGS_FILE).read_text(encoding="utf-8"))
    # The archive may be another design's (a box in a system uses its box's): name it as given
    if "zbb" in settings:  # loose files, no archive
        lens = os.path.normpath(Path(design_dir.name) / settings["zmx"])
        reason = f"the vendor's file {lens} is not there (it is not in git)"
        return [
            {
                "file": Path(settings["zmx"]).name,
                "in_archive": False,
                "is_the_design_file": True,
                "not_checked": reason,
            }
        ]
    archive = os.path.normpath(Path(design_dir.name) / settings.get("zar", "vendor/"))
    reason = f"the vendor's archive {archive} is not there (it is not in git)"
    return [{"file": settings.get("zmx", "?"), "in_archive": True, "not_checked": reason}]


def optiland_verdict(path: Path) -> dict[str, Any]:
    """``{"refused": message}`` if Optiland refuses the lens file, else ``{"loaded": True}``."""
    from optiland.fileio import load_zemax_file

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            load_zemax_file(str(path))
    except Exception as error:  # noqa: BLE001 (any refusal is the result)
        return {"refused": f"{type(error).__name__}: {str(error).splitlines()[0][:160]}"}
    return {"loaded": True}


def fit_checks(surrogate: surrogate_file.Surrogate) -> dict[str, Any]:
    """How well the surrogate reproduces Zemax's rays, from its file (the fit's own checks).

    ``worst_held_out_rays`` is, over the wavelengths, the largest error on test rays held out of
    the fit: ``sampled`` (the whole domain) and ``lens_file`` (the beam and fields of the vendor's
    file), as ``image_max_mm`` and ``path_max_waves``. ``transfer_order``, ``interpolation_leave_one_out`` and
    ``zemax_reference_rays`` are as ``fit_blackbox.py`` wrote them, where it did.
    """
    worst: dict[str, dict[str, float]] = {}
    for entry in surrogate.wavelengths:
        for part, errors in entry.fit_error.items():
            for name in ("image_max_mm", "path_max_waves"):
                if name in errors:
                    found = worst.setdefault(part, {})
                    found[name] = max(found.get(name, 0.0), float(errors[name]))
    checks: dict[str, Any] = {"worst_held_out_rays": worst}
    for name in ("transfer_order", "interpolation_leave_one_out", "zemax_reference_rays"):
        if name in surrogate.source:
            checks[name] = surrogate.source[name]
    return checks


def surrogate_record(path: Path) -> dict[str, Any]:
    """Which surrogate made the numbers, and how well it fits Zemax's rays."""
    surrogate = surrogate_file.read(path)
    wavelengths = [entry.um for entry in surrogate.wavelengths]
    return {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "name": surrogate.name,
        "provenance": surrogate.provenance,
        "wavelengths_um": [min(wavelengths), max(wavelengths)],
        "sampled_wavelengths": len(wavelengths),
        "fit_checks": fit_checks(surrogate),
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
    path = design_dir / COMPARISON
    earlier = []
    if path.exists():
        earlier = json.loads(path.read_text(encoding="utf-8")).get("vendor_files", [])
    compare_optiland.main(design_dir, loader=surrogate_system.loader(surrogates))
    results = json.loads(path.read_text(encoding="utf-8"))
    results["surrogate"] = surrogate_record(surrogate)
    found = vendor_files_in_optiland(design_dir)
    results["vendor_files"] = vendor_records(design_dir, found, earlier)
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
