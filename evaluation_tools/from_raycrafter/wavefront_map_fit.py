"""RayCrafter's own wavefront map, fitted the way the evaluation fits Zemax's.

The evaluation turns Zemax's Wavefront Map into an RMS by taking out a least-squares plane
(piston and tilt) over the pupil (``zemax_reference.wavefront_map_rms_waves``). RayCrafter's
reported RMS wavefront takes the tilt out in direction cosines on a focused image (raycrafter
#243), a different convention, so the two are not compared directly. Rob's decision of
2026-12-04: compare like with like, a plane in pupil coordinates taken out of RayCrafter's own
wavefront map (the map of Zemax's "Wavefront Map" window), over the rays that get through.
RayCrafter's reported number is kept beside, for information. RayCrafter does the tracing and
the integral; only the choice of the plane's coordinates is ours.

Sampling (round 10). RayCrafter's map window (``raycrafter.core.wavefront_map``) has 65 rays
across the part of the pupil that gets light, and since raycrafter #261 the RMS over a cut
pupil integrates with the edge of the light in its place (edge rays and rim triangles,
``trace_wavefronts(edge_rays=True)``), where the grid's staircase was up to 1.6 % off. Here that
same trace is made with the tilt taken out in pupil coordinates (``tilt_in_pupil``, as for a
collimated output), so the map's own default sampling is used: against the 513 rays across
that round 9 used it is within 0.2 % on US005899585 at 15.12 and 21.6 mm (1.0109 against 1.0091
and 2.329 against 2.327 waves) and 0.05 % or less on the six fold designs with rays stopped
(review of round 10, 513 across with edge rays too), inside the 0.9 % a 64 x 64 grid's own
placing moves Zemax's RMS. Not on twinkle_collection, whose wavefront has a step (65 across is
0.4 to 1.1 % from converged, raycrafter #235); its map is compared node by node
(``wavefront_map_nodes``).
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.wavefront import trace_wavefronts
from raycrafter.core.wavefront_map import MAP_PIXELS


def raycrafter_map_rms_waves(bench: Bench, index: int) -> float:
    """``map_rms_waves_of`` for a field of a bench."""
    return map_rms_waves_of(bench.state(), index)


def map_rms_waves_of(design: Any, index: int) -> float:
    """RMS (waves) of RayCrafter's wavefront map of field ``index`` with piston and tilt
    removed over the pupil, the fit of Zemax's map; NaN where RayCrafter has no map.

    The map is that of ``raycrafter.core.wavefront_map.compute_wavefront_map`` (the same trace,
    its ``MAP_PIXELS`` rays across the part of the pupil that gets light, edge rays included, and
    a collimated output measured against a plane wave as there). Zemax's map is in exit-pupil
    coordinates, RayCrafter's in entrance-pupil fractions; where the two differ by a scale along
    each axis (as on US005899585, where Zemax's lit pupil is 0.69 times as tall at 21.6 mm) a
    plane in either gives the same RMS.

    Every point of the map weighs alike (``evenly_lit``), as in the RMS taken of Zemax's map,
    whose points carry no amplitude: RayCrafter's own RMS weights an apodised beam by its
    amplitude (raycrafter #244), which on LSM54-850-in-system at 14.5 deg is 1.954 waves
    against 1.830 with every point alike, and Zemax's map 1.837 (review of #139).

    ``design`` is a bench's ``state()``, or one RayCrafter has moved parts of
    (``raycrafter.core.perturbation.perturbed``).
    """
    state = evaluated_state(replace(design, selected_field_index=index))
    (wave,) = trace_wavefronts(state, [state.selected_field], MAP_PIXELS, edge_rays=True)
    if wave.unavailable_reason:
        return math.nan
    if wave.is_collimated and not wave.has_image:  # as ``wavefront_map._referenced``
        wave = wave.against_plane_wave()
    rms = replace(evenly_lit(wave), tilt_in_pupil=True).rms_waves
    return float(rms) if np.isfinite(rms) else math.nan


def evenly_lit(wave: Any) -> Any:
    """RayCrafter's traced wave (``PupilWave``) with every ray, and every ray of its rim, at
    the same amplitude: what a map whose points all count alike integrates."""
    rim = wave.rim
    if rim is not None:
        rim = replace(rim, amplitude=np.ones_like(rim.amplitude))
    return replace(wave, amplitude=np.ones_like(wave.amplitude), rim=rim)
