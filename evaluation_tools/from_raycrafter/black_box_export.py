"""Export a bench that has a vendor's black box in it, which RayCrafter's own export refuses.

RayCrafter writes a ``.zmx`` only of what Zemax can trace without the vendor's file. For a bench
whose last element is a black box (a scan engine in front of an objective, say), this module has
RayCrafter export everything in front of the box, with the image plane on the box's input plane,
and puts three flat surfaces in air behind that, in place of the box (``from_zemax/
black_box_splice.py`` says what they are). ``make_zemax_reference.py`` replaces them by the
vendor's own surfaces just before Zemax loads the file, so that Zemax traces the real box. The
committed ``.zmx`` is therefore a placeholder file: it is fully determined by the ``.raycrafter``
(and checked as every export is), and holds nothing of the vendor's.

The geometry is the box's, as RayCrafter has it (``whitebox.surrogate``): the input plane (where
the surrogate was fitted, the vendor's back aperture) is ``lens_front_z_mm`` behind the box's
front on the bench, the output plane ``output_plane_z_mm`` behind the input plane.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from raycrafter import Bench
from raycrafter.core.availability import has_afocal_output
from raycrafter.lenscatalog import whitebox

from evaluation_tools.from_zemax import black_box_splice as splice

NEAREST_IMAGE_MM = 1.0  # RayCrafter keeps its image plane at least this far behind the last part


def black_boxes(bench: Bench) -> list[Any]:
    """The bench's black-box elements, in order."""
    return [element for element in bench.elements if element.is_black_box]


def input_plane_z_mm(box: Any) -> float:
    """z on the bench of a black box's input plane (the vendor's surface in front of the box)."""
    return box.front_z_mm - whitebox.surrogate(box.part_number).lens_front_z_mm


def check_exportable(bench: Bench) -> Any:
    """The one black box of a bench that can be exported, checked.

    Raises
    ------
    ValueError
        If there is more than one box, or it is not the bench's last element, or an evaluation
        plane separate from the image is set, or there is no room for the image plane in front
        of the box's input plane.
    """
    boxes = black_boxes(bench)
    if len(boxes) != 1:
        raise ValueError(f"expected one black box on the bench, found {len(boxes)}")
    box = boxes[0]
    if box.index != bench.elements[-1].index:
        raise ValueError("a black box with elements behind it is not exported (only a last one)")
    if len(bench.elements) < 2:
        raise ValueError("a bench of a black box alone has nothing in front of it to export")
    if bench.evaluation_plane is not None and bench.evaluation_plane != bench.image_z_mm:
        raise ValueError("an evaluation plane apart from the image is not exported with a box")
    previous = bench.elements[-2]
    if input_plane_z_mm(box) < previous.back_z_mm + NEAREST_IMAGE_MM:
        raise ValueError(
            f"the box's input plane is less than {NEAREST_IMAGE_MM} mm behind {previous}"
        )
    return box


def with_placeholder(
    text: str, part_number: str, thicknesses_mm: tuple[float, float, float]
) -> str:
    """The exported text of the bench in front of the box, with the box's placeholder put in
    front of the image surface (which the file keeps as its last)."""
    header, blocks, trailer = splice.split_surfaces(text)
    image = blocks[-1]
    placeholder = splice.placeholder_blocks(part_number, len(blocks) - 1, thicknesses_mm)
    return splice.joined(header, blocks[:-1] + placeholder + [image], trailer)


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
    """The text of the ``.zmx`` of a bench with a black box in it, the box a placeholder.

    Parameters
    ----------
    bench : Bench
        The bench; it is changed (the box taken out, the image plane moved), so pass a copy
        that is not used again.
    save_zmx : callable
        Writes the bench with RayCrafter's export and returns the text (the caller says what to
        do with RayCrafter's warnings).

    Raises
    ------
    ValueError
        See ``check_exportable``.
    """
    box = check_exportable(bench)
    surrogate = whitebox.surrogate(box.part_number)
    input_z_mm = input_plane_z_mm(box)
    output_z_mm = input_z_mm + surrogate.output_plane_z_mm
    thicknesses = (
        surrogate.lens_front_z_mm,  # to the box's surface, which is behind the plane or in front
        surrogate.output_plane_z_mm - surrogate.lens_front_z_mm,
        bench.image_z_mm - output_z_mm,  # on to the image plane of the bench
    )
    if thicknesses[2] < 0:
        raise ValueError("the image plane is in front of the box's output plane")
    afocal = has_afocal_output(bench.state())  # of the whole system, box and all
    bench.delete_element(box.index)
    bench.set_image_z(input_z_mm)
    text = with_afocal_image_space(save_zmx(bench), afocal)
    return with_placeholder(text, box.part_number, thicknesses)
