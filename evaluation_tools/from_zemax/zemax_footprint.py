"""Zemax's Footprint Diagram for ``make_zemax_reference.py``: where every field's rays cross a
chosen surface (raycrafter #238).

For each surface a design's settings name (``"footprint"``: a list of ``{"surface": n, ...}``) the
run writes two things, in the folder of the system (``as_exported``):

``footprint_surface_<n>.txt``
    Zemax's own Footprint Diagram analysis, all fields, as text: the printed ``Ray X Minimum``
    and ``Maximum``, ``Ray Y Minimum`` and ``Maximum`` and ``Maximum Radius``, the numbers
    RayCrafter's ``Bench.footprint_diagram`` prints too. In the ZOS-API the analysis is
    ``AnalysisIDM.FootprintSettings`` and has no settings object of its own (ZOSPy 2.1 lists no
    ``IAS_Footprint``), so its surface, field and wavelength are set as a ZPL macro does: in its
    settings file, with ``ModifySettings`` and the ``FOO_`` codes (``FOOTPRINT_CODES``). If a code
    is refused, the step is logged as failed and the run goes on.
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
from evaluation_tools.from_zemax.zemax_windows import write_text

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

# Rays round the rim of one field's pupil: RayCrafter's ``BACK_APERTURE_RIM_RAYS``, a multiple of
# 4 so that the rim's extremes (the four points on the axes) are among them.
FOOTPRINT_RIM_RAYS = 120
# Zemax's name for the analysis in ``ZOSAPI.Analysis.AnalysisIDM`` (ZOSPy 2.1's stubs: value 70).
ANALYSIS_NAMES = ("FootprintSettings",)
# The Footprint Diagram's settings-file codes (OpticStudio's MODIFYSETTINGS list): the surface, the
# field (0: all of them) and the wavelength number.
FOOTPRINT_CODES = {"surface": "FOO_SURFACE", "field": "FOO_FIELD", "wavelength": "FOO_WAVELENGTH"}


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


def run_footprint_analysis(run: Run, relative: str, surface: int) -> None:
    """Zemax's Footprint Diagram of ``surface``, every field, the run's wavelength, written as
    ``<relative>.txt``.

    The settings go through the analysis's settings file (``FOOTPRINT_CODES``), as for any
    analysis the ZOS-API gives no settings object; a code Zemax refuses is an error, so that the
    text of another surface is never written under this one's name.
    """
    import tempfile
    from pathlib import Path

    kind = getattr(run.zos.ZOSAPI.Analysis.AnalysisIDM, footprint_analysis_name(run))
    analysis = run.oss.Analyses.New_Analysis_SettingsFirst(kind)
    try:
        settings = analysis.GetSettings()
        with tempfile.TemporaryDirectory() as folder:
            config = str(Path(folder) / "FOO.CFG")
            if not settings.SaveTo(config):
                raise RuntimeError("Zemax did not save the Footprint Diagram's settings file")
            values = {"surface": surface, "field": 0, "wavelength": run.wavelength}
            for key, value in values.items():
                if not settings.ModifySettings(config, FOOTPRINT_CODES[key], str(value)):
                    raise RuntimeError(f"Zemax refused {FOOTPRINT_CODES[key]} = {value}")
            if not settings.LoadFrom(config):
                raise RuntimeError("Zemax did not load the Footprint Diagram's settings file")
        analysis.ApplyAndWaitForCompletion()
        results = analysis.GetResults()
        for i in range(results.NumberOfMessages):
            run.warn(f"{relative}: Zemax says {results.GetMessageAt(i).Text!r}")
        write_text(run, relative, results)
    finally:
        analysis.Close()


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
            lambda analysis=analysis, surface=surface: run_footprint_analysis(
                run, analysis, surface
            ),
        )
        relative = f"{name}/footprint_rim_rays_surface_{surface}.csv"
        run.attempt(
            f"{relative} (rim rays traced to surface {surface})",
            lambda relative=relative, surface=surface: trace_footprint_rim(
                run, relative, surface, fields, unit
            ),
        )
