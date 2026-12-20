"""Each section's first order, for ``make_zemax_reference.py`` (raycrafter #365).

A design with cylindrical lenses has two focal lengths: one in its y-z section, one in its x-z
section. Zemax's ``EFFL`` and paraxial data are of the y-z section only, so the standard set
compares only that. This step asks Zemax for both sections, at every wavelength, so that
RayCrafter's (``raycrafter.core.cylinder_focus.section_summaries``) can be compared with them.

NOT YET RUN IN ZEMAX: written on 2026-12-20 without OpticStudio at hand, from the operands the
other steps use (``PARY``, ``REAX``, ``REAY``) and Zemax's manual (``EFLX``, ``EFLY``, ``PARX``,
``PARA``, ``PARB``, ``PARC``, ``REAA``, ``REAB``, ``REAC``). Each number is tried on its own, so a
name that is wrong in this OpticStudio fails alone.

The light must enter collimated (an object at infinity). For each section and wavelength, a ray
enters parallel to the axis at a pupil coordinate of 1 in that section only (``Px`` or ``Py``) and
is followed to the last surface before the image: its height there ``h_last`` and its slope
``u = cosine across / cosine along z`` give the back focal length ``-h_last / u`` (from that surface)
and the effective focal length ``-h_first / u`` (``h_first``, its height at surface 1). This is done
twice: with Zemax's paraxial ray (``PARX``/``PARY`` and ``PARA``/``PARB``/``PARC``) and with a real
ray near the axis (pupil coordinate ``NEAR_AXIS_PUPIL``: ``REAX``/``REAY`` and ``REAA``/``REAB``/``REAC``),
which does not depend on how Zemax's paraxial trace treats a toroid. ``EFLX`` and ``EFLY`` (from
surface 1 to the last, at the primary wavelength) are written too.

Opt-in, in a design's ``zemax_analyses.json`` (and added to a run that exists with
``--only sections``)::

    "sections": {"reason": "..."}

Written into ``sections/``: ``by_wavelength.csv``, one row per section and wavelength, and
``efl_operands.json``.
"""

from __future__ import annotations

import logging
import math
from typing import Any

from evaluation_tools.from_zemax.zemax_chromatic import wavelengths_um
from evaluation_tools.from_zemax.zemax_settings import SECTIONS as SECTIONS_FOLDER

LOG = logging.getLogger("make_zemax_reference")

NEAR_AXIS_PUPIL = 0.001  # of the pupil's radius: a real ray this close to the axis is paraxial
# Per section: the pupil coordinates (Px, Py) of the ray, and the operands of its height and of
# its direction cosine across the axis, paraxial and real.
SECTION_RAYS = {
    "x": {"pupil": (1.0, 0.0), "paraxial": ("PARX", "PARA"), "real": ("REAX", "REAA")},
    "y": {"pupil": (0.0, 1.0), "paraxial": ("PARY", "PARB"), "real": ("REAY", "REAB")},
}
ALONG_Z = {"paraxial": "PARC", "real": "REAC"}


def focal_lengths(
    run: Any, section: str, kind: str, wavelength: int, last_surface: int
) -> dict[str, float]:
    """``h_first``, ``h_last``, ``slope``, the effective and back focal lengths (mm) of one
    section at one wavelength (Zemax's number), from one ray (see the module docstring)."""
    height_name, cosine_name = SECTION_RAYS[section][kind]
    scale = 1.0 if kind == "paraxial" else NEAR_AXIS_PUPIL
    px, py = (scale * value for value in SECTION_RAYS[section]["pupil"])

    def value(name: str, surface: int) -> float:
        found = run.operand(name, surface, wavelength, 0.0, 0.0, px, py)
        if found is None:
            raise ValueError(f"{name} gave nothing at surface {surface}")
        return float(found)

    first = value(height_name, 1)
    last = value(height_name, last_surface)
    slope = value(cosine_name, last_surface) / value(ALONG_Z[kind], last_surface)
    collimated = abs(slope) < 1e-15
    return {
        "h_first_mm": first,
        "h_last_mm": last,
        "slope": slope,
        "effective_focal_length_mm": math.inf if collimated else -first / slope,
        "back_focal_length_mm": math.inf if collimated else -last / slope,
    }


def do_sections(run: Any) -> None:
    """Write ``sections/`` for the file open in Zemax (see the module docstring)."""
    lengths_um = run.attempt("sections wavelengths", lambda: wavelengths_um(run))
    if not lengths_um:
        return
    image = run.oss.LDE.NumberOfSurfaces - 1
    last_surface = image - 1
    LOG.info(
        "==== %s: %d wavelengths, last surface %d", SECTIONS_FOLDER, len(lengths_um), last_surface
    )

    rows = []
    for number, length_um in enumerate(lengths_um, start=1):
        for section in SECTION_RAYS:
            for kind in ("paraxial", "real"):
                numbers = run.attempt(
                    f"sections {section} {kind} wavelength {number}",
                    lambda section=section, kind=kind, number=number: focal_lengths(
                        run, section, kind, number, last_surface
                    ),
                )
                rows.append(
                    {
                        "wavelength": number,
                        "wavelength_um": length_um,
                        "section": section,
                        "ray": kind,
                        "last_surface": last_surface,
                        **(numbers or {}),
                    }
                )
    columns = list(dict.fromkeys(key for row in rows for key in row))
    rows = [{column: row.get(column) for column in columns} for row in rows]
    run.attempt(
        "sections by_wavelength.csv",
        lambda: run.write_csv(f"{SECTIONS_FOLDER}/by_wavelength.csv", rows),
    )

    operands = {
        name: run.attempt(f"sections {name}", lambda name=name: run.operand(name, 1, last_surface))
        for name in ("EFLX", "EFLY")
    }
    operands["surfaces"] = [1, last_surface]
    run.attempt(
        "sections efl_operands.json",
        lambda: run.write_json(f"{SECTIONS_FOLDER}/efl_operands.json", operands),
    )
