"""Take RayCrafter's field sweeps to the side of the axis that Zemax's object point is on
(evaluation #319).

RayCrafter sweeps a field by its chief ray's angle from 0 upwards, which moves an object point to
*below* the axis (``raycrafter.core.fields.swung_to_angle``: y = -d tan(angle)), and it takes no
negative angle. Zemax's object heights are on the side its fields have. On a design symmetric
about its axis both sides give the same; on an off-axis parabola they do not.

Nothing is reimplemented: inside ``object_points_swept_to`` RayCrafter's own sweeps run, with each
object point put at +d tan(angle) instead.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from raycrafter.core import scanners, vignetting, wavefront_results
from raycrafter.core.state import ObjectPoint

# The sweeps the comparison reads by object height: each module's own name for the function.
SWEEP_MODULES = (wavefront_results, vignetting)


@contextmanager
def object_points_swept_to(height_mm: float) -> Iterator[None]:
    """Within the ``with`` block, sweep object points on the side of the axis ``height_mm`` is on.

    Parameters
    ----------
    height_mm : float
        An object height in y of the field being compared. Above the axis (positive), RayCrafter's
        wavefront and vignetting sweeps are turned to that side; otherwise they are left as they
        are (below the axis is their own side). Beams and scanned fields are never touched.
    """
    if height_mm <= 0.0:
        yield
        return
    originals = [module.swung_to_angle for module in SWEEP_MODULES]

    def turned_over(original):
        def swung(state, light, angle_deg):
            if isinstance(light, ObjectPoint) and not scanners.is_scanned(state, light):
                angle_deg = -angle_deg
            return original(state, light, angle_deg)

        return swung

    for module, original in zip(SWEEP_MODULES, originals):
        module.swung_to_angle = turned_over(original)
    try:
        yield
    finally:
        for module, original in zip(SWEEP_MODULES, originals):
            module.swung_to_angle = original
