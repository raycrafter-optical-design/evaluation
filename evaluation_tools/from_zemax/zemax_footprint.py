"""Zemax's Footprint Diagram for ``make_zemax_reference.py``: where every field's rays cross a
chosen surface (raycrafter #238).

For each surface a design's settings name (``"footprint"``: a list of ``{"surface": n, ...}``) the
run writes two things, in the folder of the system (``as_exported``):

``footprint_surface_<n>.txt``
    Zemax's own Footprint Diagram analysis, all fields, as text: the printed ``Ray X Min`` and
    ``Max``, ``Ray Y Min`` and ``Max`` and ``Max Radius``, the numbers RayCrafter's
    ``Bench.footprint_diagram`` prints too. Zemax's ZOS-API name for the analysis and its settings
    are tried in turn (``ANALYSIS_NAMES``); if this version of OpticStudio has none, the step is
    logged as failed and the run goes on.
``footprint_rim_rays_surface_<n>.csv``
    The rays round the rim of each field's pupil, traced to the surface by a batch ray trace, with
    their points on it. These are the rays a footprint diagram draws (Zemax's "rays along the
    pupil's edge"), at the same pupil points as RayCrafter's (``FOOTPRINT_RIM_RAYS`` angles, the
    first at +px, the last closing the ring), so that each ray pairs with its RayCrafter twin.
    They do not depend on the analysis name, so the comparison has them even if the analysis
    step failed.

ZOSPy is imported only where a trace needs it, so this can be tested anywhere.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_rays import trace_pupil
from evaluation_tools.from_zemax.zemax_windows import run_analysis

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

# Rays round the rim of one field's pupil: RayCrafter's ``BACK_APERTURE_RIM_RAYS``, a multiple of
# 4 so that the rim's extremes (the four points on the axes) are among them.
FOOTPRINT_RIM_RAYS = 120
# Zemax's name for the analysis in ``ZOSAPI.Analysis.AnalysisIDM``: the first this version has.
ANALYSIS_NAMES = ("FootprintDiagram", "Footprint")


def rim_pupil(count: int = FOOTPRINT_RIM_RAYS) -> tuple[list[float], list[float]]:
    """Pupil points round the rim: ``count`` angles from +px round to the start again (``count +
    1`` points, the ring closed), at normalised radius 1.

    Same points as RayCrafter's: ``cos`` and ``sin`` of ``linspace(0, 2 pi, count + 1)``.
    """
    angles = [2.0 * math.pi * step / count for step in range(count + 1)]
    return [math.cos(angle) for angle in angles], [math.sin(angle) for angle in angles]


def footprint_analysis_name(run: Run) -> str:
    """The ``AnalysisIDM`` name of this OpticStudio's Footprint Diagram.

    Raises
    ------
    AttributeError
        If it has none of ``ANALYSIS_NAMES``.
    """
    analyses = run.zos.ZOSAPI.Analysis.AnalysisIDM
    for name in ANALYSIS_NAMES:
        if hasattr(analyses, name):
            return name
    raise AttributeError(f"AnalysisIDM has none of {ANALYSIS_NAMES}")


def trace_footprint_rim(
    run: Run,
    relative: str,
    surface: int,
    fields: list[tuple[float, float, float, float]],
    unit: str,
) -> None:
    """Trace the rim rays of every field to ``surface`` and write them to ``relative``.

    Parameters
    ----------
    fields : list of tuple
        ``(x, y, hx, hy)`` of each field: its angle or height and its normalised coordinates
        (``make_zemax_reference.normalised_fields``).
    unit : str
        The unit of the fields' ``y``, for the column ``field_y_<unit>``.
    """
    rows: list[dict[str, Any]] = []
    for number, (_, y, hx, hy) in enumerate(fields, start=1):
        traced = trace_pupil(run, hx, hy, surface, pupil=rim_pupil())
        rows += [{"field": number, f"field_y_{unit}": y, **ray} for ray in traced]
    run.write_csv(relative, rows)


def trace_footprints(
    run: Run, name: str, fields: list[tuple[float, float, float, float]], unit: str
) -> None:
    """Zemax's Footprint Diagram and the rim rays, at every surface the settings name.

    Each is a step of its own (``run.attempt``), so a surface or an analysis that Zemax refuses
    does not stop the others.
    """
    for entry in run.settings.get("footprint", []):
        surface = int(entry["surface"])
        analysis = f"{name}/footprint_surface_{surface}"
        run.attempt(
            f"{analysis} (the Footprint Diagram of surface {surface})",
            lambda analysis=analysis, surface=surface: run_analysis(
                run,
                analysis,
                footprint_analysis_name(run),
                {"Surface": surface, "Field": "all", "Wavelength": run.wavelength},
            ),
        )
        relative = f"{name}/footprint_rim_rays_surface_{surface}.csv"
        run.attempt(
            f"{relative} (rim rays traced to surface {surface})",
            lambda relative=relative, surface=surface: trace_footprint_rim(
                run, relative, surface, fields, unit
            ),
        )
