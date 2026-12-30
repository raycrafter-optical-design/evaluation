"""Thorlabs' GBE beam expanders (raycrafter #628): how far, and at which wavelengths, the two black
boxes of each are sampled.

There are six magnifications, each with one of three coatings, and one design folder for each of the
18 (``GBE05-B``). The expanders of one magnification have lenses of the same size, so the domain goes
by the magnification; the wavelengths go by the coating. ``sampling_domain.py`` and
``sample_blackbox.py`` take these into their tables. Standard library only.
"""

from __future__ import annotations

from typing import NamedTuple


class Domain(NamedTuple):
    """How far the two groups of one magnification are sampled.

    Attributes
    ----------
    input_margin_mm, output_margin_mm : float
        Added to the radius of the group's own beam (``box_groups`` in the design's settings), to
        reach just past the rim of its lens, also for a slanted beam from the stop 2 mm in front.
    output_field_deg : float
        The largest angle at the output group. The input group spreads light that still gets through
        the output lens to at most (rim of the output lens) / (its focal length), and a slanted beam
        adds its angle over the magnification: 12 to 15 degrees up to 5x, 9.5 at 10x, 7.5 at 15x
        and 5.5 at 20x. The rest is margin.
    """

    input_margin_mm: float
    output_margin_mm: float
    output_field_deg: float


# A few degrees for a beam that is not quite straight, or that is scanned
INPUT_FIELD_DEG = 6.0
OUTPUT_RAYS_FACTOR = 2.0

# Rims (mm in radius): input lens 6.35 to 5x and 4.0 above; output lens 11 at 2x, 19 to 10x, 23.25
DOMAINS = {
    "GBE02": Domain(2.35, 3.5, 18.0),
    "GBE03": Domain(2.1, 6.3, 18.0),
    "GBE05": Domain(4.1, 7.3, 20.0),
    "GBE10": Domain(2.75, 4.6, 13.0),
    "GBE15": Domain(3.0, 4.7, 10.0),
    "GBE20": Domain(3.25, 3.1, 8.0),
}

# Per coating: the shortest and longest wavelength (um) and the number spread between them. Each is
# the coating's range and a little more, so that the common lasers just outside it are inside.
COATING_RANGES = {
    "A": (0.39, 0.67, 9),  # coated for 0.40 to 0.65
    "B": (0.62, 1.07, 9),  # 0.65 to 1.05, with a HeNe laser and 1.064
    "C": (1.02, 1.68, 9),  # 1.05 to 1.65, with 1.03
}
# Common lasers, sampled themselves; the wavelengths of the maker's file are always sampled too
COATING_LASERS_UM = {
    "A": [0.445, 0.473, 0.488, 0.514, 0.532, 0.561, 0.594, 0.64],
    "B": [0.6328, 0.78, 0.80, 0.92, 0.98, 1.03, 1.064],
    "C": [1.03, 1.064, 1.31, 1.55],
}

EXPANDERS = tuple(f"{size}-{coating}" for size in DOMAINS for coating in COATING_RANGES)

# For the tables of ``sampling_domain.py``, by the name each group is sampled under
FIELDS_DEG = {
    f"{name}_{group}": INPUT_FIELD_DEG if group == "input" else DOMAINS[name[:5]].output_field_deg
    for name in EXPANDERS
    for group in ("input", "output")
}
PUPIL_MARGINS_MM = {
    f"{name}_{group}": getattr(DOMAINS[name[:5]], f"{group}_margin_mm")
    for name in EXPANDERS
    for group in ("input", "output")
}
RAYS_FACTORS = {f"{name}_output": OUTPUT_RAYS_FACTOR for name in EXPANDERS}

# For the tables of ``sample_blackbox.py``, by the design's name
RANGES_UM = {name: COATING_RANGES[name[-1]] for name in EXPANDERS}
LASERS_UM = {name: COATING_LASERS_UM[name[-1]] for name in EXPANDERS}
