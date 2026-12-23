"""One colour and marker for each program, on every plot of the site.

Wherever Zemax's points or lines share a plot with another program's, Zemax is red, RayCrafter
is blue and Optiland is amber. The colours are of the Okabe-Ito set, which stays apart under the
common forms of colour blindness; the markers differ as well (Zemax an open circle, RayCrafter a
filled diamond, Optiland a filled triangle), and the lightness differs too, so that a
black-and-white print still tells them apart. Use these constants, never a hex code, for a
program's data in a figure.

Spot diagrams are the exception to the marker shapes (``spot_marks``): Zemax is a hollow ring
drawn underneath and the tool tested a small filled dot on top, so that agreement reads as a dot
in each ring.

**Lettering.** Importing this module sets matplotlib's font to the site's (``SITE_FONTS``, the
order of ``style.css``'s ``--font-body``: EB Garamond where installed, else the first serif of the
list the machine has), so every figure changes in one place. A module that draws a figure
imports it, even if it uses no colour from it.
"""

from __future__ import annotations

import matplotlib

# The fonts of style.css's --font-body, then serifs that most machines have. Matplotlib uses the
# first one installed, and the next for a character it lacks (Baskerville has no arrow); DejaVu,
# matplotlib's own, comes last so that every character is drawn. Mathematical text is in STIX, a
# serif that matches.
SITE_FONTS = [
    "EB Garamond",
    "Baskerville",
    "Palatino Linotype",
    "Palatino",
    "Georgia",
    "Times New Roman",
    "DejaVu Serif",
    "DejaVu Sans",
]


def use_site_lettering() -> None:
    """Set matplotlib's default font to the site's serif (``SITE_FONTS``, those installed)."""
    from matplotlib import font_manager

    installed = {font.name for font in font_manager.fontManager.ttflist}
    matplotlib.rcParams["font.family"] = [name for name in SITE_FONTS if name in installed]
    matplotlib.rcParams["mathtext.fontset"] = "stix"
    # The serif fonts' letters are smaller than DejaVu Sans's: one point up keeps them legible.
    matplotlib.rcParams["font.size"] = 11


use_site_lettering()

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


def spot_marks(colour: str, reference: bool = False) -> dict:
    """Matplotlib keyword arguments of one program's points in a spot diagram.

    The tool being tested is a small filled dot, drawn on top. The reference (Zemax) is a larger
    hollow ring, drawn underneath. Where the two agree, as RayCrafter's rays do to about 1e-9 mm,
    each dot sits in a ring and both colours show; a disagreement leaves an empty ring or a
    stray dot. Two filled dots of the same size would hide one another.
    """
    if reference:
        return {
            "color": colour,
            "ls": "none",
            "marker": "o",
            "ms": 7,
            "mfc": "none",
            "mew": 0.6,
            "zorder": 2,
        }
    return {
        "color": colour,
        "ls": "none",
        "marker": "o",
        "ms": 3,
        "alpha": 0.9,
        "mew": 0,
        "zorder": 3,
    }


ZEMAX_SPOT_MARKS = spot_marks(ZEMAX_COLOUR, reference=True)
RAYCRAFTER_SPOT_MARKS = spot_marks(RAYCRAFTER_COLOUR)
OPTILAND_SPOT_MARKS = spot_marks(OPTILAND_COLOUR)
