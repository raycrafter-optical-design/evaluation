"""RayCrafter's own wavefront map, fitted the way the evaluation fits Zemax's.

The evaluation turns Zemax's Wavefront Map into an RMS by taking out a least-squares plane
(piston and tilt) over the pupil (``zemax_reference.wavefront_map_rms_waves``). RayCrafter's
reported RMS wavefront takes the tilt out in direction cosines on a focused image (raycrafter
#243), a different convention, so the two are not compared directly. Rob's decision of
2026-12-04: compare like with like, the same ``zemax_reference.map_rms_waves`` applied to
RayCrafter's own map (``raycrafter.core.wavefront_map``, the map of Zemax's "Wavefront Map"
window), over the rays that get through. RayCrafter's reported number is kept beside, for
information. RayCrafter does the tracing; only the fit is ours, and it is the same function.
"""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from raycrafter import Bench
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.wavefront_map import compute_wavefront_map

from evaluation_tools.from_zemax import zemax_reference as zemax


def raycrafter_map_rms_waves(bench: Bench, index: int) -> float:
    """RMS (waves) of RayCrafter's wavefront map of field ``index`` with piston and tilt
    removed over the pupil, the fit of Zemax's map; NaN where RayCrafter has no map.

    The map's grid is over the part of the pupil that gets light, in RayCrafter's own pupil
    fractions (not Zemax's where rays are stopped), which a plane fit does not mind.
    """
    state = evaluated_state(replace(bench.state(), selected_field_index=index))
    result = compute_wavefront_map(state)
    if result.unavailable_reason or not np.isfinite(result.opd_waves).any():
        return math.nan
    return zemax.map_rms_waves(result.opd_waves, result.pupil_x, result.pupil_y)
