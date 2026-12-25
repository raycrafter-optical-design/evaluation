"""Optiland's grid distortion at Zemax's grid points (evaluation #232).

Optiland's ``GridDistortion`` and Zemax's Grid Distortion place their grids differently. Zemax's
grid of beams is even in the tangent of the angle, with its corner at the largest field
(radially). Optiland's spans normalised fields of +-sqrt(2)/2, linear in angle, so its corner
lies inside Zemax's: at atan(sqrt(2) tan(max / sqrt(2))), 10.933 deg for an 11 deg lens. Its
largest value is therefore the distortion at a smaller field, 1 to 2 % (relative) below Zemax's
at 10 to 20 deg. Given Zemax's points, Optiland gives Zemax's numbers at every point, to Zemax's
print precision (evaluation #232, the review of 2026-12-24).

So the two are compared like for like (the operator's decision of 2026-12-24): Optiland's own
distortion model, the one its ``GridDistortion`` uses (paraxial plate scale, f-tan, the primary
wavelength), is evaluated at each field point of Zemax's listing. Optiland's fields are Zemax's,
in the same units (``give_fields_set_for_zemax``), so a listed field of X degrees is the
normalised field X / max_field, which Optiland launches at tan(X), as Zemax does. Optiland's own
``GridDistortion`` number is kept beside it, not scored.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from optiland import backend as be
from optiland.analysis.distortion_strategies import create_distortion_model

from evaluation_tools.from_zemax.optiland_output import to_np
from evaluation_tools.grid_distortion_plot import read_zemax_grid


def at_zemax_points(op: Any, listing_path: Path) -> dict[str, float]:
    """Optiland's grid distortion at the field points of Zemax's ``grid_distortion.txt``.

    Parameters
    ----------
    op : optiland.optic.Optic
        The system, with Zemax's fields.
    listing_path : Path
        Zemax's Grid Distortion listing.

    Returns
    -------
    dict
        ``optiland_largest_percent``: Optiland's largest distortion over Zemax's points (the
        middle point, 0/0, and any value that is not finite, left out);
        ``optiland_at_zemax_corner_percent`` and ``zemax_at_corner_percent``: both at Zemax's
        corner (its point at the largest field, radially, +x +y); ``zemax_corner_field``: that
        point's x field (degrees or mm);
        ``optiland_max_field``: the field Optiland normalises by (the same units).
    """
    zemax_grid = read_zemax_grid(listing_path)
    max_field = float(to_np(op.fields.max_field).ravel()[0])
    normalised_x = zemax_grid.field_x / max_field
    normalised_y = zemax_grid.field_y / max_field

    # The model GridDistortion(op) builds and fits, with its defaults ("paraxial", "f-tan")
    wavelength = op.primary_wavelength
    model = create_distortion_model("paraxial", distortion_type="f-tan")
    model.fit(op, wavelength)
    result = model.evaluate(
        op, be.array(normalised_x.ravel()), be.array(normalised_y.ravel()), wavelength
    )
    with np.errstate(invalid="ignore", divide="ignore"):  # the middle point is 0 / 0
        percent = to_np(model.percent(result, signed=False)).reshape(zemax_grid.field_x.shape)
    # As GridDistortion does, only finite values count: the middle point is 0 / 0, or x / 0
    # if its chief ray lands a rounding error away from the fitted origin
    finite = np.isfinite(percent)

    # Zemax's corner: the largest radial field, and of those the one at +x, +y
    radial = np.hypot(zemax_grid.field_x, zemax_grid.field_y)
    outermost = np.isclose(radial, radial.max(), rtol=1e-6)
    score = np.where(outermost, zemax_grid.field_x + zemax_grid.field_y, -np.inf)
    corner = np.unravel_index(np.argmax(score), score.shape)
    return {
        "optiland_largest_percent": float(np.max(percent[finite])),
        "optiland_at_zemax_corner_percent": float(percent[corner]),
        "zemax_at_corner_percent": float(abs(zemax_grid.distortion_percent[corner])),
        "zemax_corner_field": float(zemax_grid.field_x[corner]),
        "optiland_max_field": max_field,
    }
