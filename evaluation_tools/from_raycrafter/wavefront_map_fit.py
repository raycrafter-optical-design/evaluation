"""RayCrafter's own wavefront map, fitted the way the evaluation fits Zemax's.

The evaluation turns Zemax's Wavefront Map into an RMS by taking out a least-squares plane
(piston and tilt) over the pupil (``zemax_reference.wavefront_map_rms_waves``). RayCrafter's
reported RMS wavefront takes the tilt out in direction cosines on a focused image (raycrafter
#243), a different convention, so the two are not compared directly. Rob's decision of
2026-12-04: compare like with like, the same ``zemax_reference.map_rms_waves`` applied to
RayCrafter's own wavefront map (the map of Zemax's "Wavefront Map" window), over the rays that
get through. RayCrafter's reported number is kept beside, for information. RayCrafter does the
tracing; only the fit is ours, and it is the same function.

Sampling (review of round 9). RayCrafter's map window (``raycrafter.core.wavefront_map``) has
65 rays across the part of the pupil that gets light. With every point weighing alike, the
RMS of such a grid is off by about a step's share of the rim, where a vignetted wavefront is
steepest: on US005899585 at 15.12 mm 0.9925 waves at 65 across, 1.0028 at 129, 1.0076 at 257,
1.0089 at 513 and 1.0088 at 1025 (Zemax's map: 1.0111). So the same trace
(``wavefront.trace_wavefronts``, the one ``compute_wavefront_map`` makes) is made here with
``MAP_SAMPLES_ACROSS`` rays across, where it has converged to under 0.05 % on the fields
checked, and what is left of a difference is not RayCrafter's sampling. Zemax's map cannot be
made finer here (its 64 x 64 is what was run), nor can RayCrafter be traced at its points: the
map is drawn in exit-pupil coordinates (see ``zemax_reference.wavefront_map_rms_waves``).
"""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from raycrafter import Bench
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.wavefront import trace_wavefronts

from evaluation_tools.from_zemax import zemax_reference as zemax

# Rays across the lit part of the pupil (RayCrafter's map window uses 65). See the module
# docstring for the convergence that chose it; about 2 s a field.
MAP_SAMPLES_ACROSS = 513


def raycrafter_map_rms_waves(
    bench: Bench, index: int, samples_across: int = MAP_SAMPLES_ACROSS
) -> float:
    """RMS (waves) of RayCrafter's wavefront map of field ``index`` with piston and tilt
    removed over the pupil, the fit of Zemax's map; NaN where RayCrafter has no map.

    The map is that of ``raycrafter.core.wavefront_map.compute_wavefront_map`` (the same trace,
    and a collimated output measured against a plane wave as there), with ``samples_across``
    rays across instead of the window's 65. Its grid is over the part of the pupil that gets
    light, in RayCrafter's entrance-pupil fractions; Zemax's map is in exit-pupil coordinates.
    Where the two differ by a scale along each axis (as on US005899585, where Zemax's lit
    pupil is 0.69 times as tall at 21.6 mm), a plane fit with every point alike gives the same
    RMS, so only the sampling differs.
    """
    state = evaluated_state(replace(bench.state(), selected_field_index=index))
    (wave,) = trace_wavefronts(state, [state.selected_field], samples_across)
    if wave.unavailable_reason:
        return math.nan
    if wave.is_collimated and not wave.has_image:  # as ``wavefront_map._referenced``
        wave = wave.against_plane_wave()
    opd_waves = wave.phase_mm / wave.wavelength_mm
    if not np.isfinite(opd_waves).any():
        return math.nan
    grid = np.full((samples_across, samples_across), np.nan)
    grid[wave.row, wave.column] = opd_waves
    # Rows and columns are evenly spaced in pupil y and x (perhaps by different steps, over the
    # lit box); a plane fit with every point alike does not depend on either scale.
    steps = np.arange(samples_across, dtype=float)
    return zemax.map_rms_waves(grid, steps, steps)
