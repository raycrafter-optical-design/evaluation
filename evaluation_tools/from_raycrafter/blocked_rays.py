"""Pair RayCrafter's rays with Zemax's where apertures stop some of them.

RayCrafter's spot diagram holds only the rays that get through, in the order of its pupil
pattern, and does not say which points of the pattern they are. Zemax's ray trace holds every
point of its grid, flagged where it is stopped. The rays are therefore paired by pattern point:
each of RayCrafter's survivors is placed at the point of the pattern (the survivors are in the
pattern's order) that it matches best in Zemax's rays, and only the points that get through in
both programs are compared ray by ray. A point that gets through in only one program is counted
as a difference in apertures, never dropped.
"""

from __future__ import annotations

import numpy as np

# A slope differing by 1 counts as this many mm when two rays are compared.
SLOPE_SCALE_MM = 100.0

# What it costs, in mm, to place a survivor at a point that Zemax stops (or that Zemax's grid
# lacks): a ray that is more than this far from Zemax's ray at every point it could be is
# taken to be one that Zemax stops.
UNMATCHED_COST_MM = 1.0


def through(rays: dict[str, np.ndarray]) -> np.ndarray:
    """Which of Zemax's rays get through."""
    return rays["vignetteCode"] == 0


def can_pair(
    pairs: list[tuple[int, int]],
    pattern_size: int,
    ray_count: int,
    pattern_rays_through: int,
    survive: np.ndarray,
) -> bool:
    """Whether RayCrafter's rays can be paired with Zemax's at the same pupil points.

    Parameters
    ----------
    pairs : list of tuple of int
        (point of RayCrafter's pattern, Zemax's ray) for every point both have.
    pattern_size : int
        The points of RayCrafter's pattern.
    ray_count : int
        The rays in RayCrafter's spot diagram.
    pattern_rays_through : int
        How many of the pattern's points RayCrafter gets through. It differs from ``ray_count``
        where RayCrafter has fitted a new pattern to the opening: those points are not the
        pattern's.
    survive : numpy.ndarray of bool
        Which of Zemax's rays get through.

    Returns
    -------
    bool
        True if nothing is stopped at the points both programs trace, or if something is and
        Zemax's grid holds every point of RayCrafter's pattern (so each survivor can be placed).
        A Zemax ray stopped at a point that is not in RayCrafter's pattern does not count.
    """
    if pattern_rays_through != ray_count:
        return False
    stopped_where_shared = any(not survive[other] for _, other in pairs)
    stops = ray_count != pattern_size or stopped_where_shared
    return not stops or len(pairs) == pattern_size


def place_survivors(
    pairs: list[tuple[int, int]],
    pattern_size: int,
    ours: np.ndarray,
    theirs: np.ndarray,
    survive: np.ndarray,
) -> list[int]:
    """The point of the pattern that each of RayCrafter's surviving rays is at.

    The survivors are in the pattern's order, so this is the increasing choice of points with
    the smallest total mismatch (dynamic programming). A point that Zemax stops, or that its grid
    lacks, costs ``UNMATCHED_COST_MM``.

    Parameters
    ----------
    pairs, pattern_size, survive
        As in ``can_pair``.
    ours, theirs : numpy.ndarray
        ``(n, 4)``: x, y (mm), dx/dz, dy/dz of RayCrafter's surviving rays and of all Zemax's.

    Returns
    -------
    list of int
        One point of RayCrafter's pattern for each row of ``ours``, increasing.
    """
    count = len(ours)
    scale = np.array([1.0, 1.0, SLOPE_SCALE_MM, SLOPE_SCALE_MM])
    cost = np.full((count, pattern_size), UNMATCHED_COST_MM)
    for point, other in pairs:
        if survive[other]:
            mismatch = np.abs((ours - theirs[other]) * scale).sum(axis=1)
            cost[:, point] = np.minimum(mismatch, UNMATCHED_COST_MM)
    # best[j, i]: the least cost of placing the first j survivors among the first i points.
    best = np.full((count + 1, pattern_size + 1), np.inf)
    best[0, :] = 0.0
    for survivor in range(1, count + 1):
        for point in range(survivor, pattern_size + 1):
            best[survivor, point] = min(
                best[survivor, point - 1],
                best[survivor - 1, point - 1] + cost[survivor - 1, point - 1],
            )
    placed: list[int] = []
    point = pattern_size
    for survivor in range(count, 0, -1):
        while best[survivor, point] == best[survivor, point - 1]:
            point -= 1  # the survivor is not at this point
        placed.append(point - 1)
        point -= 1
    return placed[::-1]


def obvious_placing(
    pattern_size: int, ours: np.ndarray, theirs: np.ndarray, survive: np.ndarray
) -> list[int] | None:
    """The points of RayCrafter's survivors without a search, where they are plain: every point
    gets through (point ``i`` is ray ``i``), or RayCrafter's survivors are as many as Zemax's
    and each lies within ``UNMATCHED_COST_MM`` of the Zemax ray at the same place in order. That
    placing leaves nothing unmatched, so it is the one ``place_survivors`` finds, in a fraction
    of the time (that search costs survivors x points: minutes and gigabytes at 96 rings).
    None where a search is needed.

    ``pairs`` must be ``(i, i)`` for every point (Zemax's grid is the pattern).
    """
    if len(ours) == pattern_size:
        return list(range(pattern_size))  # the only placing there is
    if len(ours) != int(survive.sum()):
        return None
    candidate = np.flatnonzero(survive)
    scale = np.array([1.0, 1.0, SLOPE_SCALE_MM, SLOPE_SCALE_MM])
    mismatch = np.abs((ours - theirs[candidate]) * scale).sum(axis=1)
    if not np.all(mismatch < UNMATCHED_COST_MM):
        return None
    return candidate.tolist()


def pair_survivors(
    pairs: list[tuple[int, int]],
    pattern_size: int,
    ours: np.ndarray,
    theirs: np.ndarray,
    survive: np.ndarray,
    placed: list[int] | None = None,
) -> tuple[list[int], list[int], dict[str, int]]:
    """The rays to compare, and how the two programs differ in which points they stop.

    Parameters
    ----------
    pairs, pattern_size, ours, theirs, survive
        As in ``place_survivors``.
    placed : list of int, optional
        The point of each survivor, where it is already known (``obvious_placing``); else
        ``place_survivors`` finds it.

    Returns
    -------
    mine, others : list of int
        Indices into ``ours`` and ``theirs`` of the rays compared: the points that get through
        in both programs.
    counts : dict
        ``points`` (those both programs trace), ``zemax`` and ``raycrafter`` (how many of them
        each stops), and ``differ`` (how many are stopped by one program and not the other).
    """
    if placed is None:
        placed = place_survivors(pairs, pattern_size, ours, theirs, survive)
    survivor_at = {point: survivor for survivor, point in enumerate(placed)}
    mine: list[int] = []
    others: list[int] = []
    differ = zemax_stops = raycrafter_stops = 0
    for point, other in pairs:
        zemax_through, raycrafter_through = bool(survive[other]), point in survivor_at
        zemax_stops += not zemax_through
        raycrafter_stops += not raycrafter_through
        differ += zemax_through != raycrafter_through
        if zemax_through and raycrafter_through:
            mine.append(survivor_at[point])
            others.append(other)
    counts = {
        "points": len(pairs),
        "zemax": zemax_stops,
        "raycrafter": raycrafter_stops,
        "differ": differ,
    }
    return mine, others, counts


# A spot figure draws at most this many rings of the hexapolar pattern: Zemax's 96 rings are
# 28 000 dots per field, which hide each other and make the page heavy.
DRAWN_RINGS = 12


def ring_and_place(point: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The ring of a hexapolar pattern that each point is on, and its place along that ring.

    Ring ``k`` holds ``6 k`` points after the ``1 + 3 k (k - 1)`` of the rings inside it; point 0
    is the centre (ring 0).

    Parameters
    ----------
    point : numpy.ndarray of int
        Indices into the pattern.

    Returns
    -------
    ring, place : numpy.ndarray of int
    """
    point = np.asarray(point, dtype=int)
    # 1 + 3 k (k + 1) points lie within ring k; invert for the smallest k that holds the point.
    ring = np.ceil((-3 + np.sqrt(9 + 12 * np.maximum(point, 0))) / 6).astype(int)
    ring = np.where(point <= 0, 0, ring)
    place = point - (1 + 3 * ring * (ring - 1))
    return ring, np.where(ring == 0, 0, place)


def coarse_pattern(rings: int, max_rings: int = DRAWN_RINGS) -> np.ndarray:
    """Which points of a hexapolar pattern of ``rings`` rings make one of at most ``max_rings``.

    Every ``step``-th ring, and on it every ``step``-th point, so that the drawn points are a
    hexapolar pattern themselves, at the same pupil points in both programs.

    Returns
    -------
    numpy.ndarray of bool
        One entry per point of the full pattern.
    """
    step = max(1, -(-rings // max_rings))  # ceil
    ring, place = ring_and_place(np.arange(1 + 3 * rings * (rings + 1)))
    return (ring % step == 0) & (place % step == 0)
