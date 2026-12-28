"""A galvo scan compared with the parts behind a tilted plate where Zemax's file has them.

A Zemax file may carry its axis on through the back face of a tilted plate, so that every part
behind the plate is centred on a line to the side of the one before it. RayCrafter's import leaves
that side step out and centres them on the line before the plate (raycrafter #425). On
twinkle_excitation the ideal objective then sits 1.148 mm from where the file has it.

Here RayCrafter's own bench is traced again with those parts moved to Zemax's line, so that the two
programs trace the same system. The move is read from where Zemax itself puts its surfaces
(``surfaces.csv``), never from the difference it is to explain, and RayCrafter makes it
(``perturbation.perturbed``, the decentre of its tolerance analysis). This is not the file as
RayCrafter imports it: the rows made from it only show where the as-authored rows' differences come
from. They are not counted, and those rows stay scored (``pages/zemax_run_raycrafter.py``).
"""

from __future__ import annotations

import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core.design_summary import compute_design_summary
from raycrafter.core.perturbation import ElementErrors, perturbed
from raycrafter.core.state import PlacedLens, PlacedMirror

from evaluation_tools.from_raycrafter.wavefront_map_fit import map_rms_waves_of
from evaluation_tools.from_raycrafter.zemax_ideal_lens_phase import zemax_ideal_lens_phase
from evaluation_tools.from_zemax import zemax_reference as zemax

PLACED = "placed_as_in_zemax"  # the key of each angle's results here
OFFSET = "zemax_axis_offset_mm"  # and of the move, once for the scan
SAME_LINE_MM = 1e-9  # two axes nearer than this are one
PARALLEL = 1e-12  # 1 - cos of the angle between two parallel axes


def _offset_of_last_axis_mm(surfaces: list[dict]) -> tuple[float, float] | None:
    """How far the image's axis steps to the side at the last tilted surfaces in front of it (x and
    y, mm, in the frame of the surface before them), from one configuration's surfaces in order.

    None if the axis goes straight on there. Also None if a part behind the tilted surfaces is off
    the image's axis: that is a decentred part, not a step of the axis at a plate."""

    def placed(surface: dict) -> tuple[np.ndarray, np.ndarray]:
        turn = np.array(
            [[surface[f"global_r{row}{column}"] for column in (1, 2, 3)] for row in (1, 2, 3)]
        )
        return turn, np.array([surface[f"global_{name}_mm"] for name in "xyz"])

    image_turn, image_place = placed(surfaces[-1])
    past_tilted = False
    for surface in reversed(surfaces[:-1]):
        turn, place = placed(surface)
        if 1 - float(turn[:, 2] @ image_turn[:, 2]) > PARALLEL:
            past_tilted = True  # such as the plate's own faces
            continue
        x_mm, y_mm, _ = turn.T @ (image_place - place)
        off_the_axis = math.hypot(x_mm, y_mm) > SAME_LINE_MM
        if past_tilted or off_the_axis:
            return (float(x_mm), float(y_mm)) if past_tilted and off_the_axis else None
    return None


def zemax_axis_offset_mm(path: Path) -> tuple[float, float] | None:
    """How far to the side Zemax's axis is behind the tilted plate (x and y, mm), from its
    ``surfaces.csv``; None if it is not moved, or not by the same amount in every configuration."""
    configurations = defaultdict(list)
    for surface in zemax.read_table(path):
        configurations[surface["configuration"]].append(surface)
    offsets = [
        _offset_of_last_axis_mm(sorted(surfaces, key=lambda each: each["surface"]))
        for surfaces in configurations.values()
    ]
    if not offsets or None in offsets:
        return None
    if float(np.ptp(np.array(offsets), axis=0).max()) > SAME_LINE_MM:
        return None
    return offsets[0]


def moved_behind_plate(state: Any, offset_mm: tuple[float, float]) -> Any | None:
    """RayCrafter's design with every lens behind its last tilted plate moved sideways by
    ``offset_mm``; None if it has no tilted plate, or a mirror behind it, which RayCrafter does not
    move across the axis. An aperture there stays (its import notes say if it stops a ray)."""
    elements = state.elements
    plates = [
        index
        for index, element in enumerate(elements)
        if isinstance(element, PlacedLens) and (element.tilt_x_deg or element.tilt_y_deg)
    ]
    if not plates or any(
        isinstance(element, PlacedMirror) for element in elements[plates[-1] + 1 :]
    ):
        return None
    errors = ElementErrors(decentre_x_mm=offset_mm[0], decentre_y_mm=offset_mm[1])
    behind = {
        index: errors
        for index in range(plates[-1] + 1, len(elements))
        if isinstance(elements[index], PlacedLens)
    }
    return perturbed(state, behind) if behind else None


def add_placed_as_in_zemax(
    bench: Bench, rows: list[dict], beams: list[int], surfaces: Path
) -> dict[str, Any]:
    """Add to each angle of a galvo scan (``rows``, whose beams are ``beams``) RayCrafter's numbers
    with the parts behind the tilted plate where Zemax has them, under ``PLACED``.

    The chief ray is measured from Zemax's axis there. The RMS wavefront is given three times: with
    Zemax's phase at an ideal lens as well (``raycrafter``), with the place alone
    (``raycrafter_own_lens_phase``), and with that phase alone, the parts where RayCrafter's import
    has them (``raycrafter_own_place``): how much each of the two does. It is of the same map as the
    row it stands beside, so only where that has Zemax's Wavefront Map.

    Returns the scan's ``OFFSET``, or nothing where this does not apply (``rows`` are then left).
    """
    offset_mm = zemax_axis_offset_mm(surfaces) if surfaces.exists() else None
    state = moved_behind_plate(bench.state(), offset_mm) if offset_mm else None
    if state is None:
        return {}
    chief_rays = compute_design_summary(state).chief_ray_image_mm
    for row, index in zip(rows, beams):
        x_mm, y_mm = (float(at - moved) for at, moved in zip(chief_rays[index], offset_mm))
        row[PLACED] = {
            "chief_distance_from_axis_mm": row["chief_distance_from_axis_mm"]
            | {"raycrafter": math.hypot(x_mm, y_mm)},
            "chief_position_mm": row["chief_position_mm"] | {"raycrafter": [x_mm, y_mm]},
        }
        theirs = row["rms_wavefront_waves"]["zemax"]
        if not row.get("zemax_from_listings"):
            continue
        ours = own_phase = own_place = math.nan
        if math.isfinite(theirs):
            own_phase = map_rms_waves_of(state, index)
            with zemax_ideal_lens_phase():
                ours = map_rms_waves_of(state, index)
                own_place = map_rms_waves_of(bench.state(), index)
        row[PLACED]["rms_wavefront_waves"] = {
            "zemax": theirs,
            "raycrafter": ours,
            "raycrafter_own_lens_phase": own_phase,
            "raycrafter_own_place": own_place,
        }
    return {OFFSET: list(offset_mm)}
