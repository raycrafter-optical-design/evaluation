"""Surfaces added to a design's lens file before Zemax analyses it, for ``make_zemax_reference.py``.

A black box inside a system (evaluation #34): the vendor's lens file is the box alone, and may
not be changed or committed, so the rest of the system is given in the design's
``zemax_analyses.json`` and inserted by script (never by hand)::

    "inserted_surfaces": {
      "after_surface": 4,           # the vendor's output plane, behind the box
      "thickness_mm": 555.0,        # its new gap, to the first inserted surface
      "surfaces": [                 # in order; the image surface stays last
        {"comment": "ACT508-500-B", "radius_mm": -2471.07, "thickness_mm": 6.0,
         "material": "N-SF5", "semi_diameter_mm": 25.4},
        ...
      ]
    }

A surface has ``thickness_mm``, and may have ``radius_mm`` (left out: flat), ``material`` (left
out: air), ``comment`` and ``semi_diameter_mm``: the part's clear radius, fixed, with a floating
aperture so that rays beyond it are blocked (left out: Zemax sizes the surface to the rays and
blocks nothing). Every value is read back from Zemax after it is set. Zemax's run then
records the whole system (``system.json``), from which ``blackbox/surrogate_system.py`` builds
the same system in Optiland. Every place that loads the lens file calls ``apply`` (or
``insert_surfaces``) after it, so that each analysis, copy and picture is of the same system.

ZOSPy is not imported here, so this can be tested anywhere.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax import zemax_replaced_glass

if TYPE_CHECKING:
    from collections.abc import Iterable

    from evaluation_tools.from_zemax.make_zemax_reference import Run

SETTING = "inserted_surfaces"
AIR = ("", "-", None)  # what the editor shows as the material of a gap in air
TOLERANCE = 1e-9  # a value read back against the one set (mm, or relative for a radius)
SURFACE_KEYS = {"comment", "radius_mm", "thickness_mm", "material", "semi_diameter_mm"}
FLOATING = "FloatingAperture"
FIXED = "Fixed"


def inserted_rows(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """The surfaces of an ``inserted_surfaces`` entry, checked and with defaults filled in.

    Returns
    -------
    list of dict
        One per surface: ``comment``, ``radius_mm`` (inf for flat), ``thickness_mm``,
        ``material`` ("" for air) and ``semi_diameter_mm`` (None: no aperture).

    Raises
    ------
    ValueError
        If the entry lacks something, has a key it does not know, or a value of the wrong type.
    """
    for key in ("after_surface", "thickness_mm", "surfaces"):
        if key not in plan:
            raise ValueError(f"{SETTING} has no {key!r}")
    if not plan["surfaces"]:
        raise ValueError(f"{SETTING} inserts no surface")
    rows = []
    for number, surface in enumerate(plan["surfaces"], start=1):
        unknown = set(surface) - SURFACE_KEYS
        if unknown:
            raise ValueError(f"inserted surface {number}: unknown {sorted(unknown)}")
        if "thickness_mm" not in surface:
            raise ValueError(f"inserted surface {number} has no thickness_mm")
        for key in ("radius_mm", "thickness_mm", "semi_diameter_mm"):
            value = surface.get(key)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int | float)
            ):
                raise ValueError(f"inserted surface {number}: {key} is {value!r}, not a number")
        for key in ("material", "comment"):
            if not isinstance(surface.get(key) or "", str):
                raise ValueError(f"inserted surface {number}: {key} is not text")
        semi_diameter = surface.get("semi_diameter_mm")
        radius = surface.get("radius_mm")
        rows.append(
            {
                "comment": surface.get("comment") or "",
                "radius_mm": math.inf if radius is None else float(radius),
                "thickness_mm": float(surface["thickness_mm"]),
                "material": surface.get("material") or "",
                "semi_diameter_mm": None if semi_diameter is None else float(semi_diameter),
            }
        )
    return rows


def apply(run: Run) -> list[int]:
    """Insert the surfaces the design's settings ask for, if any, into the loaded file, and
    say so in ``run.json``; return their numbers (none if the settings ask for none)."""
    # Before any insertion, so that the surface numbers are those of the vendor's file
    zemax_replaced_glass.apply(run)
    if SETTING not in run.settings:
        return []
    numbers = insert_surfaces(run.zos, run.oss, run.settings[SETTING])
    message = f"Surfaces {numbers} inserted into the file, as the settings ask"
    if message not in run.warnings:
        run.warn(message)
    return numbers


def renumbered(surfaces: Iterable[int], settings: dict[str, Any]) -> list[int]:
    """Surface numbers of the lens file as they are after the insertion: those behind
    ``after_surface`` move back by the number of surfaces inserted."""
    if SETTING not in settings:
        return list(surfaces)
    plan = settings[SETTING]
    after, count = int(plan["after_surface"]), len(plan["surfaces"])
    return [number + count if number > after else number for number in surfaces]


def differs(found: float, wanted: float) -> bool:
    """Whether a value read back from Zemax is not the one set (inf for a flat surface)."""
    if math.isinf(wanted):
        return not math.isinf(found)
    return abs(found - wanted) > TOLERANCE * max(1.0, abs(wanted))


def insert_surfaces(zos: Any, oss: Any, plan: dict[str, Any]) -> list[int]:
    """Insert the plan's surfaces behind ``after_surface`` and set its gap; return their numbers.

    ``zos`` and ``oss`` are ZOSPy's connection and its optical system, with the file loaded.

    Raises
    ------
    RuntimeError
        If the gap is not in air, a value does not read back as set, or the image surface is
        not last afterwards.
    """
    rows = inserted_rows(plan)
    lde = oss.LDE
    after = int(plan["after_surface"])
    image_before = lde.NumberOfSurfaces - 1
    if after >= image_before:
        raise RuntimeError(f"surface {after} is the image or beyond: insert in front of it")
    if lde.GetSurfaceAt(after).Material not in AIR:
        raise RuntimeError(f"surface {after} is followed by glass, not air")
    lde.GetSurfaceAt(after).Thickness = float(plan["thickness_mm"])

    numbers = []
    for offset, row in enumerate(rows, start=1):
        number = after + offset
        surface = lde.InsertNewSurfaceAt(number)
        surface.Comment = row["comment"]
        if not math.isinf(row["radius_mm"]):
            surface.Radius = row["radius_mm"]
        surface.Material = row["material"]
        surface.Thickness = row["thickness_mm"]
        if row["semi_diameter_mm"] is not None:
            set_floating_aperture(zos, surface, row["semi_diameter_mm"])
        numbers.append(number)
    oss.update_status()

    check_inserted(oss, rows, numbers)
    if lde.NumberOfSurfaces - 1 != image_before + len(rows):
        raise RuntimeError("the image surface is not last after the insertion")
    if differs(float(lde.GetSurfaceAt(after).Thickness), float(plan["thickness_mm"])):
        raise RuntimeError(f"surface {after}'s thickness did not take {plan['thickness_mm']}")
    return numbers


def set_floating_aperture(zos: Any, surface: Any, semi_diameter_mm: float) -> None:
    """Fix a surface's semi-diameter and block rays beyond it (Zemax's floating aperture)."""
    surface.SemiDiameterCell.MakeSolveFixed()
    surface.SemiDiameter = semi_diameter_mm
    floating = zos.ZOSAPI.Editors.LDE.SurfaceApertureTypes.FloatingAperture
    surface.ApertureData.ChangeApertureTypeSettings(
        surface.ApertureData.CreateApertureTypeSettings(floating)
    )


def check_inserted(oss: Any, rows: list[dict[str, Any]], numbers: list[int]) -> None:
    """Read every inserted surface back from Zemax; stop at the first that differs."""
    lde = oss.LDE
    for row, number in zip(rows, numbers, strict=True):
        surface = lde.GetSurfaceAt(number)
        problems = []
        if differs(float(surface.Thickness), row["thickness_mm"]):
            problems.append(f"thickness {surface.Thickness}")
        if differs(float(surface.Radius), row["radius_mm"]):
            problems.append(f"radius {surface.Radius}")
        material = surface.Material if surface.Material not in AIR else ""
        if str(material).upper() != row["material"].upper():
            problems.append(f"material {surface.Material!r}")
        if row["semi_diameter_mm"] is not None:
            if differs(float(surface.SemiDiameter), row["semi_diameter_mm"]):
                problems.append(f"semi-diameter {surface.SemiDiameter}")
            solve = str(surface.SemiDiameterCell.GetSolveData().Type)
            if solve != FIXED:
                problems.append(f"semi-diameter solve {solve}")
            if str(surface.ApertureData.CurrentType) != FLOATING:
                problems.append(f"aperture {surface.ApertureData.CurrentType}")
        if problems:
            raise RuntimeError(f"inserted surface {number} reads back {', '.join(problems)}")
