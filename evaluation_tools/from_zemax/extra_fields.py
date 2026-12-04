"""Zemax's extra detailed fields: fields that are not in the file, asked for in a design's
``zemax_analyses.json`` (``extra_fields``), traced by ``make_zemax_reference.py``.

Where the file's own fields are few, Zemax is also run at more of them (raycrafter #176: the
keplerian telescope at 0.75 and 1.2 degrees, to find where a gap in the RMS wavefront comes from;
US005899585 at 16 to 21 mm, to find where its apertures begin to stop rays). Each is written to
``extra_fields.csv`` (the numbers of ``fields.csv``) and ``rays_at_image_extra_fields.csv`` (the
rays of ``rays_at_image.csv``, keyed ``extra_field``), in the folder of the system.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.from_zemax import zemax_reference as zemax

NUMBERS_FILE = "extra_fields.csv"
RAYS_FILE = "rays_at_image_extra_fields.csv"


def read_extra_fields(folder: Path) -> list[dict[str, Any]]:
    """Each extra field of a system's folder: ``number``, ``field`` (y, in the folder's unit),
    ``numbers`` (the row of ``extra_fields.csv``) and ``rays`` (as ``zemax_reference.rays_by``).

    Empty if the run made none.
    """
    if not (folder / NUMBERS_FILE).exists():
        return []
    rows = zemax.read_table(folder / NUMBERS_FILE)
    unit = "deg" if "field_y_deg" in rows[0] else "mm"
    rays = zemax.rays_by(folder / RAYS_FILE, "extra_field")
    return [
        {
            "number": int(row["extra_field"]),
            "field": row[f"field_y_{unit}"],
            "numbers": row,
            "rays": rays[row["extra_field"]],
        }
        for row in rows
    ]


def stopped(rays: dict[str, np.ndarray]) -> int:
    """How many of the rays an aperture stops (a ray that does not fail is stopped if its
    ``vignetteCode`` is not 0)."""
    return int((rays["vignetteCode"] != 0).sum())
