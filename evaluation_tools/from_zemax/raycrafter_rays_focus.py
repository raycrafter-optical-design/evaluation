"""RayCrafter's rays at the image, ray by ray, and its RMS spot against focus, for a design with
fields (made in Zemax, or a vendor's black box), beside Zemax's own saved files.

``compare_raycrafter.compare_fields`` calls these. They only gather Zemax's files and hand
them to the code that the designs made in RayCrafter use (``from_raycrafter/image_rays.py``), so
the two kinds of design pair rays and focus curves the same way. RayCrafter's numbers all come
from ``Bench``; nothing here traces a ray.

Zemax's files, in the folder of the system:

* ``rays_at_image.csv`` (primary wavelength) and ``rays_at_image_wavelength_N.csv``: every ray of
  a hexapolar pupil of ``run.json``'s ``ray_rings`` rings, per field.
* ``rms_spot_vs_focus_curves.csv``: one curve per field, ``Field  N``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.from_raycrafter import folds
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_raycrafter.compare_zemax import (
    geometric_slopes,
    image_space_index,
    rays_on_image,
)
from evaluation_tools.from_raycrafter.image_rays import (
    pair_ray_differences,
    through_focus_against_curve,
)
from evaluation_tools.from_zemax import zemax_reference as zemax

FOCUS_CURVES = "rms_spot_vs_focus_curves.csv"


def zemax_rays_at_image(traced: dict[str, np.ndarray], description: dict) -> np.ndarray:
    """``(n, 4)``: x, y (mm), dx/dz, dy/dz of Zemax's rays at the image, as RayCrafter has them.

    The slopes are in front of the image surface and, after an odd number of mirrors (where
    Zemax's z runs against the light), turned to RayCrafter's sense.
    """
    afocal = bool(description.get("afocal_image_space", False))
    x, y = rays_on_image(traced, afocal)
    slope_x, slope_y = geometric_slopes(traced, description)
    parity = folds.parity(description)
    return np.column_stack([x, y, parity * slope_x, parity * slope_y])


def rays_one_by_one(
    spot: Any, traced: dict[str, np.ndarray], description: dict, rings: int
) -> dict[str, Any]:
    """RayCrafter's rays of one field against Zemax's, ray by ray (``pair_ray_differences``).

    Zemax's trace ends on its exit pupil where Afocal Image Space is ticked; the rays are carried
    on from there, which is only checked where the image is in the medium before it.
    """
    if description.get("afocal_image_space", False) and abs(
        description["surfaces"][-1]["index"]
    ) != (image_space_index(description)):
        return {"paired": False, "stopped": {}, "reason": "afocal image space in another medium"}
    return pair_ray_differences(
        spot, zemax_rays_at_image(traced, description), through(traced), rings
    )


def through_focus_of_field(
    bench: Any, index: int, field_number: float, folder: Path, description: dict
) -> dict[str, Any] | None:
    """RMS spot against focus of one field, RayCrafter against Zemax; None where Zemax saved no
    curve for the field."""
    path = folder / FOCUS_CURVES
    if not path.exists():
        return None
    name = f"Field  {int(field_number)}"
    if name not in zemax.curves(path):
        return None
    return through_focus_against_curve(bench, index, path, name, folds.parity(description))
