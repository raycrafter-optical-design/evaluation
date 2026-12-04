"""Fields a file lists twice, which are skipped in every analysis.

Rob's decision (2026-12-04, ``scan_and_tube_lens_20240508``, whose ZMX lists eight fields, three
of them extra copies of the on-axis one): a repeated field is a mistake in the file. It stays in
the file, but no analysis takes it into account, and no average over fields counts it twice.
"""

from __future__ import annotations

from collections.abc import Sequence


def distinct_field_numbers(positions: Sequence[tuple[float, float]]) -> list[int]:
    """The 1-based numbers (as in the file) of the fields that do not repeat an earlier one.

    Parameters
    ----------
    positions : sequence of (x, y)
        Each field's x and y, in the file's order. The field type (angle or height) is one
        setting of the whole system, so equal ``(x, y)`` is equal x, y and type.

    Returns
    -------
    list of int
        The first field of each distinct ``(x, y)``, in file order.
    """
    seen: set[tuple[float, float]] = set()
    kept = []
    for number, position in enumerate(positions, start=1):
        if tuple(position) not in seen:
            seen.add(tuple(position))
            kept.append(number)
    return kept


def skipped_duplicates(positions: Sequence[tuple[float, float]]) -> list[dict]:
    """The fields skipped as duplicates: ``field`` number, ``x``, ``y`` and ``same_as`` number."""
    first_of: dict[tuple[float, float], int] = {}
    skipped = []
    for number, position in enumerate(positions, start=1):
        key = tuple(position)
        if key in first_of:
            skipped.append({"field": number, "x": key[0], "y": key[1], "same_as": first_of[key]})
        else:
            first_of[key] = number
    return skipped
