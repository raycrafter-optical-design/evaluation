"""Zemax's Relative Illumination of a design already run, for ``make_zemax_reference.py``
(evaluation #194).

RayCrafter's image of a chessboard darkens towards the corners as a flat chart does (cos^4, less
what the distortion gives back), while on some designs Zemax's Image Simulation stays flat,
although it is told to apply Zemax's own relative illumination. This step asks Zemax for that
relative illumination itself, as numbers. A design whose settings are run afresh can have the same
analysis from ``sampling.relative_illumination`` (twinkle_collection); this one is added to a run
that exists, and changes nothing else there.

Opt-in, in a design's ``zemax_analyses.json`` (run with ``--only relative_illumination``)::

    "relative_illumination": {"ray_densities": [50, 100, 200], "field_density": 49, "reason": "..."}

``ray_densities``
    Rays across the pupil, one analysis for each. One is enough: OpticStudio 24.1.3 holds the
    number but gives the same curve for each (see below).
``field_density``
    The number of steps from the axis to the largest field.

Written into ``relative_illumination/``: ``ray_density_<n>.txt`` and ``_curves.csv`` (as every
analysis), and ``relative_illumination_run.json`` with the settings Zemax held, read back.

Run in OpticStudio 24.1.3 on 2026-12-25 (cousa_with_paraxial_scan_engine and FTH100-1064). It held
50, 100 and 200 rays, but the three curves were identical to the last digit, also where the pupil
is cut: ``RayDensity`` had no effect, so curves that agree do NOT show that the sampling is fine
enough. Judge a curve by its smoothness and against the traced rays. A density OpticStudio does not
hold, or refuses, fails alone (the record has its message), and the others are still written.
Zemax weights the pupil with a Gaussian beam's profile squared (its Effective F/# shows it).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_settings import (
    RELATIVE_ILLUMINATION,
    relative_illumination_plan,
)
from evaluation_tools.from_zemax.zemax_variants import require_okay
from evaluation_tools.from_zemax.zemax_windows import (
    plain,
    set_setting,
    write_curves,
    write_text,
)

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

LOG = logging.getLogger("make_zemax_reference")

# Zemax's own choices, recorded and left alone (only ``UsePolarization`` is set, to off).
RECORDED_SETTINGS = ("ScanType", "RemoveVignettingFactors", "LogScale")


def run_one_density(
    run: Run, relative: str, values: dict[str, Any], record: dict[str, Any]
) -> None:
    """One Relative Illumination analysis: its settings set and read back, its text and curve
    written, what Zemax held and said kept in ``record``.

    Raises
    ------
    RuntimeError
        If Zemax does not hold a setting as given, or gives no curve.
    """
    analysis = run.oss.Analyses.New_Analysis_SettingsFirst(
        run.zos.ZOSAPI.Analysis.AnalysisIDM.RelativeIllumination
    )
    try:
        settings = analysis.GetSettings()
        set_setting(settings, "Wavelength", run.wavelength)
        for name, value in values.items():
            set_setting(settings, name, value)
        held = {name: plain(getattr(settings, name)) for name in values}
        record["held"] = held
        record["zemax_defaults"] = {
            name: plain(getattr(settings, name, None)) for name in RECORDED_SETTINGS
        }
        if held != values:
            raise RuntimeError(f"{relative}: Zemax holds {held}, not {values}")
        analysis.ApplyAndWaitForCompletion()
        results = analysis.GetResults()
        messages = [results.GetMessageAt(i).Text for i in range(results.NumberOfMessages)]
        record["messages"] = messages
        for message in messages:
            run.warn(f"{relative}: Zemax says {message!r}")
        write_text(run, relative, results)
        write_curves(run, relative, results)
        record["data_series"] = int(results.NumberOfDataSeries)
        if not record["data_series"]:
            raise RuntimeError(f"{relative}: Zemax gave no curve")
    except Exception as error:
        record["error"] = str(error)  # a refused setting raises before ``held`` is recorded
        raise
    finally:
        analysis.Close()


def do_relative_illumination(run: Run) -> None:
    """The analysis at each ray density of the plan, on the design as it is open.

    Zemax's own status and five rays are checked first (``require_okay``). Each density is a step of
    its own: one that fails is recorded and the others still run. The record is written last,
    and also when the check fails.
    """
    LOG.info("==== %s", RELATIVE_ILLUMINATION)
    plan = relative_illumination_plan(run.settings)
    record: dict[str, Any] = {
        **plan,
        "wavelength_number": run.wavelength,
        "status": None,
        "per_density": {},
        "failed": [],
    }
    try:
        require_okay(run, RELATIVE_ILLUMINATION)
        record["status"] = str(run.oss.update_status())
        for density in plan["ray_densities"]:
            relative = f"{RELATIVE_ILLUMINATION}/ray_density_{density}"
            values = {
                "RayDensity": density,
                "FieldDensity": plan["field_density"],
                "UsePolarization": False,
            }
            entry: dict[str, Any] = {}
            record["per_density"][str(density)] = entry
            before = len(run.failed)
            run.attempt(
                relative,
                lambda relative=relative, values=values, entry=entry: run_one_density(
                    run, relative, values, entry
                ),
            )
            if len(run.failed) > before:
                record["failed"].append(relative)
    except Exception as error:
        record["failed"].append(str(error))
        raise
    finally:
        run.write_json(f"{RELATIVE_ILLUMINATION}/{RELATIVE_ILLUMINATION}_run.json", record)
