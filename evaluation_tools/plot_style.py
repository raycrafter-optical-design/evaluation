"""One colour and marker for each program, on every plot of the site.

Wherever Zemax's points or lines share a plot with another program's, Zemax is red, RayCrafter
is blue and Optiland is amber. The colours are of the Okabe-Ito set, which stays apart under the
common forms of colour blindness; the markers differ as well (Zemax an open circle, RayCrafter a
filled diamond, Optiland a filled triangle), and the lightness differs too, so that a
black-and-white print still tells them apart. Use these constants, never a hex code, for a
program's data in a figure.

Spot diagrams are the exception to the marker shapes: there every program is a small filled dot
(``spot_marks``) and only the colour tells them apart.
"""

from __future__ import annotations

ZEMAX_COLOUR = "#d62728"
RAYCRAFTER_COLOUR = "#0072b2"
OPTILAND_COLOUR = "#e69f00"
# Optiland's own analysis as it comes (a second series of Optiland's), darker than its first.
OPTILAND_SECOND_COLOUR = "#8c510a"

# Matplotlib keyword arguments of each program's points.
ZEMAX_MARKS = {
    "color": ZEMAX_COLOUR,
    "ls": "none",
    "marker": "o",
    "ms": 6,
    "mfc": "none",
    "mew": 1.2,
    "zorder": 10,
}
RAYCRAFTER_MARKS = {"color": RAYCRAFTER_COLOUR, "ls": "none", "marker": "D", "ms": 4, "zorder": 5}
OPTILAND_MARKS = {"color": OPTILAND_COLOUR, "ls": "none", "marker": "^", "ms": 5, "zorder": 6}


def spot_marks(colour: str) -> dict:
    """Matplotlib keyword arguments of one program's points in a spot diagram.

    Every program's rays are the same small filled dot, a little transparent so that dots of
    two programs on top of each other both show; the colour alone says which program.
    """
    return {"color": colour, "ls": "none", "marker": "o", "ms": 3.5, "alpha": 0.75, "mew": 0}


ZEMAX_SPOT_MARKS = spot_marks(ZEMAX_COLOUR)
RAYCRAFTER_SPOT_MARKS = spot_marks(RAYCRAFTER_COLOUR)
OPTILAND_SPOT_MARKS = spot_marks(OPTILAND_COLOUR)
