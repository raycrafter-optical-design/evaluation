"""What Zemax's saved file holds that its ``system.json`` does not, for the prescription comparison:
cylinders and rectangular lenses (raycrafter #365, #403), and obstructions (raycrafter #374).

RayCrafter's export writes a cylinder turned by 0 degrees (power in y) as Zemax's ``TOROIDAL``
with its curve in y and a flat x-z section, and one turned by 90 degrees (power in x) as a
``TOROIDAL`` flat in y with the cylinder's radius as its radius of rotation (``PARM 1``; 0 is
flat). A rectangular lens is clipped by a rectangular aperture (``SQAP``, half its width and
height), and Zemax's semi-diameter is then the circle round its corners, no size of the part.
An obstruction is a flat surface with a circular obscuration (``OBSC``, its radius), whose
semi-diameter Zemax works out from the beam, again no size of the part.

Zemax's ``system.json`` holds none of the radius of rotation, the rectangle or the obscuration's
radius, so they are read from the file as Zemax saved it (``as_exported/saved_by_zemax.zmx``),
never from the export.
:func:`with_saved_shapes` adds them to the surfaces of ``system.json``; :func:`project_shapes`
says what the project's lens should have.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

SAVED_FILE = "saved_by_zemax.zmx"
QUARTER_TURN_DEG = 90.0


def read_saved_text(path: Path) -> str:
    """A ``.zmx`` as Zemax saves it: UTF-16 with a byte-order mark, or plain text."""
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8", errors="replace")


def saved_shapes(text: str) -> dict[int, dict[str, Any]]:
    """Each surface's radius of rotation (a ``TOROIDAL``'s ``PARM 1``, in mm; None where it is
    0, Zemax's flat), rectangular aperture half widths (``SQAP``, x and y, mm) and obscuration
    radius (``OBSC``'s second number, mm), by number. Only the surfaces that have one of them are
    listed."""
    shapes: dict[int, dict[str, Any]] = {}
    number, toroidal = None, False
    for line in text.splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == "SURF":
            number, toroidal = int(words[1]), False
        elif number is None:
            continue
        elif words[:2] == ["TYPE", "TOROIDAL"]:
            toroidal = True
        elif toroidal and words[:2] == ["PARM", "1"]:
            radius = float(words[2])
            shapes.setdefault(number, {})["x_radius_mm"] = None if radius == 0 else radius
        elif words[0] == "SQAP":
            shapes.setdefault(number, {})["rectangle_half_mm"] = [float(words[1]), float(words[2])]
        elif words[0] == "OBSC":
            shapes.setdefault(number, {})["obscuration_radius_mm"] = float(words[2])
    return shapes


def with_saved_shapes(system: dict, folder: Path) -> dict:
    """``system`` with ``x_radius_mm`` (a toroid's radius of rotation), ``rectangle_half_mm`` and
    ``obscuration_radius_mm`` on the surfaces that have them in ``folder/saved_by_zemax.zmx``. Unchanged if the run kept
    no such file (a bench with a vendor's black box)."""
    path = folder / SAVED_FILE
    if not path.exists():
        return system
    shapes = saved_shapes(read_saved_text(path))
    surfaces = [{**surface, **shapes.get(surface["surface"], {})} for surface in system["surfaces"]]
    return {**system, "surfaces": surfaces}


def is_quarter_turned(element: dict) -> bool:
    """Whether a lens is turned by 90 degrees (or 270) about the axis."""
    return round(element.get("rotation_deg", 0.0)) % 180 == QUARTER_TURN_DEG


def project_shapes(element: dict, faces: list[dict]) -> list[dict[str, Any]]:
    """What each face of a project's lens should be in Zemax, beyond its radius.

    Returns one dict per face: ``y_radius_mm`` (the radius in the y-z section, which Zemax's
    radius is), ``x_radius_mm`` (a cylinder's radius when its power is in x, else None: only
    compared on a toroid) and ``rectangle_half_mm`` (half the width and height of a rectangular
    lens, swapped when turned by 90 degrees; None for a round one).
    """
    turned = is_quarter_turned(element)
    rectangle = element.get("rectangle_mm")
    half = None
    if rectangle:
        half = [rectangle[0] / 2, rectangle[1] / 2]
        half = half[::-1] if turned else half
    shapes = []
    for face in faces:
        radius = face["radius_mm"]
        in_x = bool(face.get("cylinder")) and turned
        shapes.append(
            {
                "y_radius_mm": None if in_x else radius,
                "x_radius_mm": radius if in_x else None,
                "rectangle_half_mm": half,
            }
        )
    return shapes
