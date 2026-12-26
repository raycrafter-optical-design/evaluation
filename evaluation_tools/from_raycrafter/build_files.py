"""A ``.zmx`` of a build with any set of errors, folds and a return pass included (raycrafter
#257, stage B), written from the geometry of the file alone.

``perturbed_designs.with_errors`` writes one error of one lens met once. A real build has every
error at once, and light sent back by a mirror meets a lens a second time, where Zemax's local
axes are turned. Rather than a rule for each case, each surface is put where its part is in space:

1. The errors of length and of glass are written into the design's own surfaces (a longer gap, a
   thicker first glass, every radius scaled), on both passes of a part met twice. What is behind
   moves along, as in a lens tube.
2. The file's coordinate breaks and thicknesses are followed, which gives every surface's place
   and axes in space (``places``).
3. Each part with a decentre, tilt, turn or wedge is moved as one rigid body, all of its surfaces
   on both passes by the same motion (``_part_motion``). So how a tilt looks to the light that
   comes back is not assumed: it follows. A source error is every part and the image moved the
   other way, as the light of a Zemax file starts from its first surface.
4. Between two surfaces that no longer follow each other as in the file, one coordinate break
   (order 0: decentre, then tilts about x, the new y, the new z, right-handed, as
   ``coordbrk_tilt_order`` showed Zemax to turn) carries the axes from one to the next
   (``break_between``).

RayCrafter is not used here, nor its rules for signs. Its conventions enter as definitions only
(``raycrafter.core.perturbation``): x and y are the bench's, z runs along the light; a lens is
turned by ``Ry @ Rx`` about the middle of its thickness, a mirror about its vertex; a wedge turns
the back surface about its own vertex, in the lens's axes.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from evaluation_tools.from_raycrafter.perturbed_designs import (
    STOP_LINE,
    _parameter,
    _with_curvature_scaled,
    _with_thickness,
    coordinate_break,
)
from evaluation_tools.from_zemax.coordbrk_tilt_order import rotation_x, rotation_y, rotation_z
from evaluation_tools.from_zemax.zemax_text import join_surfaces, split_surfaces

SOURCE = -1  # the source's key in a build's errors, as RayCrafter's ``SOURCE_INDEX``
SAME_PLACE = 1e-12  # two transforms closer than this (mm, or a matrix element) are the same


@dataclass(frozen=True)
class Part:
    """One lens, or the mirror that sends the light back, and its surfaces in the file.

    Attributes
    ----------
    passes : tuple of (int, int)
        The first and last surface of each pass, in the order the light meets them; the same
        number twice for a mirror.
    gaps : tuple of int
        The surfaces whose thickness is the air behind the part: on the first pass, and the same
        air met again on the way back. Empty if the part has no gap error.
    """

    passes: tuple[tuple[int, int], ...]
    gaps: tuple[int, ...] = ()


@dataclass(frozen=True)
class Place:
    """Where a surface is in space: its axes (the columns of ``axes``) and its vertex (mm), in
    those of the file's surface 1."""

    axes: np.ndarray
    vertex: np.ndarray


def turned_xy(tilt_x_deg: float, tilt_y_deg: float) -> np.ndarray:
    """A build error's tilt: about x, then about the fixed y (``Ry @ Rx``), right-handed."""
    return rotation_y(tilt_y_deg) @ rotation_x(tilt_x_deg)


def _is_break(block: str) -> bool:
    return bool(re.search(r"(?m)^\s+TYPE COORDBRK\s*$", block))


def _break_values(block: str) -> list[float]:
    """The six parameters of a coordinate break: decentre x, y, tilt x, y, z and the order."""
    found = {
        int(match[1]): float(match[2]) for match in re.finditer(r"(?m)^\s+PARM (\d+) (\S+)", block)
    }
    values = [found.get(number, 0.0) for number in range(1, 7)]
    if values[5] != 0.0:
        raise ValueError("a coordinate break of order 1 is not followed here")
    return values


def places(blocks: list[str]) -> dict[int, Place]:
    """Each surface's place in space from surface 1 on (coordinate breaks left out), following
    the file's breaks and thicknesses."""
    axes, vertex = np.eye(3), np.zeros(3)
    found = {}
    for number in range(1, len(blocks)):
        block = blocks[number]
        if _is_break(block):
            x_mm, y_mm, tilt_x, tilt_y, tilt_z, _order = _break_values(block)
            vertex = vertex + axes @ np.array([x_mm, y_mm, 0.0])
            axes = axes @ rotation_x(tilt_x) @ rotation_y(tilt_y) @ rotation_z(tilt_z)
        else:
            found[number] = Place(axes, vertex)
        vertex = vertex + axes @ np.array([0.0, 0.0, _parameter(block, "DISZ")])
    return found


def zemax_tilts_deg(axes: np.ndarray) -> tuple[float, float, float]:
    """The tilts of an order 0 break (about x, the new y, the new z: ``Rx @ Ry @ Rz``) whose
    matrix is ``axes``."""
    tilt_y = math.asin(max(-1.0, min(1.0, float(axes[0, 2]))))
    tilt_x = math.atan2(-float(axes[1, 2]), float(axes[2, 2]))
    tilt_z = math.atan2(-float(axes[0, 1]), float(axes[0, 0]))
    return tuple(math.degrees(angle) + 0.0 for angle in (tilt_x, tilt_y, tilt_z))  # type: ignore


def break_between(before: Place, after: Place, comment: str) -> str:
    """The coordinate break, after a surface at ``before`` of no thickness, that puts the next
    surface at ``after``: the decentre, then the tilts, then its thickness along the new z."""
    axes = before.axes.T @ after.axes
    offset = before.axes.T @ (after.vertex - before.vertex)
    if abs(axes[2, 2]) < 0.1:
        raise ValueError("two surfaces square to each other need a break between them")
    thickness_mm = float(offset[2] / axes[2, 2])
    decentre_mm = tuple(float(offset[n] - thickness_mm * axes[n, 2]) for n in (0, 1))
    return coordinate_break(comment, thickness_mm, decentre_mm, zemax_tilts_deg(axes))


def _along_light(blocks: list[str], number: int) -> np.ndarray:
    """The bench's axes in the surface's own: x and y the same, z along the light that meets it
    (against the surface's z after an odd number of mirrors, where thicknesses are negative)."""
    lengths = (_parameter(blocks[n], "DISZ") for n in range(number - 1, 0, -1))
    last_length = next((length for length in lengths if length != 0.0), 1.0)
    return np.diag([1.0, 1.0, math.copysign(1.0, last_length)])


def _with_lengths_and_glass(
    blocks: list[str], parts: Mapping[int, Part], errors: Mapping[int, Mapping[str, float]]
) -> list[str]:
    """The surfaces with the gap, centre-thickness and focal-length errors of each part."""
    blocks = list(blocks)

    def lengthen(number: int, longer_mm: float) -> None:
        old_mm = _parameter(blocks[number], "DISZ")
        new_mm = old_mm + math.copysign(longer_mm, longer_mm * old_mm)
        if new_mm * old_mm <= 0.0:
            raise ValueError(f"surface {number}: no thickness left")
        blocks[number] = _with_thickness(blocks[number], new_mm)

    for key, given in errors.items():
        if key == SOURCE:
            if given.get("gap_mm"):
                lengthen(1, given["gap_mm"])
            continue
        part = parts[key]
        if given.get("gap_mm"):
            if not part.gaps:
                raise ValueError(f"part {key} has no gap of its own")
            for number in part.gaps:
                lengthen(number, given["gap_mm"])
        if given.get("centre_thickness_mm"):
            # The first glass of the first pass is the last of the way back
            lengthen(part.passes[0][0], given["centre_thickness_mm"])
            for _first, last in part.passes[1:]:
                lengthen(last - 1, given["centre_thickness_mm"])
        if given.get("focal_length_percent"):
            scale = 1.0 + given["focal_length_percent"] / 100.0
            for first, last in part.passes:
                for number in range(first, last + 1):
                    blocks[number] = _with_curvature_scaled(blocks[number], scale)
    return blocks


def _part_motion(
    blocks: list[str], nominal: Mapping[int, Place], part: Part, given: Mapping[str, float]
) -> dict[int, Place]:
    """Where a part's surfaces are once it is misplaced, on every pass (module docstring)."""
    first, last = part.passes[0]
    bench = nominal[first].axes @ _along_light(blocks, first)
    wedge = turned_xy(given.get("wedge_x_deg", 0.0), given.get("wedge_y_deg", 0.0))
    turn = turned_xy(given.get("tilt_x_deg", 0.0), given.get("tilt_y_deg", 0.0)) @ rotation_z(
        given.get("turn_deg", 0.0)
    )
    offset = np.array([given.get("decentre_x_mm", 0.0), given.get("decentre_y_mm", 0.0), 0.0])
    turn_in_space = bench @ turn @ bench.T
    wedge_in_space = bench @ wedge @ bench.T
    pivot = 0.5 * (nominal[first].vertex + nominal[last].vertex)

    backs = {last, *(back for back, _front in part.passes[1:])}  # met first on the way back
    moved = {}
    for start, end in part.passes:
        for number in range(start, end + 1):
            axes = nominal[number].axes
            if number in backs:
                axes = wedge_in_space @ axes
            moved[number] = Place(
                turn_in_space @ axes,
                pivot + turn_in_space @ (nominal[number].vertex - pivot) + bench @ offset,
            )
    return moved


def _seen_from_source(place: Place, given: Mapping[str, float]) -> Place:
    """A place in the axes of a source that is itself misplaced: decentred, and turned about
    where the axis crosses it (surface 1's vertex)."""
    turn = turned_xy(given.get("tilt_x_deg", 0.0), given.get("tilt_y_deg", 0.0))
    offset = np.array([given.get("decentre_x_mm", 0.0), given.get("decentre_y_mm", 0.0), 0.0])
    return Place(turn.T @ place.axes, turn.T @ (place.vertex - offset))


def _with_stop_in_front(header: str, blocks: list[str]) -> tuple[list[str], int]:
    """The surfaces with the stop on a plane of its own as surface 1, and how many surfaces were
    added: RayCrafter's light is set by its source, so it does not move with the first lens."""
    held = [number for number, block in enumerate(blocks) if STOP_LINE.search(block)]
    if held != [1] or not re.search(r"(?m)^ENPD ", header):
        raise ValueError("the stop is not surface 1 with an entrance pupil's diameter")
    if not re.search(r"(?m)^\s+GLAS ", blocks[1]):
        return list(blocks), 0
    plane = "SURF 0\n  COMM the stop, kept in place\n  TYPE STANDARD\n  STOP\n  CURV 0.0\n"
    freed = STOP_LINE.sub("", blocks[1], count=1)
    return [blocks[0], plane + "  DISZ 0.0\n", freed, *blocks[2:]], 1


def _same(first: np.ndarray, second: np.ndarray) -> bool:
    return bool(np.abs(first - second).max() < SAME_PLACE)


def with_build(
    text: str, parts: Mapping[int, Part], errors: Mapping[int, Mapping[str, float]]
) -> str:
    """The file's text with the errors of a whole build (module docstring).

    Parameters
    ----------
    text : str
        The design's own ``.zmx``.
    parts : mapping of int to Part
        By RayCrafter's element index, each part's surfaces in ``text``.
    errors : mapping of int to mapping
        By element index (``SOURCE`` for the source), the errors named as
        ``raycrafter.core.perturbation.ElementErrors`` names them.
    """
    errors = {  # plain floats: numpy's would be written as "np.float64(...)"
        key: {name: float(value) for name, value in given.items()} for key, given in errors.items()
    }
    header, blocks, tail = split_surfaces(text)
    blocks, added = _with_stop_in_front(header, blocks)
    parts = {
        key: Part(
            tuple((first + added, last + added) for first, last in part.passes),
            tuple(number + added for number in part.gaps),
        )
        for key, part in parts.items()
    }
    blocks = _with_lengths_and_glass(blocks, parts, errors)
    nominal = places(blocks)
    wanted = dict(nominal)
    for key, given in errors.items():
        if key != SOURCE:
            wanted.update(_part_motion(blocks, nominal, parts[key], given))
    if SOURCE in errors:
        wanted = {
            number: place if number == 1 else _seen_from_source(place, errors[SOURCE])
            for number, place in wanted.items()
        }

    written = blocks[:1]
    numbers = sorted(nominal)
    for number, following in zip(numbers, [*numbers[1:], None], strict=True):
        if following is None:
            written.append(blocks[number])
            break
        now = (wanted[number], wanted[following])
        before = (nominal[number], nominal[following])
        as_in_file = _same(now[0].axes.T @ now[1].axes, before[0].axes.T @ before[1].axes) and (
            _same(
                now[0].axes.T @ (now[1].vertex - now[0].vertex),
                before[0].axes.T @ (before[1].vertex - before[0].vertex),
            )
        )
        if as_in_file:
            written += blocks[number:following]
        else:
            written.append(_with_thickness(blocks[number], 0.0))
            written.append(break_between(*now, "to where the next surface is"))
    return join_surfaces(header, written, tail)
