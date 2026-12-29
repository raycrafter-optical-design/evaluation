"""Export a bench that has vendors' black boxes in it, which RayCrafter's own export refuses.

RayCrafter writes a ``.zmx`` only of what Zemax can trace without the vendor's file. For a bench
whose last elements are black boxes (a scan engine in front of an objective, say, or a scan
lens, a tube lens and an objective one behind another), this module has RayCrafter export
everything in front of the first box, with the image plane on that box's input plane, and puts
three flat surfaces in air behind that for each box, in place of the box (``from_zemax/
black_box_splice.py`` says what they are). ``make_zemax_reference.py`` replaces them by the
vendor's own surfaces just before Zemax loads the file, so that Zemax traces the real boxes. The
committed ``.zmx`` is therefore a placeholder file: it is fully determined by the ``.raycrafter``
(and checked as every export is), and holds nothing of the vendor's.

The geometry is the box's, as RayCrafter has it (``whitebox.surrogate``): the input plane (where
the surrogate was fitted, the vendor's back aperture) is ``lens_front_z_mm`` behind the box's
front on the bench, the output plane ``output_plane_z_mm`` behind the input plane. The first
plane may be in front of the last part before it (a scan lens's back aperture lies between its
scanner's mirrors): the gap to it is then negative, as the vendor's own file has it for a box
whose box surface lies in front of its input plane.

The first plane is not always where the surrogate was fitted: the vendor's file may have another
plane of its own between the two (``PLANE_BEFORE_LENS_MM``). All between the bench and the box is air, so
where the plane is changes no ray, but the placeholder has the vendor's gaps or is refused.

A box turned round on the bench (``flipped``: a tube lens used from its focus side, whose
surrogate is then used as its inverse) is the vendor's other file of the same lens. Light
enters at the box's front, which is where the vendor's black-box surface is in that file, and
leaves ``output_plane_z_mm - lens_front_z_mm`` behind it. Its placeholder is named for the part
with ``TURNED_ROUND_SUFFIX``, has no gap before its box, and the gap behind it runs from there. A
file that has its last plane at ``PLANE_BEFORE_LENS_MM`` too is that much longer.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from raycrafter import Bench
from raycrafter.core.availability import has_afocal_output
from raycrafter.lenscatalog import whitebox

from evaluation_tools.from_zemax import black_box_splice as splice

NEAREST_IMAGE_MM = 1.0  # RayCrafter keeps its image plane at least this far behind the last part
# Where both of a lens's vendor files (light in at the scanner's side, and turned round) have a plane
# beside the lens on its scanner's side: the thread of its mount, this far from the lens. Zemax's
# rays through the turned-round file say so too (``blackbox/turned_round_check.py``).
PLANE_BEFORE_LENS_MM = {"Thorlabs LSM54-850": 4.7}
GAP_TOLERANCE_MM = 1e-6  # how well the export's last gap must be the one expected


@dataclass(frozen=True)
class Planes:
    """Where a black box's three placeholder surfaces are on the bench (z in mm, along the light)."""

    placeholder_part: str  # the name in the placeholder's comment (and in ``black_box_files``)
    input_z_mm: float  # the first surface
    box_z_mm: float  # the black-box surface
    output_z_mm: float  # the last surface

    @property
    def inner_gaps_mm(self) -> tuple[float, float]:
        """The gaps from the first surface to the box, and from the box to the last surface."""
        return self.box_z_mm - self.input_z_mm, self.output_z_mm - self.box_z_mm


def black_boxes(bench: Bench) -> list[Any]:
    """The bench's black-box elements, in order."""
    return [element for element in bench.elements if element.is_black_box]


def planes_of(box: Any) -> Planes:
    """Where a box's placeholder surfaces are (see the module's text for a box turned round)."""
    return planes_at(box.part_number, box.front_z_mm, box.flipped)


def planes_at(part_number: str, front_z_mm: float, flipped: bool) -> Planes:
    """``planes_of`` a part whose first face on the bench is at ``front_z_mm``."""
    surrogate = whitebox.surrogate(part_number)
    before_mm = PLANE_BEFORE_LENS_MM.get(part_number)
    body_mm = surrogate.output_plane_z_mm - surrogate.lens_front_z_mm
    if flipped:
        return Planes(
            part_number + splice.TURNED_ROUND_SUFFIX,
            front_z_mm,
            front_z_mm,
            front_z_mm + body_mm + (before_mm or 0.0),
        )
    return Planes(
        part_number,
        front_z_mm - (surrogate.lens_front_z_mm if before_mm is None else before_mm),
        front_z_mm,
        front_z_mm + body_mm,
    )


def input_plane_z_mm(box: Any) -> float:
    """z on the bench of a black box's first placeholder surface (the vendor's surface in front
    of the box, or for a box turned round the box itself)."""
    return planes_of(box).input_z_mm


def check_exportable(bench: Bench) -> list[Any]:
    """The black boxes of a bench that can be exported, in order, checked.

    Raises
    ------
    ValueError
        If there is no box, or a part is behind a box, or nothing is in front of the first, or an
        evaluation plane separate from the image is set, or a box starts in front of the previous
        one's end.
    """
    boxes = black_boxes(bench)
    if not boxes:
        raise ValueError("expected a black box on the bench, found none")
    behind = [element for element in bench.elements if element.index > boxes[0].index]
    if any(not element.is_black_box for element in behind):
        raise ValueError("a black box with elements behind it is not exported (only the last ones)")
    if boxes[0].index == bench.elements[0].index:
        raise ValueError("a bench of black boxes alone has nothing in front of it to export")
    if bench.evaluation_plane is not None and bench.evaluation_plane != bench.image_z_mm:
        raise ValueError("an evaluation plane apart from the image is not exported with a box")
    ends_mm = planes_of(boxes[0]).output_z_mm
    for box in boxes[1:]:
        planes = planes_of(box)
        if planes.input_z_mm < ends_mm:
            raise ValueError(f"{box.part_number} starts in front of the end of the box before it")
        ends_mm = planes.output_z_mm
    return boxes


def with_placeholders(text: str, placed: list[tuple[Planes, float]], first_gap_mm: float) -> str:
    """The exported text of the bench in front of the boxes, with each box's placeholder put in
    front of the image surface (which the file keeps as its last).

    Parameters
    ----------
    text : str
        The export of the bench with its boxes taken out and the image plane at ``image_z_mm``.
    placed : list of (Planes, float)
        Each box's planes, in order, and the gap (mm) behind its last plane to what follows (the
        next box's first plane, or the bench's image plane).
    first_gap_mm : float
        The gap from the last surface in front of the boxes to the first plane (negative if the
        plane is in front of that surface's place on the bench).
    """
    header, blocks, trailer = splice.split_surfaces(text)
    image = blocks[-1]
    blocks[-2] = splice.with_thickness(blocks[-2], first_gap_mm)
    inserted: list[list[str]] = []
    for planes, last_gap_mm in placed:
        thicknesses = (*planes.inner_gaps_mm, last_gap_mm)
        inserted += splice.placeholder_blocks(
            planes.placeholder_part, len(blocks) - 1 + len(inserted), thicknesses
        )
    return splice.joined(header, blocks[:-1] + inserted + [image], trailer)


def with_afocal_image_space(text: str, afocal: bool) -> str:
    """The file with "Afocal Image Space" ticked or not (the seventh number of ``FTYP``).

    RayCrafter writes it for the bench it exports, which ends in front of the box: the light
    there leaves collimated, which the whole system does not.
    """
    lines = []
    for line in text.split("\n"):
        words = line.split()
        if words[:1] == ["FTYP"]:
            words[7] = "1" if afocal else "0"
            line = " ".join(words)
        lines.append(line)
    return "\n".join(lines)


def export_with_boxes(bench: Bench, save_zmx: Callable[[Bench], str]) -> str:
    """The text of the ``.zmx`` of a bench with black boxes at its end, each a placeholder.

    Parameters
    ----------
    bench : Bench
        The bench; it is changed (the boxes taken out, the image plane moved), so pass a copy
        that is not used again.
    save_zmx : callable
        Writes the bench with RayCrafter's export and returns the text (the caller says what to
        do with RayCrafter's warnings).

    Raises
    ------
    ValueError
        See ``check_exportable``; also if the image plane is in front of the last box's end, or
        if the export's last gap is not the one a part in front of the first box should have.
    """
    boxes = check_exportable(bench)
    planes = [planes_of(box) for box in boxes]
    image_z_mm = bench.image_z_mm
    if image_z_mm < planes[-1].output_z_mm:
        raise ValueError("the image plane is in front of the box's output plane")
    previous = bench.elements[
        [element.index for element in bench.elements].index(boxes[0].index) - 1
    ]
    first_z_mm = planes[0].input_z_mm
    # RayCrafter keeps its image plane clear of the last part: where the first plane is in
    # front of that, the gap in the file is corrected afterwards (it may be negative).
    exported_image_z_mm = max(first_z_mm, previous.back_z_mm + NEAREST_IMAGE_MM)
    afocal = has_afocal_output(bench.state())  # of the whole system, boxes and all
    for box in sorted(boxes, key=lambda each: each.index, reverse=True):
        bench.delete_element(box.index)
    bench.set_image_z(exported_image_z_mm)
    text = with_afocal_image_space(save_zmx(bench), afocal)
    blocks = splice.split_surfaces(text)[1]
    expected_mm = exported_image_z_mm - previous.back_z_mm
    if abs(splice.thickness_of(blocks[-2]) - expected_mm) > GAP_TOLERANCE_MM:
        raise ValueError(
            f"the export's gap to the image is {splice.thickness_of(blocks[-2])} mm, not the "
            f"{expected_mm} mm between {previous} and the image plane: the gap before the "
            "boxes cannot be set"
        )
    behind_mm = [
        following.input_z_mm - each.output_z_mm for each, following in zip(planes, planes[1:])
    ]
    behind_mm.append(image_z_mm - planes[-1].output_z_mm)
    return with_placeholders(text, list(zip(planes, behind_mm)), first_z_mm - previous.back_z_mm)
