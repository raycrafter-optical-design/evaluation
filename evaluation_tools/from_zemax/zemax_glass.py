"""What the Zemax run does about a design's glasses and ignored surfaces.

The parts that read or change a file's text need no Zemax; ``write_glass_indices`` is handed
the run and asks it. Only the standard library is imported.
"""

from __future__ import annotations

import codecs
import re
import tempfile
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax import zemax_inserted_surfaces as inserted_surfaces

_SURFACE = re.compile(r"^SURF\s+(\d+)")
# GLAS ___BLANK 1 0 nd Vd dPgF ...: the last of these is the partial dispersion offset.
_MODEL_GLASS_OFFSET = re.compile(r"^(\s*GLAS\s+___BLANK(?:\s+\S+){4}\s+)(\S+)", re.MULTILINE)


def zmx_text(content: bytes) -> str:
    """A ZMX file's text: Zemax writes UTF-16 with a byte order mark, others UTF-8."""
    is_utf16 = content.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    return content.decode("utf-16" if is_utf16 else "utf-8-sig")


def ignored_surfaces(content: bytes) -> list[int]:
    """The surfaces a file sets Zemax to ignore: those whose ``HIDE`` line has 1 as its sixth
    number. That this is the flag was inferred from a file (raycrafter #182); the run records it
    beside what Zemax says, so that it can be checked."""
    ignored, surface = [], None
    for line in zmx_text(content).splitlines():
        match = _SURFACE.match(line)
        if match:
            surface = int(match.group(1))
        words = line.split()
        if surface is not None and words[:1] == ["HIDE"] and words[6:7] == ["1"]:
            ignored.append(surface)
    return ignored


def without_partial_dispersion(content: bytes) -> bytes:
    """The file with the partial dispersion offset of every model glass set to 0, as UTF-16.

    Raises
    ------
    ValueError
        If the file has no model glass.
    """
    text, count = _MODEL_GLASS_OFFSET.subn(r"\g<1>0", zmx_text(content))
    if count == 0:
        raise ValueError("the file has no model glass")
    return text.encode("utf-16")


def glass_index_rows(run: Any, wavelengths_um: list[float]) -> list[dict[str, Any]]:
    """The index Zemax has after every surface of the loaded system, at each wavelength.

    The wavelengths are added to the system, which is therefore not to be used or saved
    afterwards.

    Raises
    ------
    RuntimeError
        If Zemax does not hold a wavelength as given.
    """
    table = run.oss.SystemData.Wavelengths
    numbers = []
    for wavelength_um in wavelengths_um:
        table.AddWavelength(float(wavelength_um), 1.0)
        number = table.NumberOfWavelengths
        held = table.GetWavelength(number).Wavelength
        if abs(held - wavelength_um) > 1e-9:
            raise RuntimeError(f"wavelength {number} is {held} um, not {wavelength_um}")
        numbers.append((number, wavelength_um))
    return [
        {
            "surface": surface,
            "wavelength_um": wavelength_um,
            "index": run.operand("INDX", surface, number),
        }
        for surface in range(run.oss.LDE.NumberOfSurfaces - 1)
        for number, wavelength_um in numbers
    ]


def write_glass_indices(run: Any, source: Path, folder: str) -> None:
    """Write ``glass_indices.csv`` for the wavelengths the settings name under
    ``index_wavelengths_um``; for a file with a model glass, also
    ``glass_indices_without_dpgf.csv``, with its partial dispersion offset set to 0."""
    wavelengths_um = run.settings["index_wavelengths_um"]
    files = {"glass_indices": source.read_bytes()}
    if "___BLANK" in zmx_text(files["glass_indices"]):
        files["glass_indices_without_dpgf"] = without_partial_dispersion(files["glass_indices"])
    # Zemax writes files beside the one it loads, so each copy is loaded from a folder of its
    # own, kept out of the output.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        for name, content in files.items():
            copy = Path(scratch) / f"{name}.zmx"
            copy.write_bytes(content)
            try:
                run.oss.load(copy.resolve())
                # the indices of the glasses of lenses inserted behind a black box, too
                inserted_surfaces.apply(run)
                run.write_csv(f"{folder}/{name}.csv", glass_index_rows(run, wavelengths_um))
            finally:
                run.oss.new()  # let go of the file
