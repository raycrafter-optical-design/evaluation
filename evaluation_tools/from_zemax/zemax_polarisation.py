"""The polarisation of the central ray in Zemax, for ``make_zemax_reference.py`` (raycrafter #623).

First run in Zemax on 2026-12-30 (OpticStudio 24.1.3).

Opt-in, in a design's ``zemax_analyses.json``::

    "polarisation": {
      "launches_deg": [0.0, 90.0],      # linear light, each angle from x towards y
      "after_surfaces": [5, 8],         # also read behind these; the image always is
      "jones": {"in_front_of_surface": 4, "kind": "wave_plate", "fast_axis_deg": 22.5,
                "waves": 0.5},
      "mirror_coating": "I.0000001"
    }

RayCrafter's export writes a wave plate or polariser as its plate of glass. ``jones`` puts Zemax's
Jones Matrix surface in front of that plate, with the matrix worked out here from what the part is
(``jones_matrix``), not taken from RayCrafter. ``mirror_coating`` is given to every mirror: Zemax takes
one without a coating as aluminium, which delays s against p. "I.<share>" is Zemax's simple ideal
coating, which passes that share and reflects the rest; it must pass more than nothing.

The file is traced as it is, and again with the change, so that the glass's losses cancel in the
ratio of the two. Written into ``polarisation/``:

``polarisation_run.json``
    For each of the systems ("as_exported", then "jones" or "coated"), each launch and each surface:
    the field (Ex, Ey, Ez, complex), the ray's direction and intensity, as Zemax gives them, and the
    surface's global rotation matrix. Field and direction are in the surface's own axes; behind an
    odd number of mirrors the direction has the opposite sign to where the light goes.
``ray_trace_<system>.txt``
    Zemax's own Polarization Ray Trace window, at its default settings: a second look only, and not
    of coated mirrors, for which Zemax wrote none.

**Phase.** Zemax's fields go as cos(w t - k z), so light that is delayed has a negative phase.
"""

from __future__ import annotations

import cmath
import logging
import math
from typing import Any

from evaluation_tools.from_zemax.zemax_settings import POLARISATION as FOLDER

LOG = logging.getLogger("make_zemax_reference")

IMAGE = -1  # the batch ray trace's number for the image surface
KINDS = {
    "wave_plate": ("fast_axis_deg", "waves"),
    "polariser": ("axis_deg", "extinction_ratio"),
}
# What the trace gives after the ray's number, in the order Zemax gave it on 2026-12-30: the ray's
# place and direction come before its field
COLUMNS = (
    "error",
    "x",
    "y",
    "z",
    "l",
    "m",
    "n",
    "exr",
    "exi",
    "eyr",
    "eyi",
    "ezr",
    "ezi",
    "intensity",
)
READ_BACK_TOLERANCE = 1e-9


def polarisation_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``polarisation`` settings, checked; SystemExit if they cannot be used."""
    plan = dict(settings[FOLDER])
    if not plan.get("launches_deg"):
        raise SystemExit("polarisation: 'launches_deg' must list the angles of the light")
    plan.setdefault("after_surfaces", [])
    if "jones" in plan and "mirror_coating" in plan:
        raise SystemExit("polarisation: 'jones' or 'mirror_coating', not both")
    jones = plan.get("jones")
    if jones is not None:
        needed = {"in_front_of_surface", "kind", *KINDS.get(jones.get("kind"), ())}
        if jones.get("kind") not in KINDS or needed != set(jones):
            raise SystemExit(f"polarisation: 'jones' needs exactly {sorted(needed)}")
    return plan


def jones_matrix(jones: dict[str, Any]) -> list[complex]:
    """A, B, C, D of Zemax's Jones Matrix surface: Ex' = A Ex + B Ey, Ey' = C Ex + D Ey.

    What passes along the part's axis is unchanged. Across it a wave plate delays the light by
    ``waves``, a negative phase in Zemax, and a polariser passes 1 / extinction ratio of its power.
    """
    if jones["kind"] == "wave_plate":
        angle, across = jones["fast_axis_deg"], cmath.exp(-2j * math.pi * jones["waves"])
    else:
        angle, across = jones["axis_deg"], complex(math.sqrt(1.0 / jones["extinction_ratio"]))
    cosine, sine = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    mixed = (1.0 - across) * cosine * sine
    return [
        cosine**2 + across * sine**2,
        mixed,
        mixed,
        sine**2 + across * cosine**2,
    ]


# --------------------------------------------------------------------------------------------
# The step (Zemax)
# --------------------------------------------------------------------------------------------


def do_polarisation(run: Any, plan: dict[str, Any]) -> None:
    """Write ``polarisation/`` for the design Zemax has loaded; ``run`` is
    ``make_zemax_reference.Run``. Each system is a step of its own."""
    LOG.info("==== %s", FOLDER)
    record: dict[str, Any] = {
        "plan": plan,
        "wavelength_number": run.wavelength,
        "columns": COLUMNS,
        "systems": {},
    }
    already_failed = len(run.failed)

    def trace(name: str, after: list[int]) -> None:
        rows = run.attempt(f"polarisation {name}", lambda: trace_launches(run, plan, after))
        if rows is not None:
            record["systems"][name] = rows
        if name != "coated":  # Zemax wrote no text of that one (2026-12-30)
            write_window(run, name)

    run.attempt("polarisation: the system's own setting", lambda: polarise_system(run, plan))
    after = [int(surface) for surface in plan["after_surfaces"]]
    trace("as_exported", after)
    if "jones" in plan:
        front = int(plan["jones"]["in_front_of_surface"])
        matrix = run.attempt(
            "polarisation: the Jones Matrix surface",
            lambda: insert_jones_surface(run, front, jones_matrix(plan["jones"])),
        )
        if matrix is not None:
            record["jones_matrix_read_back"] = matrix
            trace("jones", [s + 1 if s >= front else s for s in after])
    elif "mirror_coating" in plan:
        coated = run.attempt(
            "polarisation: the mirrors' coating", lambda: coat_mirrors(run, plan["mirror_coating"])
        )
        if coated is not None:
            record["coated_surfaces"] = coated
            trace("coated", after)
    record["failed"] = run.failed[already_failed:]
    run.write_json(f"{FOLDER}/polarisation_run.json", record)


def polarise_system(run: Any, plan: dict[str, Any]) -> None:
    """The first launch as the system's own polarisation, which Zemax's window reads."""
    angle = math.radians(plan["launches_deg"][0])
    settings = run.oss.SystemData.Polarization
    settings.Unpolarized = False
    settings.Method = run.zos.ZOSAPI.SystemData.PolarizationMethod.XAxisMethod
    settings.Jx, settings.Jy = math.cos(angle), math.sin(angle)
    settings.XPhase = settings.YPhase = 0.0


def write_window(run: Any, name: str) -> None:
    """The text of Zemax's Polarization Ray Trace window at its default settings. Nothing is compared
    with it, so if Zemax does not give it that is said in the log and is not a failed step."""
    from evaluation_tools.from_zemax.zemax_windows import run_analysis

    warnings_before = list(run.warnings)
    try:
        run_analysis(run, f"{FOLDER}/ray_trace_{name}", "PolarizationRayTrace", {})
    except Exception as error:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
        LOG.info("  (no text of Zemax's own window for %s; it is not needed)", name)
        LOG.debug("%s", error)
        run.warnings[:] = warnings_before  # a warning is a result: the file was read otherwise


def insert_jones_surface(run: Any, front: int, matrix: list[complex]) -> list[float]:
    """Put a Jones Matrix surface in air directly in front of surface ``front``; return its eight
    numbers as Zemax has them. Every surface from ``front`` on moves back by one."""
    lde = run.oss.LDE
    if lde.GetSurfaceAt(front - 1).Material not in ("", "-", None):
        raise RuntimeError(f"surface {front} has glass in front of it, not air")
    surface = lde.InsertNewSurfaceAt(front)
    kind = run.zos.ZOSAPI.Editors.LDE.SurfaceType.JonesMatrix
    if not surface.ChangeType(surface.GetSurfaceTypeSettings(kind)):
        raise RuntimeError("Zemax did not make the surface a Jones Matrix")
    surface.Thickness = 0.0
    wanted = [part for number in matrix for part in (number.real, number.imag)]
    columns = run.zos.ZOSAPI.Editors.LDE.SurfaceColumn
    cells = [surface.GetSurfaceCell(getattr(columns, f"Par{i}")) for i in range(1, 9)]
    for cell, value in zip(cells, wanted):
        cell.DoubleValue = value
    run.oss.update_status()
    found = [float(cell.DoubleValue) for cell in cells]
    if any(abs(a - b) > READ_BACK_TOLERANCE for a, b in zip(found, wanted)):
        raise RuntimeError(f"the Jones Matrix reads back as {found}, not {wanted}")
    return found


def coat_mirrors(run: Any, coating: str) -> list[int]:
    """Give every mirror ``coating``; return their surface numbers."""
    lde = run.oss.LDE
    mirrors = [
        number
        for number in range(lde.NumberOfSurfaces)
        if str(lde.GetSurfaceAt(number).Material).upper() == "MIRROR"
    ]
    for number in mirrors:
        surface = lde.GetSurfaceAt(number)
        surface.Coating = coating
        if str(surface.Coating).upper() != coating.upper():
            raise RuntimeError(f"surface {number}: coating reads back {surface.Coating!r}")
    run.oss.update_status()
    return mirrors


def trace_launches(run: Any, plan: dict[str, Any], after: list[int]) -> list[dict[str, Any]]:
    """The central ray of field 0 for each launch, behind each surface and at the image."""
    rows = []
    for surface in [*after, IMAGE]:
        number = run.oss.LDE.NumberOfSurfaces - 1 if surface == IMAGE else surface
        frame = [float(value) for value in list(run.oss.LDE.GetGlobalMatrix(number))[1:10]]
        for launch_deg in plan["launches_deg"]:
            ray = trace_central_ray(run, launch_deg, surface)
            if ray["error"]:
                raise RuntimeError(f"the ray to surface {number} has error {ray['error']}")
            rows.append(
                {
                    "launch_deg": launch_deg,
                    "surface": "image" if surface == IMAGE else number,
                    "rotation": frame,
                    **ray,
                }
            )
    return rows


def trace_central_ray(run: Any, launch_deg: float, surface: int) -> dict[str, Any]:
    """The batch ray trace's polarised ray along the axis, in linear light at ``launch_deg``."""
    from evaluation_tools.from_zemax.zemax_windows import plain

    angle = math.radians(launch_deg)
    tool = run.oss.Tools.OpenBatchRayTrace()
    try:
        rays = tool.CreateNormPol(
            1,
            run.zos.ZOSAPI.Tools.RayTrace.RaysType.Real,
            math.cos(angle),
            math.sin(angle),
            0.0,
            0.0,
            surface,
        )
        # Field, pupil, then the ray's own field: all 0 means the light given above
        rays.AddRay(run.wavelength, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        tool.RunAndWaitForCompletion()
        rays.StartReadingResults()
        found, _number, *values = rays.ReadNextResultFull()
    finally:
        tool.Close()
    if not found or len(values) != len(COLUMNS):
        raise RuntimeError(f"Zemax gave no ray, or not the numbers expected: {found}, {values}")
    return {
        name: int(value) if name == "error" else plain(float(value))
        for name, value in zip(COLUMNS, values)
    }
