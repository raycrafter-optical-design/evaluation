"""RayCrafter's ray diagram as the evaluation pages draw it (drawing only, no analysis changes).

RayCrafter colours rays by wavelength by default, so a scan at one wavelength is one colour.
A scan is drawn with the colour rule "angle" instead (equal angles share a colour), as Zemax's
layout does by field. Our benches also hold a few extra fields at other wavelengths (one per
wavelength, for the chromatic rows); they do not make the design a several-wavelength one. A
design with fields at several wavelengths each at several angles keeps the wavelength colours.

A design with scanning mirrors is drawn by RayCrafter in the section it scans in, or in both, with
the ends and the middle of the scan in their colours: give ``ray_diagram`` the bench as saved, not
one whose scanners were stopped for the comparison, or the scan is lost. ``scan_caption`` says what
the picture then shows.
"""

from __future__ import annotations

import math
from typing import Any

PLAIN_CAPTION = "RayCrafter's own ray diagram."


def scan_caption(project: dict[str, Any]) -> str:
    """What RayCrafter's ray diagram of a project file shows, in a sentence.

    Parameters
    ----------
    project : dict
        The ``.raycrafter`` file. A scanning mirror has a ``scan``; its ``turn_deg`` (0 is +x, 90
        is +y) is the direction it sweeps the light along.
    """
    turns = [
        math.radians(element["turn_deg"])
        for element in project.get("elements", [])
        if element.get("scan")
    ]
    if not turns:
        return PLAIN_CAPTION
    in_x = [abs(math.cos(turn)) > abs(math.sin(turn)) for turn in turns]
    if all(in_x):
        seen = "from above, as it scans in x"
    elif not any(in_x):
        seen = "from the side, as it scans in y"
    else:
        seen = "from above (the X scan) and from the side (the Y scan)"
    return f"RayCrafter: the bench {seen}, with the ends and the middle of the scan."


def position_of(field: Any) -> tuple:
    """What the "angle" rule tells fields apart by: beam angles, or an object point's place."""
    return tuple(
        getattr(field, name, None)
        for name in ("angle_deg", "angle_x_deg", "height_x_mm", "height_y_mm")
    )


def colour_by_angle(bench: Any) -> bool:
    """True for a scan: the first field's wavelength is at two or more angles, and no other
    wavelength has more than one field."""
    fields = bench.fields
    primary = fields[0].wavelength_nm
    at_primary = [field for field in fields if field.wavelength_nm == primary]
    if len({position_of(field) for field in at_primary}) < 2:
        return False
    others = [field.wavelength_nm for field in fields if field.wavelength_nm != primary]
    return len(others) == len(set(others))


def ray_diagram(bench: Any) -> Any:
    """The bench's ray-diagram figure, coloured by angle where ``colour_by_angle``.

    The colour rule is put back afterwards; it changes no trace, only the colours drawn.
    """
    if bench.colour_rule != "wavelength" or not colour_by_angle(bench):
        return bench.plot("ray_diagram")
    bench.set_colour_rule("angle")
    try:
        return bench.plot("ray_diagram")
    finally:
        bench.set_colour_rule("wavelength")
