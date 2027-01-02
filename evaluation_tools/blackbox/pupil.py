"""The entrance pupil of a black-box file, from what ``probe_blackbox.read_settings`` reads.

The Thorlabs files give an entrance pupil diameter. Pacific Optica's Cousa gives "Float By Stop
Size" with the stop (a flat surface 1 with a circular aperture, in front of the box) 10 mm in
semi-diameter: the pupil is then the stop. With the object at infinity and no ray aiming the stop
is the entrance pupil, and Zemax reports the stop's semi-diameter as the aperture value (see
``make_zemax_reference.check_as_expected``). The standard library only: run on the Zemax PC and
anywhere.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ENTRANCE_PUPIL_DIAMETER = "EntrancePupilDiameter"
FLOAT_BY_STOP_SIZE = "FloatByStopSize"
STOP_SURFACE = 1  # the vendors' files all have the stop on surface 1, in front of the box
AGREEMENT_MM = 1e-6  # the stop's semi-diameter against Zemax's aperture value


def entrance_pupil_radius_mm(settings: dict[str, Any], surfaces: list[dict[str, Any]]) -> float:
    """The entrance pupil's radius (mm) of the file as authored.

    Parameters
    ----------
    settings : dict
        ``aperture_type`` and ``aperture_value`` (``probe_blackbox.read_settings``).
    surfaces : list of dict
        The surfaces (``probe_blackbox.read_surfaces``): the stop is surface 1.

    Raises
    ------
    ValueError
        If the aperture is of another kind, the stop is not surface 1, or (float by stop size)
        Zemax's aperture value is not the stop's semi-diameter.
    """
    kind = str(settings["aperture_type"])
    value = float(settings["aperture_value"])
    if kind == ENTRANCE_PUPIL_DIAMETER:
        return value / 2.0
    if kind != FLOAT_BY_STOP_SIZE:
        raise ValueError(f"expected an entrance pupil diameter or float by stop size, not {kind}")
    if not surfaces[STOP_SURFACE]["is_stop"]:
        raise ValueError(f"float by stop size needs the stop on surface {STOP_SURFACE}")
    radius = float(surfaces[STOP_SURFACE]["semi_diameter"])
    if not math.isclose(radius, value, abs_tol=AGREEMENT_MM):
        raise ValueError(
            f"the stop's semi-diameter is {radius} mm but Zemax's aperture value is {value}"
        )
    return radius


def entrance_pupil_diameter_of_run_mm(description: dict[str, Any]) -> float:
    """The entrance pupil's diameter (mm) of a Zemax run's ``system.json``.

    Parameters
    ----------
    description : dict
        ``aperture_type``, ``aperture_value`` and ``surfaces`` (rows with ``is_stop`` and
        ``semi_diameter_mm``), as ``make_zemax_reference.read_system`` writes them.

    Raises
    ------
    ValueError
        If the aperture is of another kind, or (float by stop size) the stop is not surface 1 or
        Zemax's aperture value is not the stop's semi-diameter.
    """
    kind = str(description["aperture_type"])
    value = float(description["aperture_value"])
    if kind == ENTRANCE_PUPIL_DIAMETER:
        return value
    if kind != FLOAT_BY_STOP_SIZE:
        raise ValueError(f"aperture type {kind} is not rebuilt")
    stop = description["surfaces"][STOP_SURFACE]
    if not stop["is_stop"] or not math.isclose(
        float(stop["semi_diameter_mm"]), value, abs_tol=AGREEMENT_MM
    ):
        raise ValueError("float by stop size is rebuilt only for a stop on surface 1 of that size")
    return 2.0 * value


@dataclass(frozen=True)
class AimedBeams:
    """Zemax's beams on surface 1 where it aims them at a stop inside the lens: their width, and the
    height (x, y) of each field's chief ray there, in the order of the run's fields."""

    diameter_mm: float
    chief_mm: list[tuple[float, float]]


def aimed_beams(folder: Path) -> AimedBeams:
    """Read ``AimedBeams`` from a run's ``surfaces.csv``: the widest ray of the field on the axis,
    and the chief rays, at surface 1.

    Raises
    ------
    ValueError
        If no field is on the axis.
    """
    with (folder / "surfaces.csv").open(encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if int(row["surface"]) == 1]
    on_axis = [row for row in rows if float(row["chief_M"]) == float(row["chief_L"]) == 0.0]
    if not on_axis:
        raise ValueError("no field on the axis, so the width of Zemax's beam is not known")
    return AimedBeams(
        2.0 * float(on_axis[0]["max_radius_mm"]),
        [(float(row["chief_X"]), float(row["chief_Y"])) for row in rows],
    )
