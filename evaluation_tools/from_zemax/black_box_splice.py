"""Put a vendor's black box into an exported ``.zmx`` that holds a placeholder for it.

RayCrafter cannot write a black box to a ``.zmx`` (Zemax needs the vendor's own file), and the
vendor's file may not be committed. So the exported file of a bench with a black box holds three
flat surfaces in air in its place, each with a comment that begins ``BLACK BOX PLACEHOLDER``
(``from_raycrafter/black_box_export.py`` writes them)::

    SURF 7   COMM BLACK BOX PLACEHOLDER Pacific Optica Cousa: back aperture plane   DISZ -1
    SURF 8   COMM BLACK BOX PLACEHOLDER Pacific Optica Cousa: box                   DISZ 65.116
    SURF 9   COMM BLACK BOX PLACEHOLDER Pacific Optica Cousa: output plane          DISZ <gap>

These are the surfaces of the vendor's file: the plane where its rays enter, the black-box
surface, and the plane where they leave. ``spliced`` takes the vendor's three surfaces (from its
lens file) instead, with the gap behind the output plane the placeholder has, and numbers every
surface again. The vendor's stop mark is dropped: the bench's own surface is the stop.

The placeholder carries RayCrafter's idea of the box's geometry (the two thicknesses); ``spliced``
stops if the vendor's file has other numbers, as RayCrafter's box would then be somewhere else.

This module uses the standard library only: ``make_zemax_reference.py`` runs on the Zemax PC,
which has no RayCrafter.
"""

from __future__ import annotations

from pathlib import Path

from evaluation_tools.from_zemax.zemax_glass import zmx_text

PLACEHOLDER = "BLACK BOX PLACEHOLDER"
ROLES = ("back aperture plane", "box", "output plane")
# A box turned round on the bench (a tube lens used from its focus side) is a different vendor
# file (the "Forward" file of the same lens, whose black-box surface is where the light enters),
# so its placeholder is named for the part with this suffix, and its first plane has no gap.
TURNED_ROUND_SUFFIX = " (turned round)"
BOX_TYPE = "BLACKBOX"
GEOMETRY_TOLERANCE_MM = 1e-9
# Lines of a vendor surface that are not kept: ids and labels the file's own numbering uses, and
# the stop mark (the bench has its own stop).
DROPPED_KEYWORDS = ("SSID", "SLAB", "STOP")


def read_zmx_text(path: Path) -> str:
    """A ``.zmx`` as text with plain line endings; Zemax's own files are UTF-16."""
    return zmx_text(path.read_bytes()).replace("\r\n", "\n")


def split_surfaces(text: str) -> tuple[list[str], list[list[str]], list[str]]:
    """The lines before the first surface, each surface's lines, and the lines after the last.

    A surface is its ``SURF`` line and the indented (or empty) lines that follow it.
    """
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    header: list[str] = []
    blocks: list[list[str]] = []
    trailer: list[str] = []
    for line in lines:
        if line.startswith("SURF "):
            blocks.append([line])
        elif blocks and not trailer and (line.startswith(" ") or line == ""):
            blocks[-1].append(line)
        elif blocks:
            trailer.append(line)
        else:
            header.append(line)
    return header, blocks, trailer


def value_of(block: list[str], keyword: str) -> str | None:
    """The rest of the first line of a surface that begins with ``keyword``, or None."""
    for line in block[1:]:
        words = line.split(None, 1)
        if words and words[0] == keyword:
            return words[1] if len(words) > 1 else ""
    return None


def thickness_of(block: list[str]) -> float:
    """A surface's ``DISZ`` (mm); infinity is ``inf``."""
    value = value_of(block, "DISZ")
    if value is None:
        raise ValueError(f"surface {block[0]!r} has no DISZ")
    return float("inf") if value.strip().upper() == "INFINITY" else float(value)


def with_thickness(block: list[str], thickness_mm: float) -> list[str]:
    """The surface with its ``DISZ`` set."""
    return [f"  DISZ {thickness_mm!r}" if line.split()[:1] == ["DISZ"] else line for line in block]


def comment_of(block: list[str]) -> str:
    """A surface's ``COMM`` text, or ""."""
    return (value_of(block, "COMM") or "").strip()


def placeholder_comment(part_number: str, role: str) -> str:
    """The comment of one placeholder surface."""
    return f"{PLACEHOLDER} {part_number}: {role}"


def placeholder_blocks(
    part_number: str, first_number: int, thicknesses_mm: tuple[float, float, float]
) -> list[list[str]]:
    """The three surfaces that stand for a black box: flat, in air, with the thicknesses given
    (input plane to box, box to output plane, output plane to what follows)."""
    return [
        [
            f"SURF {first_number + offset}",
            f"  COMM {placeholder_comment(part_number, role)}",
            "  TYPE STANDARD",
            "  CURV 0.0",
            "  MIRR 2 0",
            f"  DISZ {thickness!r}",
        ]
        for offset, (role, thickness) in enumerate(zip(ROLES, thicknesses_mm, strict=True))
    ]


def joined(header: list[str], blocks: list[list[str]], trailer: list[str]) -> str:
    """The text of a file from its parts, with its surfaces numbered from 0 in order."""
    numbered = []
    for number, block in enumerate(blocks):
        numbered.append([f"SURF {number}", *block[1:]])
    lines = header + [line for block in numbered for line in block] + trailer
    return "\n".join(lines) + "\n"


def placeholder_at(blocks: list[list[str]], part_number: str) -> int | None:
    """The index in ``blocks`` of a part's first placeholder surface, or None.

    Raises
    ------
    ValueError
        If the three surfaces are not there in order, one after the other.
    """
    wanted = [placeholder_comment(part_number, role) for role in ROLES]
    found = [number for number, block in enumerate(blocks) if comment_of(block) in wanted]
    if not found:
        return None
    if [comment_of(blocks[number]) for number in found] != wanted or found != list(
        range(found[0], found[0] + 3)
    ):
        raise ValueError(f"the placeholder of {part_number} is not three surfaces in order")
    return found[0]


def placeholder_parts(text: str) -> list[str]:
    """The part numbers of the black boxes the file holds a placeholder for, in order."""
    parts = []
    for block in split_surfaces(text)[1]:
        comment = comment_of(block)
        role = comment.rsplit(": ", 1)[-1]
        if comment.startswith(PLACEHOLDER) and role == ROLES[0]:
            parts.append(comment[len(PLACEHOLDER) :].strip().rsplit(": ", 1)[0])
    return parts


def has_placeholder(text: str) -> bool:
    """Whether a ``.zmx`` has a black box's placeholder in it."""
    return bool(placeholder_parts(text))


def vendor_surfaces(vendor_text: str) -> list[list[str]]:
    """The vendor's input plane, black-box surface and output plane, as in its file.

    Raises
    ------
    ValueError
        If the file does not have exactly one black-box surface with a surface on each side.
    """
    blocks = split_surfaces(vendor_text)[1]
    boxes = [n for n, block in enumerate(blocks) if value_of(block, "TYPE") == BOX_TYPE]
    if len(boxes) != 1 or boxes[0] == 0 or boxes[0] + 1 >= len(blocks):
        raise ValueError(f"expected one black-box surface with a plane each side, found {boxes}")
    return blocks[boxes[0] - 1 : boxes[0] + 2]


def kept_lines(block: list[str]) -> list[str]:
    """A vendor surface without the lines that belong to its own file's numbering and stop."""
    return [line for line in block if not line.split() or line.split()[0] not in DROPPED_KEYWORDS]


def spliced(exported_text: str, vendor_text: str, part_number: str) -> str:
    """The exported file with the vendor's surfaces in place of the part's placeholder.

    Parameters
    ----------
    exported_text : str
        The ``.zmx`` RayCrafter exported (``from_raycrafter/black_box_export.py``).
    vendor_text : str
        The vendor's lens file (``read_zmx_text``).
    part_number : str
        The part named in the placeholder, e.g. ``"Pacific Optica Cousa"``. For a box turned round
        on the bench it ends with ``TURNED_ROUND_SUFFIX``, and ``vendor_text`` is the vendor's
        file of the lens used that way: its first surface (an object a focal length in front of
        the box) is given the placeholder's gap to the box, and only the box's length is checked.

    Returns
    -------
    str
        The combined file. The vendor's output plane has the gap the placeholder has behind it.

    Raises
    ------
    ValueError
        If the file has no placeholder for the part, or the vendor's two first thicknesses are not
        those the placeholder has (RayCrafter's box would be somewhere else; for a box turned round,
        only the second), or the vendor's file is not a box with a plane each side.
    """
    header, blocks, trailer = split_surfaces(exported_text)
    first = placeholder_at(blocks, part_number)
    if first is None:
        raise ValueError(f"the file has no placeholder for {part_number}")
    standing_in = blocks[first : first + 3]
    plane_in, box, plane_out = vendor_surfaces(vendor_text)
    # A box turned round: the vendor's first surface is where its object is (a focal distance in
    # front of the box), which RayCrafter's box does not know. The plane keeps the placeholder's
    # gap to the box (none), and only the box's own length is checked.
    turned_round = part_number.endswith(TURNED_ROUND_SUFFIX)
    to_check = [(ROLES[1], box, standing_in[1])]
    if not turned_round:
        to_check.insert(0, (ROLES[0], plane_in, standing_in[0]))
    for role, theirs, ours in to_check:
        if abs(thickness_of(theirs) - thickness_of(ours)) > GEOMETRY_TOLERANCE_MM:
            raise ValueError(
                f"{part_number}, {role}: the vendor's file has {thickness_of(theirs)} mm to the "
                f"next surface, RayCrafter's box {thickness_of(ours)} mm"
            )
    first_plane = kept_lines(plane_in)
    if turned_round:
        first_plane = with_thickness(first_plane, thickness_of(standing_in[0]))
    replaced = [
        first_plane,
        kept_lines(box),
        with_thickness(kept_lines(plane_out), thickness_of(standing_in[2])),
    ]
    blocks[first : first + 3] = replaced
    return joined(header, blocks, trailer)
