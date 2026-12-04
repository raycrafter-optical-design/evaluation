"""One colour and marker for each program, on every plot of the site.

Wherever Zemax's points or lines share a plot with another program's, Zemax is red, RayCrafter
is blue and Optiland is amber. The colours are of the Okabe-Ito set, which stays apart under the
common forms of colour blindness; the markers differ as well (Zemax an open circle, RayCrafter a
filled diamond, Optiland a filled triangle), and the lightness differs too, so that a
black-and-white print still tells them apart. Use these constants, never a hex code, for a
program's data in a figure.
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
