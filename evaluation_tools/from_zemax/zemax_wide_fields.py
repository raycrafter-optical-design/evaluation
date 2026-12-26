"""A black box's fields beyond its own file (``"wide_fields"`` in its ``zemax_analyses.json``).

A black box's surrogate is fitted to rays from a wider domain than its vendor's file uses
(``blackbox/sampling_domain.py``). These fields, near the edge of that domain, test the wider part
with Zemax's own rays: ``sample_blackbox.py`` widens the largest field and traces them at every
wavelength. They are in the file's own field unit (degrees, or mm of image height)::

    "wide_fields": {"fields": [[0, 13.8], [10.15, 10]], "reason": "..."}

They are not a step of ``make_zemax_reference.py``: the file is not widened there, and a ray at a
normalised field above 1 is refused (ZOSPy, Zemax session of 2026-12-25).
"""

from __future__ import annotations

from typing import Any

from evaluation_tools.from_zemax.zemax_settings import WIDE_FIELDS


def wide_field_points(settings: dict[str, Any]) -> list[tuple[float, float]]:
    """The ``(x, y)`` of a design's ``wide_fields``, checked.

    Raises
    ------
    SystemExit
        If they are not pairs of numbers, or there is none.
    """
    fields = settings[WIDE_FIELDS].get("fields")
    pairs = isinstance(fields, list) and all(
        isinstance(point, list) and len(point) == 2 and all(type(v) in (int, float) for v in point)
        for point in fields
    )
    if not fields or not pairs:
        raise SystemExit("wide_fields: 'fields' must list pairs [x, y], in the file's field unit.")
    return [(float(x), float(y)) for x, y in fields]
