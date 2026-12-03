"""The share of a pupil's light that gets through, from the rays of a hexapolar grid, with the
bounds that the grid's rings allow (evaluation #59).

A hexapolar grid (Zemax's, ``N`` rings, ``6 k`` rays on ring ``k``) puts every ray at the middle of a
cell of the pupil's area. Counting the rays that get through overstates the share where a round cut
passes whole rings at a time, and even a count weighed by each ray's area cannot place the cut
closer than the gap between two rings: all it knows is that the edge lies between a ray that gets
through and its neighbour that does not. This module therefore gives a share with an interval:

- ``estimate``: the area of the cells whose rays get through;
- ``low`` and ``high``: the same if the edge lies at the far side, half a ring step away, of every
  boundary cell (a cell that gets through, with a neighbour that is stopped, or the reverse).

A tool whose own share lies in ``[low, high]`` is consistent with the grid; one outside it
cannot be right if the grid is.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

# Neighbours of a hexapolar grid are 1/N (between rings) to 1.13/N (across them) apart; the next
# nearest are further than 1.5/N.
NEIGHBOUR_DISTANCE_RINGS = 1.25


@dataclass(frozen=True)
class PupilShare:
    """The share (0 to 1) of the pupil's area whose rays get through, and its bounds."""

    estimate: float
    low: float
    high: float

    def gap_to(self, share: float) -> float:
        """How far ``share`` lies outside ``[low, high]``: 0 within it."""
        return max(self.low - share, share - self.high, 0.0)


def cell_area_by_ring(rings: int) -> np.ndarray:
    """The share of the pupil's area that one ray of each ring of an ``rings``-ring hexapolar
    grid stands for, from ring 0 (the centre) to ring ``rings`` (the rim).

    The centre ray stands for the disc of radius 1/(2N); a ring's ray for its sector of the
    annulus half a step either side; a rim ray for the half annulus inside the pupil's edge.
    """
    areas = [0.25 / rings**2]
    for ring in range(1, rings + 1):
        outer = min(ring + 0.5, rings) / rings
        inner = (ring - 0.5) / rings
        areas.append((outer**2 - inner**2) / (6 * ring))
    return np.array(areas)


def ring_count(pupil_x: np.ndarray, pupil_y: np.ndarray) -> int:
    """The rings of a hexapolar grid, from the number of its rays: ``1 + 3 N (N + 1)``."""
    rings = round((-3 + np.sqrt(9 + 12 * (np.size(pupil_x) - 1))) / 6)
    if 1 + 3 * rings * (rings + 1) != np.size(pupil_x):
        raise ValueError(f"{np.size(pupil_x)} rays are not a hexapolar grid")
    return int(rings)


def pupil_share(pupil_x: np.ndarray, pupil_y: np.ndarray, through: np.ndarray) -> PupilShare:
    """The share of the pupil's light that gets through, from the rays of a hexapolar grid.

    Parameters
    ----------
    pupil_x, pupil_y : numpy.ndarray
        The normalised pupil coordinates of the grid's rays (the unit disc), in any order.
    through : numpy.ndarray of bool
        Which rays get through.

    Returns
    -------
    PupilShare
        Its estimate and bounds (see the module's docstring).
    """
    rings = ring_count(pupil_x, pupil_y)
    through = np.asarray(through, dtype=bool)
    radius = np.hypot(pupil_x, pupil_y)
    ring_of_ray = np.rint(radius * rings).astype(int)
    area = cell_area_by_ring(rings)[ring_of_ray]
    half_step_area = 1.0 / (6 * rings**2)  # half of an inner ray's cell, 1/(3 N^2)
    points = np.column_stack([pupil_x, pupil_y])
    tree = cKDTree(points)
    pairs = tree.query_pairs(NEIGHBOUR_DISTANCE_RINGS / rings, output_type="ndarray")
    differ = through[pairs[:, 0]] != through[pairs[:, 1]]
    boundary = np.zeros(len(points), dtype=bool)
    boundary[pairs[differ].ravel()] = True
    estimate = float(area[through].sum())
    cut_through = int((boundary & through).sum())
    cut_stopped = int((boundary & ~through).sum())
    return PupilShare(
        estimate=estimate,
        low=max(estimate - cut_through * half_step_area, 0.0),
        high=min(estimate + cut_stopped * half_step_area, 1.0),
    )
