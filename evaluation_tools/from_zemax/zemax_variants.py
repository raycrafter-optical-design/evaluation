"""Variants of a design that ask Zemax one more question, for ``make_zemax_reference.py``
(evaluation #288, #269; raycrafter #572).

Each step here changes the loaded system through Zemax and then **reads Zemax's own verdict on it**
(``require_okay``): its status text, and a trace of the chief ray and four rays at half the pupil
to the image. An invalid system (a stop that Zemax cannot honour, an object it cannot place)
traces no rays, and the missing rays would look like a failure of the tool being tested. Nothing
is set by hand in OpticStudio, and every value set is read back.

``set_huygens_integral``
    ``sampling.huygens_integral`` (``Auto``, ``ForcePlanar``, ``ForceSpherical``), set on every
    load through ``SystemData.Advanced.HuygensIntegralMethod`` (evaluation #288). Zemax's Huygens
    PSF gives a Strehl ratio that RayCrafter's sphere does not reproduce on focal designs; the
    planar and spherical Huygens integrals are Zemax's own two choices.
``do_finite_object`` (``--only finite_object``)
    The file at its own fields with the object surface moved to a finite distance and each ray
    aiming setting of the plan in turn (raycrafter #572): US02158507-1's front stop with its
    object at 300 mm, with real aiming and with aiming off, to say whether Zemax fills a curved
    front stop for a finite object as it does for an infinite one.
``move_stop`` (``--only stop_on_galvo``)
    The stop moved onto another surface, for the galvo scan of twinkle_scan_lens (evaluation
    #269): the bench's equivalent beams use the galvo as the stop, the file has it behind the
    lenses, and the reference sphere of the wavefront is taken about the stop's image.

NOT YET RUN IN ZEMAX: written on 2026-12-24 without OpticStudio at hand, from ZOSPy 2.2.0's
stubs and the calls ``make_zemax_reference.py`` already makes (``ApertureType`` and ``RayAiming``
set and read back, ``IsStop`` as the field sweep sets it). A call that does not work stops that
one step with its message, and the others still run.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_rays import trace_pupil
from evaluation_tools.from_zemax.zemax_settings import (
    FINITE_OBJECT,
    finite_object_plan,
    finite_object_system_name,
    huygens_integral_member,
    status_problem,
)
from evaluation_tools.from_zemax.zemax_windows import plain

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

LOG = logging.getLogger("make_zemax_reference")

# The chief ray and four rays at half the pupil's radius: all must reach the image.
CHECK_PUPIL = ([0.0, 0.5, -0.5, 0.0, 0.0], [0.0, 0.0, 0.0, 0.5, -0.5])
THICKNESS_TOLERANCE_MM = 1e-9


def require_okay(run: Run, step: str) -> None:
    """Stop the step unless Zemax says the system is valid and traces its check rays.

    Zemax's status (``update_status``) must be empty or "Okay", and the chief ray of field 1 and
    four rays at half the pupil must reach the image with no error code.

    Raises
    ------
    RuntimeError
        With Zemax's own message, or the rays that did not trace.
    """
    problem = status_problem(run.oss.update_status())
    if problem:
        raise RuntimeError(f"{step}: Zemax says the system is not valid: {problem}")
    rays = trace_pupil(run, 0.0, 0.0, "Image", pupil=CHECK_PUPIL)
    stopped = [(ray["px"], ray["py"], ray["ErrorCode"]) for ray in rays if ray["ErrorCode"] != 0]
    if stopped:
        raise RuntimeError(f"{step}: rays did not reach the image (px, py, error code): {stopped}")


def set_huygens_integral(run: Run) -> None:
    """Set the Huygens integral method the settings ask for (``sampling.huygens_integral``), read
    it back, and check Zemax's status. Nothing is done where the settings do not ask: the file
    keeps its own (``Auto``)."""
    member = huygens_integral_member(run.settings["sampling"])
    if member is not None:
        hold_member(run, member)


def hold_huygens_integral(run: Run, setting: str) -> None:
    """As ``set_huygens_integral``, for one setting by its name in the settings (``Auto``,
    ``ForcePlanar``, ``ForceSpherical``)."""
    hold_member(run, huygens_integral_member({"huygens_integral": setting}))


def hold_member(run: Run, member: str) -> None:
    """Set the Huygens integral to ``member`` of Zemax's enumeration, read it back, and check
    Zemax's status and rays."""
    advanced = run.oss.SystemData.Advanced
    settings_type = run.zos.ZOSAPI.SystemData.HuygensIntegralSettings
    advanced.HuygensIntegralMethod = getattr(settings_type, member)
    held = str(advanced.HuygensIntegralMethod)
    if held != member:
        raise RuntimeError(f"the Huygens integral is {held}, not {member}")
    require_okay(run, f"huygens_integral {member}")


def move_stop(run: Run, surface: int) -> dict[str, Any]:
    """Make ``surface`` the system's stop, as the field sweep does, read it back, and check
    Zemax's status and rays.

    Returns
    -------
    dict
        ``stop_surface_before`` and ``stop_surface``, for the record.

    Raises
    ------
    RuntimeError
        If Zemax keeps another stop, or calls the system invalid.
    """
    lens_data = run.oss.LDE
    before = int(lens_data.StopSurface)
    lens_data.GetSurfaceAt(surface).IsStop = True
    run.oss.update_status()
    if int(lens_data.StopSurface) != surface:
        raise RuntimeError(f"the stop is at surface {lens_data.StopSurface}, not {surface}")
    require_okay(run, f"stop on surface {surface}")
    return {"stop_surface_before": before, "stop_surface": surface}


def set_object_distance(run: Run, distance_mm: float) -> float:
    """Put the object surface ``distance_mm`` in front of the first surface, read it back, and
    return the distance it had (1e10 for an object at infinity)."""
    surface = run.oss.LDE.GetSurfaceAt(0)
    before = plain(surface.Thickness)
    surface.Thickness = float(distance_mm)
    held = plain(surface.Thickness)
    if held is None or abs(held - distance_mm) > THICKNESS_TOLERANCE_MM:
        raise RuntimeError(f"the object distance is {held} mm, not {distance_mm} mm")
    return before


def set_ray_aiming(run: Run, setting: str) -> None:
    """Set ray aiming (``off``, ``paraxial`` or ``real``) as ``do_ray_aiming`` does, read it back."""
    method = getattr(run.zos.ZOSAPI.SystemData.RayAimingMethod, setting.capitalize())
    run.oss.SystemData.RayAiming.RayAiming = method
    if str(run.oss.SystemData.RayAiming.RayAiming) != str(method):
        raise RuntimeError(f"ray aiming is {run.oss.SystemData.RayAiming.RayAiming}")


def do_finite_object(
    run: Run,
    load: Callable[[], dict[str, Any]],
    analyse: Callable[[str], None],
) -> None:
    """The file with its object at the plan's distance, once for each ray-aiming setting.

    Each setting is its own step (one that fails is recorded and the others still run). The
    system is loaded afresh, the object distance and the aiming set and read back, Zemax's status
    and rays checked (``require_okay``), the system saved as ``system.zmx`` and everything done for
    ``own_fields`` is done again (``analyse``) in ``finite_object/object_<d>mm_aiming_<setting>/``.

    Parameters
    ----------
    run
        The run; its settings' ``finite_object`` entry is the plan.
    load
        Opens the design afresh (``make_zemax_reference.open_design``).
    analyse
        Given the folder, reads the system back and does the surfaces and fields there.
    """
    plan = finite_object_plan(run.settings)
    LOG.info("==== %s", FINITE_OBJECT)
    for setting in plan["ray_aiming"]:
        name = finite_object_system_name(plan, setting)
        run.attempt(
            f"{FINITE_OBJECT} aiming {setting}",
            lambda setting=setting, name=name: one_finite_object(
                run, plan, setting, name, load, analyse
            ),
        )


def one_finite_object(
    run: Run,
    plan: dict[str, Any],
    setting: str,
    name: str,
    load: Callable[[], dict[str, Any]],
    analyse: Callable[[str], None],
) -> None:
    """One system of ``do_finite_object``."""
    LOG.info("==== %s", name)
    load()
    before = set_object_distance(run, plan["distance_mm"])
    set_ray_aiming(run, setting)
    require_okay(run, name)
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    run.write_json(
        f"{name}/finite_object.json",
        {
            "object_distance_mm": plan["distance_mm"],
            "object_distance_before_mm": before,
            "ray_aiming": setting,
            "status": str(run.oss.update_status()),
        },
    )
    analyse(name)
