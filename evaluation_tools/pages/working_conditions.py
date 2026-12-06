"""The beam a design is judged in: its wavelength and Zemax's own f-number (evaluation #160).

Two scales of the verdicts follow the design: the Airy radius 0.61 λ / NA (ray positions) and the
depth of focus λ / NA² (focus and axial positions; ``tolerances.scale_of``). Both are worked out
from Zemax's numbers only, never RayCrafter's or Optiland's, so a tool cannot move its own
yardstick. A design with no f-number (an afocal system, a finite object) has no such beam, and
those quantities keep today's limits as S.
"""

from __future__ import annotations

from evaluation_tools.pages.tolerances import WorkingConditions, usable_conditions

SYSTEMS = ("field_sweep_flat_image", "field_sweep", "own_fields")


def _candidates(results: dict) -> list[dict]:
    """The result file itself and each of its systems that is a dict."""
    return [results] + [results[name] for name in SYSTEMS if isinstance(results.get(name), dict)]


def zemax_f_number(results: dict | None) -> float | None:
    """Zemax's f-number in a comparison file (the like-for-like one ``compare_raycrafter``
    chose, or the image-space one in Optiland's), or None if the file has none."""
    for candidate in _candidates(results or {}):
        number = candidate.get("f_number") or candidate.get("first_order", {}).get("f_number")
        if isinstance(number, dict) and isinstance(number.get("zemax"), int | float):
            return float(number["zemax"])
    return None


def wavelength_um(design: dict, *comparisons: dict | None) -> float | None:
    """The primary wavelength in µm: the first system's, in Optiland's file, else the design's
    first wavelength."""
    for comparison in comparisons:
        for candidate in _candidates(comparison or {}):
            if isinstance(candidate.get("wavelength_um"), int | float):
                return float(candidate["wavelength_um"])
    wavelengths = design.get("wavelengths_um") or []
    return float(wavelengths[0]) if wavelengths else None


def conditions_of(design: dict, *comparisons: dict | None) -> WorkingConditions | None:
    """The conditions of a design from its ``design.json`` and comparison files (RayCrafter's
    first: its f-number is the like-for-like one), or None where there is no usable beam."""
    f_number = next(
        (found for found in (zemax_f_number(each) for each in comparisons) if found is not None),
        None,
    )
    return usable_conditions(wavelength_um(design, *comparisons), f_number)
