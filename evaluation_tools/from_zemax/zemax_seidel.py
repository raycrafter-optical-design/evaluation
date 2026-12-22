"""Zemax's Seidel coefficients surface by surface, read finely from the ``seidel.txt`` every run
already writes (the ``seidel`` scan), for the comparison with RayCrafter's ``Bench.seidel``
(raycrafter #381).

The text's first table gives S1 to S5 (SPHA, COMA, ASTI, FCUR, DIST) of each surface in mm, but to
six decimals only, which is the size of the difference a check of 1e-6 mm looks for. Its second
table gives the same in waves, also to six decimals, as the wavefront coefficients

    W040 = S1 / 8,  W131 = S2 / 2,  W222 = S3 / 2,  W220P = S4 / 4,  W311 = S5 / 2   (in waves),

so S in mm follows from it about a thousand times more finely (``WAVE_FACTORS``, with the
wavelength as the system holds it: the header prints it to 4 decimals only), except where a
coefficient reaches 1000 waves, which Zemax prints to three figures (``-1.05E+03``): each term is
taken from whichever table gives it more finely. The two tables agree to their rounding in all 80
``seidel.txt`` files of the runs so far (checked 2026-12-16).

Only the standard library here, so that it can be tested anywhere.
"""

from __future__ import annotations

import re
from typing import Any

TERMS = ("S1", "S2", "S3", "S4", "S5")
# The two colour columns after them in the mm table: axial (CLA) and lateral (CTR) colour, in mm.
# Zemax gives them to six decimals only (its waves table's W020 and W111 are not read).
COLOUR_TERMS = ("CL", "CT")
# S (mm) = factor x wavelength (mm) x the wavefront coefficient (waves) of Zemax's second table,
# in the order of TERMS: W040 = S1 / 8, W131 = S2 / 2, W222 = S3 / 2, W220P = S4 / 4, W311 = S5 / 2.
WAVE_FACTORS = (8.0, 2.0, 2.0, 4.0, 2.0)
_NUMBER = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"


def rounding_of(word: str) -> float:
    """Half a unit of the last place of a number as Zemax prints it: ``0.025000`` is good to
    5e-7, ``-1.05E+03`` (as it prints 1000 and more) to 5."""
    mantissa, _, exponent = word.strip().lower().partition("e")
    decimals = len(mantissa.partition(".")[2])
    return 0.5 * 10.0 ** (int(exponent or 0) - decimals)


def _table(text: str, heading: str) -> list[tuple[str, list[str], str]]:
    """The rows of one table of the window's text: (surface label, numbers as printed, comment).

    The table starts at the line ``heading`` and ends at the first blank line after its header
    row; each row is a label (``STO``, a number, ``IMA`` or ``TOT``), seven numbers and, for a
    surface with one, its comment.
    """
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == heading)
    except StopIteration:
        raise ValueError(f"no table {heading!r} in the Seidel text") from None
    rows = []
    for line in lines[start + 3 :]:  # the heading, a blank line, the column names
        if not line.strip():
            break
        words = [word.strip() for word in line.split("\t")]
        numbers = [word for word in words[1:] if re.fullmatch(_NUMBER, word)]
        comment = words[-1] if not re.fullmatch(_NUMBER, words[-1]) else ""
        rows.append((words[0], numbers, comment))
    if not rows:
        raise ValueError(f"the table {heading!r} of the Seidel text is empty")
    return rows


def parse_seidel_text(text: str, wavelength_um: float) -> list[dict[str, Any]]:
    """The Seidel coefficients of each surface and their totals, from Zemax's Seidel
    Coefficients text.

    Parameters
    ----------
    text : str
        The window's text (``seidel.txt``).
    wavelength_um : float
        The primary wavelength as the system holds it (``system.json``), not the header's,
        which is printed to 4 decimals.

    Returns
    -------
    list of dict
        One for each row of the table, in its order: ``label`` (``STO``, ``2``, ``IMA``,
        ``TOT``), ``comment``, ``S1_mm`` ... ``S5_mm`` (from whichever table gives the term
        more finely: the waves table, but for a coefficient of 1000 waves or more, which Zemax
        prints to three figures), ``S1_rounding_mm`` ... (half a unit of the last place printed,
        in mm) and ``S1_printed_mm`` ... (the mm table); and ``CL_mm``, ``CT_mm`` (axial and
        lateral colour, the mm table's last two columns) with ``CL_rounding_mm``, ``CT_rounding_mm``.

    Raises
    ------
    ValueError
        If a table is missing, the two tables list different surfaces, or they disagree by more
        than their printed rounding allows (then the waves table is not what this module takes
        it to be).
    """
    printed = _table(text, "Seidel Aberration Coefficients:")
    waves = _table(text, "Seidel Aberration Coefficients in Waves:")
    if [row[0] for row in printed] != [row[0] for row in waves]:
        raise ValueError("the Seidel tables in mm and in waves list different surfaces")
    wavelength_mm = wavelength_um * 1e-3
    rows = []
    for (label, in_mm, comment), (_, in_waves, _) in zip(printed, waves):
        row: dict[str, Any] = {"label": label, "comment": comment}
        for index, term in enumerate(TERMS):
            scale = WAVE_FACTORS[index] * wavelength_mm
            from_waves = scale * float(in_waves[index])
            waves_rounding = scale * rounding_of(in_waves[index])
            printed_mm, printed_rounding = float(in_mm[index]), rounding_of(in_mm[index])
            if abs(from_waves - printed_mm) > waves_rounding + printed_rounding + 1e-12:
                raise ValueError(
                    f"{term} of surface {label}: {from_waves:.9g} mm from the waves table, "
                    f"{in_mm[index]} mm printed"
                )
            # The finer of the two (the waves table, but where Zemax prints a coefficient of
            # 1000 waves or more to three figures).
            finer = waves_rounding < printed_rounding
            row[f"{term}_mm"] = from_waves if finer else printed_mm
            row[f"{term}_rounding_mm"] = min(waves_rounding, printed_rounding)
        for index, term in enumerate(TERMS):
            row[f"{term}_printed_mm"] = float(in_mm[index])
        for index, term in enumerate(COLOUR_TERMS, start=len(TERMS)):
            row[f"{term}_mm"] = float(in_mm[index])
            row[f"{term}_rounding_mm"] = rounding_of(in_mm[index])
        rows.append(row)
    return rows
