"""RayCrafter's wavefront at the nodes of Zemax's 64 x 64 Wavefront Map, node by node.

Where the wavefront changes by about a wave or more from one node of Zemax's map to the next,
the map's own RMS is aliased: it is 0.1 to 3.5 % away from the converged value on
twinkle_collection, whose wavefront is 300 to 800 waves rms, and shifting the grid by half a cell
moves it by 0.6 to 1.9 % (raycrafter #235). Comparing that number with RayCrafter's converged one
then tests Zemax's sampling. RayCrafter traced at Zemax's own nodes has no such error, so there
the two maps are compared node by node. Where rays are stopped, the RMS itself moves with where
the nodes fall, and it is taken at the nodes too (``stopped_field_wavefront``).

Where the nodes are (raycrafter #235). The chief ray is node 32 of each axis (the listing's
"Center point is: Col 33, Row 32", counted from 1 for the column). Along y the step is 1/31 of
the entrance pupil's radius; along x it is ``s`` times 1/31, ``s`` being the one number this
module fits, since Zemax draws the map in exit-pupil coordinates and RayCrafter does not give
them: ``fit_x_spacing`` searches for the ``s`` at which RayCrafter's phase and Zemax's agree
over the nodes Zemax has. On twinkle_collection that is 1.67 at 4 deg, 1.98 at 6, 1.89 at 8 and
2.89 at 10; with it the nodes agree to about 0.001 waves rms on wavefronts of 300 to 800 waves.

Can the fit hide a difference? (Review of round 10, twinkle_collection.) ``s`` is pinned to
about 1e-6: moving it by 1e-5 raises the difference tenfold. A 0.05-wave error of the form
px^2, py^2, px^2 py, px^4 or px^2 + py^2 added to RayCrafter's phase moves the fitted ``s`` by
under 1e-5 and survives in the difference at 97 % or more; only a pure stretch along x would be
taken up, which the ray-by-ray and fan rows at Zemax's own pupil points would show. ``s`` is
also the exit pupil's aspect ratio: the spread of RayCrafter's marginal rays' direction
cosines across the chief ray, along y over that along x, gives 1.6745, 1.9779, 1.8927 at 4, 6,
8 deg (the fit 1.6729, 1.9757, 1.8910), but 0.87 at 10 deg, where the chief ray is blocked and
Zemax's own rule is not known. That 0.1 % is too coarse to replace the fit (it leaves 1.3 to
132 waves rms), so ``s`` stays fitted. Whether Zemax scales y instead where the exit pupil is
wider than tall is not known; no coarse map has that yet, and a wrong spacing would show as a
Fail, not hide one. The sign: Zemax's map is minus RayCrafter's phase (as ``opd_probe`` finds
for Zemax's per-ray OPD).

RayCrafter does the tracing (``raycrafter.core.wavefront.trace_pupil_points``); only the grid
and the fit of ``s`` are ours.
"""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from raycrafter import Bench
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.wavefront import output_is_collimated, trace_pupil_points
from scipy.optimize import minimize_scalar

from evaluation_tools.from_raycrafter.wavefront_map_fit import raycrafter_map_rms_waves
from evaluation_tools.from_zemax import zemax_reference as zemax

CENTRE_NODE = 32  # of each axis: the chief ray
Y_NODES_PER_RADIUS = 31  # rows per entrance-pupil radius
# A map whose typical step between neighbouring lit nodes is this many waves or more is too
# coarse for its own RMS: its median step is 0.18 or less on every Zemax design with a map whose
# RMS is not aliased, and 0.5 or more on the two that are (twinkle_collection, relay_custom_spha).
COARSE_MEDIAN_STEP_WAVES = 0.5
# The search for ``s``, in units of 1/31: from a node spacing as wide as the pupil to this many.
S_RANGE = (0.8, 4.0)
S_COARSE_STEP = 0.01
S_REFINE_WINDOW = 0.02
# When a stopped field is scored at the nodes (``stopped_field_wavefront``): the nodes count as
# found where the node-by-node difference is within the RMS wavefront rows' match tolerance
# (0.001 waves), or a thousandth of Zemax's RMS on wavefronts of more than a wave, and at most
# this share of Zemax's lit nodes has light in only one program. The designs split cleanly:
# those registered differ by 0.0023 waves at most (on 6.4 waves), the others by 0.0067 or more.
REGISTERED_DIFFERENCE_WAVES = 0.001
REGISTERED_DIFFERENCE_SHARE = 0.001
ONE_PROGRAM_ONLY_SHARE = 0.01


def median_step_waves(values: np.ndarray) -> float:
    """The median change (waves) between neighbouring nodes that both have light."""
    steps = np.concatenate([np.abs(np.diff(values, axis=axis)).ravel() for axis in (0, 1)])
    steps = steps[np.isfinite(steps)]
    return float(np.median(steps)) if steps.size else 0.0


def map_is_too_coarse(values: np.ndarray) -> bool:
    """Whether Zemax's map steps by ``COARSE_MEDIAN_STEP_WAVES`` or more between nodes."""
    return median_step_waves(values) >= COARSE_MEDIAN_STEP_WAVES


def leaves_collimated(bench: Bench, index: int) -> bool:
    """Whether RayCrafter measures the field's wavefront from a plane. It decides that from the
    design's light on the axis: a field beside it may be too aberrated to look collimated by itself
    (raycrafter #406), and rays traced at chosen pupil points alone do not say it."""
    state = evaluated_state(replace(bench.state(), selected_field_index=index))
    return output_is_collimated(state, state.selected_field)


def phase_at_nodes(
    bench: Bench, index: int, spacing_x: float, shape: tuple[int, int], from_plane: bool = False
) -> np.ndarray:
    """RayCrafter's phase (waves, in Zemax's sign) at every node of a map of ``shape``; NaN
    where the ray does not get through. ``spacing_x`` is ``s``, in units of 1/31 per column;
    ``from_plane`` is ``leaves_collimated``."""
    rows, columns = np.indices(shape)
    pupil_x = ((columns - CENTRE_NODE) * spacing_x / Y_NODES_PER_RADIUS).ravel()
    pupil_y = ((rows - CENTRE_NODE) / Y_NODES_PER_RADIUS).ravel()
    state = evaluated_state(replace(bench.state(), selected_field_index=index))
    (wave,) = trace_pupil_points(state, [state.selected_field], pupil_x, pupil_y)
    phase = np.full(pupil_x.size, np.nan)
    if wave.unavailable_reason:
        return phase.reshape(shape)
    if from_plane or (wave.is_collimated and not wave.has_image):  # ``wavefront_map._referenced``
        wave = wave.against_plane_wave()
    phase[wave.row] = -wave.phase_mm / wave.wavelength_mm
    return phase.reshape(shape)


def difference_rms_waves(ours: np.ndarray, theirs: np.ndarray) -> tuple[float, int]:
    """RMS (waves) of the difference at the nodes Zemax has, after the plane (piston and tilt)
    that ``zemax_reference.map_rms_waves`` takes out; and how many of Zemax's nodes RayCrafter
    has no number at. NaN if it has none at all."""
    zemax_has = np.isfinite(theirs)
    both = zemax_has & np.isfinite(ours)
    missing = int((zemax_has & ~both).sum())
    if not both.any():
        return math.nan, missing
    rows, columns = np.arange(theirs.shape[0]), np.arange(theirs.shape[1])
    return zemax.map_rms_waves(np.where(both, ours - theirs, np.nan), columns, rows), missing


def fit_x_spacing(bench: Bench, index: int, theirs: np.ndarray, from_plane: bool = False) -> float:
    """The ``s`` at which RayCrafter at the nodes agrees best with Zemax's map: a coarse scan
    (the difference has several minima, being steep), then a bounded search round the best."""

    def score(spacing: float) -> float:
        ours = phase_at_nodes(bench, index, spacing, theirs.shape, from_plane)
        found = difference_rms_waves(ours, theirs)[0]
        return math.inf if math.isnan(found) else found

    scan = np.arange(S_RANGE[0], S_RANGE[1], S_COARSE_STEP)
    best = float(scan[int(np.argmin([score(spacing) for spacing in scan]))])
    # The coarse step is wider than the basin of the true minimum where the wavefront is
    # steepest; search the neighbourhood finely too before the bounded search.
    fine = np.arange(best - S_COARSE_STEP, best + S_COARSE_STEP, S_COARSE_STEP / 20)
    best = float(fine[int(np.argmin([score(spacing) for spacing in fine]))])
    window = S_COARSE_STEP / 20
    found = minimize_scalar(
        score, bounds=(best - window, best + window), method="bounded", options={"xatol": 1e-9}
    )
    return float(found.x)


def node_comparison(bench: Bench, index: int, map_path) -> dict:
    """RayCrafter against Zemax's Wavefront Map, node by node: the RMS of the difference, the
    fitted ``s``, the nodes RayCrafter has no number at, the worst node and Zemax's own RMS and
    the median step that made the map too coarse for its RMS."""
    theirs = zemax.grid(map_path)
    from_plane = leaves_collimated(bench, index)
    spacing = fit_x_spacing(bench, index, theirs, from_plane)
    ours = phase_at_nodes(bench, index, spacing, theirs.shape, from_plane)
    rms, missing = difference_rms_waves(ours, theirs)
    both = np.isfinite(ours) & np.isfinite(theirs)
    return {
        "rms_difference_waves": rms,
        "nodes": int(np.isfinite(theirs).sum()),
        "nodes_missing_in_raycrafter": missing,
        "worst_node_waves": float(np.abs(ours - theirs)[both].max()) if both.any() else math.nan,
        "x_spacing": spacing,
        "median_step_waves": median_step_waves(theirs),
    }


def stopped_field_wavefront(bench: Bench, index: int, map_path) -> dict:
    """The RMS wavefront of a field where rays are stopped: both programs at Zemax's own nodes.

    One 64 x 64 map places the edge of the light only to a node, and its RMS moves with where
    its nodes fall (sct_14in_f10 at 0.25 deg: sd 0.0018 waves over placements, with Zemax's own
    0.005 below the converged value). So RayCrafter is traced at Zemax's nodes, and both RMS
    values are taken over the nodes both have light at (``scored_at_nodes``).

    That needs the nodes to be known (``REGISTERED_DIFFERENCE_WAVES``). Where they are not (a
    pupil mapping ``s`` alone does not describe, or a flat wavefront, which fixes no ``s``), the
    two numbers are Zemax's of its whole map and RayCrafter's converged one
    (``raycrafter_map_rms_waves``), which are also always kept beside for the row's note.
    """
    theirs = zemax.grid(map_path)
    from_plane = leaves_collimated(bench, index)
    spacing = fit_x_spacing(bench, index, theirs, from_plane)
    ours = phase_at_nodes(bench, index, spacing, theirs.shape, from_plane)
    rows, columns = np.indices(theirs.shape)
    # The corners of the grid lie outside the pupil, where a traced ray means nothing.
    radius = np.hypot(columns - CENTRE_NODE, (rows - CENTRE_NODE) / spacing) * spacing
    ours = np.where(radius / Y_NODES_PER_RADIUS <= 1 + 1e-9, ours, np.nan)
    both = np.isfinite(ours) & np.isfinite(theirs)
    only_zemax = int((np.isfinite(theirs) & ~both).sum())
    only_raycrafter = int((np.isfinite(ours) & ~both).sum())

    whole_map = zemax.wavefront_map_rms_waves(map_path)
    converged = raycrafter_map_rms_waves(bench, index)
    difference = difference_rms_waves(ours, theirs)[0]
    allowed = max(REGISTERED_DIFFERENCE_WAVES, REGISTERED_DIFFERENCE_SHARE * whole_map)
    registered = bool(
        difference <= allowed
        and max(only_zemax, only_raycrafter) <= ONE_PROGRAM_ONLY_SHARE * np.isfinite(theirs).sum()
    )

    def common_rms(values: np.ndarray) -> float:
        kept = np.where(both, values, np.nan)
        return zemax.map_rms_waves(kept, columns[0], rows[:, 0])

    return {
        "zemax": common_rms(theirs) if registered else whole_map,
        "raycrafter": common_rms(ours) if registered else converged,
        "scored_at_nodes": registered,
        "zemax_whole_map": whole_map,
        "raycrafter_converged": converged,
        "rms_difference_waves": difference,
        "nodes_common": int(both.sum()),
        "nodes_only_zemax": only_zemax,
        "nodes_only_raycrafter": only_raycrafter,
        "x_spacing": spacing,
    }
