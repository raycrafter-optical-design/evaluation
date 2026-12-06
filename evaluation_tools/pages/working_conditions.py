"""The beam a design is judged in: its wavelength and Zemax's own f-number (evaluation #160).

Two scales of the verdicts follow the design: the Airy radius 0.61 λ / NA (ray positions) and the
depth of focus λ / NA² (focus and axial positions; ``tolerances.scale_of``). Both are worked out
from Zemax's numbers only, never RayCrafter's or Optiland's, so a tool cannot move its own
yardstick. The f-number is Zemax's **working** f-number (WFNO: real rays, image space, the index
there included), which is the cone that forms the image also for a finite object; Zemax's
image-space f-number (ISFN, paraxial and for an object at infinity) is used only where no working
one is recorded. A design whose comparison has no f-number at all (an afocal or collimated output,
or a finite object where RayCrafter gives none) has no such beam, and those quantities keep
today's limits as S.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from evaluation_tools.pages.tolerances import WorkingConditions, usable_conditions

SYSTEMS = ("field_sweep_flat_image", "field_sweep", "own_fields")


def _candidates(results: dict) -> list[dict]:
    """The result file itself and each of its systems that is a dict."""
    return [results] + [results[name] for name in SYSTEMS if isinstance(results.get(name), dict)]


def _finite(value: object) -> bool:
    """Whether a value is a finite number."""
    return isinstance(value, int | float) and math.isfinite(value)


def zemax_f_number(results: dict | None) -> float | None:
    """Zemax's working f-number in a comparison file where it is recorded (``zemax_working``,
    ``compare_raycrafter``), else the one compared (image space); None if the file has none."""
    for candidate in _candidates(results or {}):
        number = candidate.get("f_number") or candidate.get("first_order", {}).get("f_number")
        if isinstance(number, dict) and _finite(number.get("zemax")):
            working = number.get("zemax_working")
            return float(working if _finite(working) else number["zemax"])
    return None


def reference_working_f_number(folder: Path | None) -> float | None:
    """Zemax's working f-number (WFNO) of the first field in a system folder of the Zemax output
    (``<folder>/fields.csv``, ``working_f_number``), or None if it is not there."""
    path = folder / "fields.csv" if folder is not None else None
    if path is None or not path.exists():
        return None
    with path.open(encoding="utf-8") as stream:
        first = next(csv.DictReader(stream), {})
    try:
        value = float(first.get("working_f_number", ""))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def wavelength_um(design: dict, *comparisons: dict | None) -> float | None:
    """The primary wavelength in µm: the first system's, in Optiland's file, else the design's
    first wavelength."""
    for comparison in comparisons:
        for candidate in _candidates(comparison or {}):
            if isinstance(candidate.get("wavelength_um"), int | float):
                return float(candidate["wavelength_um"])
    wavelengths = design.get("wavelengths_um") or []
    return float(wavelengths[0]) if wavelengths else None


def conditions_of(
    design: dict, *comparisons: dict | None, reference: Path | None = None
) -> WorkingConditions | None:
    """The conditions of a design from its ``design.json`` and comparison files (RayCrafter's
    first), or None where there is no usable beam.

    ``reference`` is a system folder of the design's Zemax output (``as_exported`` for a design
    made in RayCrafter, whose comparison records only the image-space f-number): its working
    f-number is used where a comparison has an f-number but no working one.
    """
    f_number = next(
        (found for found in (zemax_f_number(each) for each in comparisons) if found is not None),
        None,
    )
    has_working = any(
        _finite((candidate.get("f_number") or {}).get("zemax_working"))
        for each in comparisons
        for candidate in _candidates(each or {})
        if isinstance(candidate.get("f_number"), dict)
    )
    if f_number is not None and not has_working:
        f_number = reference_working_f_number(reference) or f_number
    return usable_conditions(wavelength_um(design, *comparisons), f_number)
