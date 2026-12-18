"""Where each wavelength focuses, for ``make_zemax_reference.py`` (raycrafter #420).

A refractor's objective is made to bring the C and F lines to one focus, and leaves the d line
a little apart from them: its secondary spectrum. This step asks Zemax for those foci in the
exported file, as it is, so that RayCrafter's can be compared with them.

NOT YET RUN IN ZEMAX: written on 2026-12-18 without OpticStudio at hand, from ZOSPy 2.2.0's
stubs of the ZOS-API (``AnalysisIDM.FocalShiftDiagram``, the operands ``AXCL`` and ``EFFL``).
Each part is tried on its own, so a name that is wrong in this OpticStudio fails alone.

Opt-in, in a design's ``zemax_analyses.json`` (and added to a run that exists with
``--only chromatic``)::

    "chromatic": {"reason": "..."}

Written into ``chromatic/``:

``by_wavelength.csv``
    For each of the file's wavelengths (Zemax's number and its length in um): the first-order
    numbers (``EFFL``, ...) and the on-axis whole-beam numbers at the file's image, as the other
    steps write them (``zemax_rays.beam_numbers``); a last row, wavelength 0, has the whole-beam
    numbers of all wavelengths together (Zemax's polychromatic RMS spot and wavefront).
``axial_colour.csv``
    Zemax's ``AXCL`` for every pair of wavelengths: the paraxial distance along the axis between
    their foci (mm, as Zemax signs it).
``focal_shift.txt``, ``focal_shift_curves.csv``
    Zemax's Chromatic Focal Shift plot: each wavelength's paraxial focus from the primary
    wavelength's.
"""

from __future__ import annotations

import itertools
import logging
from typing import Any

from evaluation_tools.from_zemax.zemax_rays import beam_numbers
from evaluation_tools.from_zemax.zemax_settings import CHROMATIC as CHROMATIC_FOLDER
from evaluation_tools.from_zemax.zemax_windows import plain, run_analysis

LOG = logging.getLogger("make_zemax_reference")

POLYCHROMATIC = 0  # Zemax's wavelength number for all wavelengths together


def wavelengths_um(run: Any) -> list[float]:
    """The file's wavelengths (um), in Zemax's order (number 1 first)."""
    wavelengths = run.oss.SystemData.Wavelengths
    return [
        plain(wavelengths.GetWavelength(number).Wavelength)
        for number in range(1, wavelengths.NumberOfWavelengths + 1)
    ]


def do_chromatic(run: Any) -> None:
    """Write ``chromatic/`` for the file open in Zemax (see the module docstring)."""
    lengths_um = run.attempt("chromatic wavelengths", lambda: wavelengths_um(run))
    if not lengths_um:
        return
    LOG.info("==== %s: %d wavelengths", CHROMATIC_FOLDER, len(lengths_um))

    rows = []
    for number, length_um in [*enumerate(lengths_um, start=1), (POLYCHROMATIC, None)]:
        numbers = run.attempt(
            f"chromatic wavelength {number}",
            lambda number=number: beam_numbers(run, 0.0, 0.0, number),
        )
        rows.append({"wavelength": number, "wavelength_um": length_um, **(numbers or {})})
    # The same columns in every row, should one wavelength's numbers have failed.
    columns = list(dict.fromkeys(key for row in rows for key in row))
    rows = [{column: row.get(column) for column in columns} for row in rows]
    run.attempt(
        "chromatic by_wavelength.csv",
        lambda: run.write_csv(f"{CHROMATIC_FOLDER}/by_wavelength.csv", rows),
    )

    pairs = []
    for first, second in itertools.combinations(range(1, len(lengths_um) + 1), 2):
        value = run.attempt(
            f"chromatic AXCL {first} {second}",
            lambda first=first, second=second: run.operand("AXCL", first, second, 0.0),
        )
        pairs.append(
            {
                "wavelength_1": first,
                "wavelength_1_um": lengths_um[first - 1],
                "wavelength_2": second,
                "wavelength_2_um": lengths_um[second - 1],
                "axcl_mm": value,
            }
        )
    if pairs:
        run.attempt(
            "chromatic axial_colour.csv",
            lambda: run.write_csv(f"{CHROMATIC_FOLDER}/axial_colour.csv", pairs),
        )

    run.attempt(
        "chromatic focal shift",
        lambda: run_analysis(run, f"{CHROMATIC_FOLDER}/focal_shift", "FocalShiftDiagram", {}),
    )
