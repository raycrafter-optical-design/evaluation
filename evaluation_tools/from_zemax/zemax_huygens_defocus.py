"""Zemax's Huygens PSF of a design with the image moved out of focus, with the Huygens integral on
Auto, forced planar, and on Auto with the stop on another surface, for ``make_zemax_reference.py``
(raycrafter #558).

Where the exit pupil lies close to the image, a PSF summed from the exit pupil's reference sphere is
wrong away from focus. RayCrafter sums from the last lens there instead; no Zemax run had shown the
numbers out of focus. The three variants tell the cases apart: with the stop moved to the lens the
exit pupil is far from the image and Zemax's own sphere is right; the planar integral uses no
sphere; and Auto on the design as exported shows what Zemax's sphere does close to the image.

Opt-in, in a design's ``zemax_analyses.json``, and added to a run that exists with ``--only
huygens_defocus``::

    "huygens_defocus": {"field": 1, "defocus_mm": [0, 1, -1, 2],
                        "variants": {"auto": {}, "planar": {"huygens_integral": "ForcePlanar"},
                                     "stop_on_lens": {"stop_surface": 3}},
                        "huygens_pupil": "S_256x256", "huygens_image": "S_128x128",
                        "huygens_image_delta_um": 0.5, "reason": "..."}

``defocus_mm`` is added to the thickness in front of the image. The file is loaded afresh for each
variant; every value set is read back, the aperture must stay as it was, and Zemax's status and five
rays are checked after each change (``require_okay``). Written into
``huygens_defocus/<variant>/``: ``system.json`` and, for each distance, ``defocus_<d>_mm.txt`` and
``_grid.csv`` (as every Huygens PSF); and ``huygens_defocus/huygens_defocus_run.json``, what Zemax
held for each. ``huygens_defocus_check.py`` compares them with the predictions, on any machine.

NOT YET RUN IN ZEMAX: written on 2026-12-25 without OpticStudio at hand. Each call it makes has
run before (the Huygens PSF and integral, the stop moved, a thickness set).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_settings import (
    HUYGENS_DEFOCUS,
    huygens_defocus_plan,
    wavelength_number,
)
from evaluation_tools.from_zemax.zemax_variants import (
    THICKNESS_TOLERANCE_MM,
    hold_huygens_integral,
    move_stop,
    require_okay,
)
from evaluation_tools.from_zemax.zemax_windows import run_analysis

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

LOG = logging.getLogger("make_zemax_reference")
APERTURE = ("aperture_type", "aperture_value")


def defocus_name(defocus_mm: float) -> str:
    """The file name of one image distance: ``defocus_+1_mm``."""
    return f"defocus_{defocus_mm:+g}_mm"


def do_huygens_defocus(
    run: Run,
    load: Callable[[], dict[str, Any]],
    read_system: Callable[[Any], dict[str, Any]],
) -> None:
    """Every variant of the plan, each its own step (one that fails is recorded and the others
    still run); the record is written last.

    Parameters
    ----------
    run
        The run; its settings' ``huygens_defocus`` entry is the plan.
    load
        Opens the design afresh and returns what was read of it
        (``make_zemax_reference.open_design``).
    read_system
        Reads the system back (``make_zemax_reference.read_system``), for ``system.json``.
    """
    plan = huygens_defocus_plan(run.settings)
    LOG.info("==== %s", HUYGENS_DEFOCUS)
    record: dict[str, Any] = {"plan": plan, "variants": {}}
    for name, variant in plan["variants"].items():
        held = record["variants"][name] = {}
        run.attempt(
            f"{HUYGENS_DEFOCUS} {name}",
            lambda name=name, variant=variant, held=held: one_variant(
                run, plan, name, variant, held, load, read_system
            ),
        )
    record["failed"] = [step for step in run.failed if step.startswith(HUYGENS_DEFOCUS)]
    run.write_json(f"{HUYGENS_DEFOCUS}/{HUYGENS_DEFOCUS}_run.json", record)


def one_variant(
    run: Run,
    plan: dict[str, Any],
    name: str,
    variant: dict[str, Any],
    held: dict[str, Any],
    load: Callable[[], dict[str, Any]],
    read_system: Callable[[Any], dict[str, Any]],
) -> None:
    """One variant: the file afresh, its integral or stop set, then a Huygens PSF at each image
    distance. ``held`` is filled with what Zemax held."""
    folder = f"{HUYGENS_DEFOCUS}/{name}"
    LOG.info("==== %s", folder)
    before = load()
    hold_huygens_integral(run, variant.get("huygens_integral", "Auto"))
    if "stop_surface" in variant:
        move_stop(run, variant["stop_surface"])
    require_okay(run, folder)
    system = read_system(run)
    changed = [key for key in APERTURE if system[key] != before[key]]
    if changed:  # the stop's move must leave the light that is launched as it was
        raise RuntimeError(f"{folder}: {changed} changed: {[system[key] for key in changed]}")
    run.write_json(f"{folder}/system.json", system)
    held.update(
        {
            "huygens_integral": system["huygens_integral"],
            "stop_surface": int(run.oss.LDE.StopSurface),
            "image_distance_mm": {},
        }
    )
    gap = run.oss.LDE.GetSurfaceAt(run.oss.LDE.NumberOfSurfaces - 2)
    in_focus_mm = float(gap.Thickness)
    for defocus_mm in plan["defocus_mm"]:
        relative = f"{folder}/{defocus_name(defocus_mm)}"
        run.attempt(
            relative,
            lambda relative=relative, defocus_mm=defocus_mm: one_distance(
                run, plan, relative, gap, in_focus_mm + defocus_mm, defocus_mm, held
            ),
        )


def one_distance(
    run: Run,
    plan: dict[str, Any],
    relative: str,
    gap: Any,
    distance_mm: float,
    defocus_mm: float,
    held: dict[str, Any],
) -> None:
    """The Huygens PSF with the image ``distance_mm`` behind the last surface."""
    gap.Thickness = distance_mm
    run.oss.update_status()
    found_mm = float(gap.Thickness)
    if abs(found_mm - distance_mm) > THICKNESS_TOLERANCE_MM:
        raise RuntimeError(f"{relative}: the image is at {found_mm} mm, not {distance_mm} mm")
    require_okay(run, relative)
    run_analysis(
        run,
        relative,
        "HuygensPsf",
        {
            "Field": plan["field"],
            "Wavelength": wavelength_number(run.settings["sampling"]),
            "PupilSampleSize": plan["huygens_pupil"],
            "ImageSampleSize": plan["huygens_image"],
            "ImageDelta": plan["huygens_image_delta_um"],
        },
    )
    held["image_distance_mm"][defocus_name(defocus_mm)] = found_mm
    LOG.info("  %s", relative)
