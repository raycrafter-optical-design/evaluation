"""The two multi-configuration files of raycrafter #524, so that they can be made again.

RayCrafter imports one configuration of a Zemax file, chosen by the user
(``Bench.from_zmx(path, configuration=k)``): it writes that configuration's values of the
multi-configuration editor (MCE) into the file's text before reading it. Only ``THIC`` and
``SDIA`` rows had been seen in real files; the other operands' rows were written from a
hand-made file. These two files use, between them, every operand the import writes, so that a
Zemax run shows whether Zemax reads each row as RayCrafter does, and Zemax's own saved copy
shows how Zemax writes each:

- ``configurations_two_lenses``: Thorlabs' AC254-100-A, then an LA1509-A whose gap, bending,
  conic constant, glass and semi-diameter change, under beams whose aperture, field angles (one
  of them in x) and wavelength change. Operands ``THIC`` (the gap is split by a dummy surface
  that picks up its thickness, ``PZUP``), ``CRVT``, ``CONN``, ``GLSS``, ``SDIA``, ``APER``,
  ``XFIE``, ``YFIE`` and ``WAVE``.
- ``configurations_tilted_model_glass_plate``: the AC254-100-A, then a 2 mm plate of a model
  glass turned about x in the converging light, whose tilt, index and Abbe number change.
  Operands ``PRAM`` (the plate's tilt, and the return break's decentre; the return break's tilt
  picks up the plate's, ``PPAR``), ``MIND``, ``MABB`` and ``THIC``.

Each file is RayCrafter's Save ZMX of the first configuration's bench, with the pickups and the
editor's rows added here (``with_configurations``), in the row format of RayCrafter's own scan
exports, which Zemax has read (``galvo_mid_path_4f``). Each configuration's image distance is
RayCrafter's best focus of that configuration. Neither file has been opened in Zemax before its
run: that is the check (``zemax_analyses.md`` of each design; ``configuration_import.py``
compares).

Run from the repository root to write the two ``.zmx`` (only a person changes a design's file
after Zemax has been run on it)::

    uv run python -m evaluation_tools.from_zemax.configuration_designs
"""

from __future__ import annotations

import math
import re
import tempfile
import warnings
from dataclasses import dataclass, field
from pathlib import Path

from raycrafter.api import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_ZEMAX = REPO_ROOT / "designs" / "from_zemax"
CONFIGURATIONS = 3
FOCUS_ROUNDING_DECIMALS = 3  # mm: each image distance is written to a micrometre


@dataclass
class Row:
    """One operand of the multi-configuration editor: its name, first and second arguments
    (a surface, field or wavelength number; ``PRAM``'s parameter number) and its value in
    each configuration (a number, or a glass name)."""

    operand: str
    first: int
    values: list[float | str]
    second: int = 0


@dataclass
class MultiConfigurationDesign:
    """A design's first-configuration bench, the edits made to its exported text, the rows of
    its editor and the surface whose thickness is the image distance."""

    name: str
    bench: Bench
    rows: list[Row]
    image_gap_surface: int
    text_edits: list[tuple[str, str]] = field(default_factory=list)


def row_lines(row: Row) -> list[str]:
    """The editor's lines of one operand, one per configuration, as RayCrafter's scan export
    writes them (``OP  first  configuration  value 0 second 0 1 1 1 0 0 "" 0``)."""
    lines = []
    for configuration, value in enumerate(row.values, start=1):
        text = value if isinstance(value, str) else f"{value:.12E}"
        lines.append(
            f"{row.operand} {row.first:3d} {configuration:3d} {text} 0 {row.second} 0 1 1 "
            '1.000000000000E+00 0.000000000000E+00 0 "" 0'
        )
    return lines


def with_configurations(text: str, design: MultiConfigurationDesign) -> str:
    """The exported text with the design's edits made and its editor (``MNUM``, saved in
    configuration 1) appended."""
    for old, new in design.text_edits:
        if text.count(old) != 1:
            raise ValueError(f"{design.name}: {old!r} is not in the export exactly once")
        text = text.replace(old, new)
    for row in design.rows:  # the surfaces hold configuration 1, the one the file is saved in
        if row.operand == "THIC":
            text = with_thickness(text, row.first, float(row.values[0]))
    lines = [f"MNUM {CONFIGURATIONS} 1"]
    for row in design.rows:
        if len(row.values) != CONFIGURATIONS:
            raise ValueError(f"{design.name}: {row.operand} {row.first} has {len(row.values)}")
        lines += row_lines(row)
    return text.rstrip("\n") + "\n" + "\n".join(lines) + "\n"


def with_thickness(text: str, surface: int, thickness_mm: float) -> str:
    """The text with a surface's thickness (its ``DISZ`` line) set."""
    blocks = re.split(r"(?m)^(?=SURF \d+\n)", text)
    for index, block in enumerate(blocks):
        if block.startswith(f"SURF {surface}\n"):
            blocks[index], count = re.subn(
                r"(?m)^  DISZ \S+$", f"  DISZ {thickness_mm!r}", block, count=1
            )
            if count == 1:
                return "".join(blocks)
    raise ValueError(f"surface {surface} has no thickness line")


def exported_text(bench: Bench) -> str:
    """What RayCrafter's Save ZMX writes for the bench."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "design.zmx"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            bench.save_zmx(path)
        return path.read_text(encoding="utf-8")


def focus_each_configuration(design: MultiConfigurationDesign) -> None:
    """Set each configuration's image distance (the image gap's ``THIC`` row) to RayCrafter's
    best focus of that configuration, as RayCrafter imports it."""
    image_row = next(
        row for row in design.rows if (row.operand, row.first) == ("THIC", design.image_gap_surface)
    )
    text = with_configurations(exported_text(design.bench), design)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "design.zmx"
        path.write_text(text, encoding="utf-8")
        for configuration in range(1, CONFIGURATIONS + 1):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                bench = Bench.from_zmx(path, configuration=configuration)
                imported_z_mm = bench.image_z_mm
                focus_z_mm = bench.autofocus()
            gap_mm = image_row.values[configuration - 1] + focus_z_mm - imported_z_mm
            image_row.values[configuration - 1] = round(gap_mm, FOCUS_ROUNDING_DECIMALS)


def two_lenses() -> MultiConfigurationDesign:
    """``configurations_two_lenses`` (module docstring)."""
    bench = Bench(empty=True)
    bench.add_lens("AC254-100-A", front_z_mm=20.0)
    bench.add_lens("LA1509-A", front_z_mm=50.0)
    bench.set_field(0, diameter_mm=10.0, angle_deg=0.0, wavelength_nm=587.6)
    bench.add_field(angle_deg=1.0)
    bench.add_field(angle_deg=2.0)
    bench.set_image_z(round(bench.autofocus(), FOCUS_ROUNDING_DECIMALS))
    # Surfaces as exported: 1 to 3 the achromat (the stop on 1), 4 and 5 the singlet, 6 the
    # image. A dummy surface goes in at 4 and picks up surface 3's thickness (PZUP), so the gap
    # between the lenses is twice surface 3's: the singlet becomes 5 and 6, the image 7.
    text_edits = [
        ("  DISZ 2.3500000000000000E+01\n", "  DISZ 1.1750000000000000E+01\n"),
        (
            "SURF 4\n  COMM LA1509-A\n",
            "SURF 4\n  COMM gap picks up surface 3\n  TYPE STANDARD\n  CURV 0.0\n"
            "  DISZ 1.1750000000000000E+01\n  PZUP 3 1.0 0.0 0\n"
            "SURF 5\n  COMM LA1509-A\n",
        ),
        ("SURF 5\n  TYPE STANDARD\n  CURV 0.0", "SURF 6\n  TYPE STANDARD\n  CURV 0.0"),
        (
            "SURF 6\n  TYPE STANDARD\n  CURV 0.0000000000000000E+00\n  HIDE 0\n  MIRR 2 1\n"
            "  SLAB 0\n  DISZ 0.0",
            "SURF 7\n  TYPE STANDARD\n  CURV 0.0000000000000000E+00\n"
            "  HIDE 0\n  MIRR 2 1\n  SLAB 0\n  DISZ 0.0",
        ),
    ]
    image_gap_mm = bench.image_z_mm - bench.elements[-1].back_z_mm
    rows = [
        Row("THIC", 3, [11.75, 20.0, 30.0]),
        Row("THIC", 6, [image_gap_mm] * CONFIGURATIONS),
        Row("CRVT", 6, [0.0, -2.0e-3, 4.0e-3]),
        Row("CONN", 5, [0.0, -0.5, -1.0]),
        Row("GLSS", 5, ["N-BK7", "N-SF11", "N-BAF10"]),
        Row("SDIA", 5, [12.7, 11.0, 10.0]),
        Row("APER", 0, [10.0, 8.0, 6.0]),
        Row("XFIE", 2, [0.0, 0.5, 1.0]),
        Row("YFIE", 3, [2.0, 3.0, 1.5]),
        Row("WAVE", 1, [0.5876, 0.55, 0.65]),
    ]
    return MultiConfigurationDesign("configurations_two_lenses", bench, rows, 6, text_edits)


def tilted_model_glass_plate() -> MultiConfigurationDesign:
    """``configurations_tilted_model_glass_plate`` (module docstring)."""
    bench = Bench(empty=True)
    bench.add_lens("AC254-100-A", front_z_mm=20.0)
    bench.set_field(0, diameter_mm=10.0, angle_deg=0.0, wavelength_nm=550.0)
    bench.add_field(angle_deg=1.0)
    bench.add_window(
        front_z_mm=60.0,
        diameter_mm=25.4,
        thickness_mm=2.0,
        refractive_index=1.5168,
        abbe_number=64.17,
    )
    bench.set_plate_tilt(1, 10.0, axis="x")
    bench.set_image_z(round(bench.autofocus(), FOCUS_ROUNDING_DECIMALS))
    return MultiConfigurationDesign("configurations_tilted_model_glass_plate", bench, [], 7, [])


def plate_rows(design: MultiConfigurationDesign, text: str) -> None:
    """The plate design's rows and its return break's pickup, from the exported text: the
    breaks either side of the plate (surfaces 4 and 7) and the plate's front (5)."""
    blocks = re.split(r"(?m)^(?=SURF \d+)", text)
    return_break = next(block for block in blocks if block.startswith("SURF 7\n"))
    image_gap_mm = float(re.search(r"(?m)^\s+DISZ (\S+)", return_break).group(1))
    tilts_deg = [10.0, 20.0, 30.0]
    thickness_mm = 2.0
    # RayCrafter turns the plate about its centre and carries the axis back with the return
    # break's decentre: the plate's thickness times the tangent of its tilt.
    decentres_mm = [thickness_mm * math.tan(math.radians(tilt)) for tilt in tilts_deg]
    old = re.search(r"(?m)^  PARM 3 -10\.0\n", return_break).group(0)
    # The return break's tilt picks up the plate's, times -1 (as zmx_unfold reads a PPAR).
    design.text_edits = [(return_break, return_break.replace(old, old + "  PPAR 3 4 -1.0 0.0 0\n"))]
    design.rows = [
        Row("PRAM", 4, tilts_deg, second=3),
        Row("PRAM", 7, decentres_mm, second=2),
        Row("MIND", 5, [1.5168, 1.6, 1.7]),
        Row("MABB", 5, [64.17, 40.0, 30.0]),
        Row("THIC", 7, [image_gap_mm] * CONFIGURATIONS),
    ]


def build(design: MultiConfigurationDesign) -> str:
    """The design's file: the export, its edits and rows, each image at its focus."""
    if design.name == "configurations_tilted_model_glass_plate":
        plate_rows(design, exported_text(design.bench))
    focus_each_configuration(design)
    return with_configurations(exported_text(design.bench), design)


def main() -> None:
    """Write the two files."""
    for design in (two_lenses(), tilted_model_glass_plate()):
        folder = FROM_ZEMAX / design.name
        folder.mkdir(exist_ok=True)
        (folder / f"{design.name}.zmx").write_text(build(design), encoding="utf-8", newline="\n")
        print(f"{design.name}: written")


if __name__ == "__main__":
    main()
