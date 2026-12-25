"""A curved image replaced by its tangent plane at a field's chief ray, for
``make_zemax_reference.py`` (``--only tangent_plane_image``, evaluation #264).

Zemax's Huygens MTF on ``conic_image_paraboloid_r4`` is 0.36 to 0.39 from its own FFT MTF at 5 and
10 degrees, where the chief ray meets the paraboloid 7.6 and 15 degrees off its normal. This step
asks whether that comes from the image being tilted to the chief ray or from it being curved: for
each field of the plan the image is made a flat plane through the point P where the chief ray
meets the paraboloid, square to the paraboloid's normal there (its tangent plane), and Zemax's
FFT MTF, Huygens MTF and Huygens PSF of that field are taken there, with the design's own
settings. Over the spot (13 to 50 um) the plane and the paraboloid differ by under 0.1 um in sag.

The change, made through Zemax for each plane, from the file afresh:

1. the gap in front of the image is shortened by the sag of P (``sag_mm``), so that its end is
   level with P;
2. a coordinate break is inserted in front of the image: decentre y ``chief_y_mm``, tilt about x
   ``tilt_about_x_deg``, thickness 0;
3. the image is made a flat Standard surface.

After each change Zemax's own status is read and the chief ray and four rays at half the pupil
are traced (``zemax_variants.require_okay``); every value set is read back. Then Zemax's own
geometry is checked: the image's global matrix must put its vertex at P and its axis along the
paraboloid's normal, and the field's chief ray must meet the plane at its vertex (within 1e-6
mm). ``tangent_plane.json`` records those numbers and the chief ray's angle to the normal.

The signs are Zemax's, as its own output shows them: a decentre y of +50.8 mm puts the next
surface at y = +50.8 (``oap_built_90deg``), and a tilt about x of +45 degrees turns the local z
axis to (0, -sin 45, cos 45) in global axes (``fold_one_up``). The normal of a sag z(y) with slope
dz/dy is (0, -slope, 1) / |.|, so the tilt is atan(slope): -12.50 and -24.83 degrees here.

Also, as a control, the three analyses of the paraboloid as exported at the plan's
``control_fields`` (0 degrees), with the same settings as the reference run.

This is a test, not a reference: the output goes to ``Zemax_reference_output/tangent_plane_image/``
beside the run, which it does not change, and nothing in it is scored.

First run on 2026-12-25 (OpticStudio 24.1.3), with no failed step; the coordinate break's cells took
their values as ``DoubleValue``. It was written without OpticStudio at hand, each call mirroring one
that had run: ``InsertNewSurfaceAt`` (``zemax_inserted_surfaces``), ``ChangeType`` with
``GetSurfaceTypeSettings`` (``zemax_probe``; ``SurfaceType.CoordinateBreak`` and ``Standard`` are
members in ZOSPy 2.2.0's stubs; the converted file of ``parabolic_scan_engine``'s probe shows
``ChangeType`` at work), a ``Par`` cell's ``DoubleValue`` (read in
``make_zemax_reference.tilt_about_x_deg``; set as ``IntegerValue`` is in
``set_paraxial_opd_mode``, where Zemax's refusal of a double for an integer cell showed the setter
at work; ``set_parameter`` can fall back on the surface's ``SurfaceData``),
``Thickness`` and ``Radius`` (the field sweep, ``flatten_image``), ``TypeName``
(``read_surfaces``: "Coordinate Break", "Standard") and ``GetGlobalMatrix`` (``surface_rows``).
ZOSPy is not imported here, so this can be tested anywhere.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_rays import trace_pupil
from evaluation_tools.from_zemax.zemax_settings import (
    TANGENT_PLANE_IMAGE,
    angle_label,
    beam_analyses,
)
from evaluation_tools.from_zemax.zemax_variants import CHECK_PUPIL, require_okay
from evaluation_tools.from_zemax.zemax_windows import write_analyses

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

LOG = logging.getLogger("make_zemax_reference")

# The analyses taken on each plane and on the control, by their file names in ``beam_analyses``
# (so their settings are the reference run's): Zemax's two MTFs and the PSF behind the Huygens one.
ANALYSES = ("fft_mtf", "huygens_mtf", "huygens_psf")
PLANE_KEYS = ("field", "field_y_deg", "chief_y_mm", "sag_mm", "slope", "tilt_about_x_deg")
POSITION_TOLERANCE_MM = 1e-6  # where the chief ray meets a surface, and where the plane is
DIRECTION_TOLERANCE = 1e-9  # the plane's axis against the normal; the tilt against atan(slope)
VALUE_TOLERANCE = 1e-9  # a value read back against the one set (mm or degrees)
RAY_DIRECTION_TOLERANCE = 1e-6  # the chief ray's direction cosine on the plane against P's
# The cells of a coordinate break (``LDE.SurfaceColumn``), as in the file's PARM 1 to 6
DECENTRE_Y_COLUMN, TILT_ABOUT_X_COLUMN = "Par2", "Par3"
# The same two as ``ISurfaceCoordinateBreak`` properties (ZOSPy 2.2.0's stubs), the second way
DECENTRE_Y_PROPERTY, TILT_ABOUT_X_PROPERTY = "Decenter_Y", "TiltAbout_X"
COORDINATE_BREAK, STANDARD = "CoordinateBreak", "Standard"  # ``LDE.SurfaceType`` members
COORDINATE_BREAK_NAME, STANDARD_NAME = "Coordinate Break", "Standard"  # their ``TypeName``
COMMENT = "tangent plane, evaluation #264"


# --------------------------------------------------------------------------------------------
# The plan (no Zemax)
# --------------------------------------------------------------------------------------------


def tangent_plane_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``tangent_plane_image`` settings, checked.

    ``image_surface`` is the image's number in the file (the last surface); ``control_fields``
    the fields analysed on the file as it is; ``planes`` one entry for each tangent plane:
    ``field`` (Zemax's number), ``field_y_deg``, ``chief_y_mm`` and ``sag_mm`` (where the chief
    ray meets the image, in the image's own axes), ``slope`` (dz/dy of the image there) and
    ``tilt_about_x_deg``, which must be atan(slope).

    Raises
    ------
    SystemExit
        Naming what is wrong.
    """
    plan = settings[TANGENT_PLANE_IMAGE]
    image = plan.get("image_surface")
    if not isinstance(image, int) or isinstance(image, bool) or image < 2:
        raise SystemExit(f"{TANGENT_PLANE_IMAGE}: 'image_surface' must be a surface number.")
    if "as_exported" not in settings:
        raise SystemExit(f"{TANGENT_PLANE_IMAGE}: only a design made in RayCrafter has one.")
    planes = plan.get("planes")
    if not planes:
        raise SystemExit(f"{TANGENT_PLANE_IMAGE}: 'planes' lists no plane.")
    checked = []
    for plane in planes:
        missing = [key for key in PLANE_KEYS if key not in plane]
        if missing:
            raise SystemExit(f"{TANGENT_PLANE_IMAGE}: a plane lacks {', '.join(missing)}.")
        tilt = math.degrees(math.atan(plane["slope"]))
        if abs(tilt - plane["tilt_about_x_deg"]) > DIRECTION_TOLERANCE:
            raise SystemExit(
                f"{TANGENT_PLANE_IMAGE}: field {plane['field']}'s tilt is "
                f"{plane['tilt_about_x_deg']} deg, not atan(slope) = {tilt} deg."
            )
        checked.append({key: plane[key] for key in PLANE_KEYS})
    return {
        "image_surface": image,
        "control_fields": [int(field) for field in plan.get("control_fields", [])],
        "planes": checked,
    }


def plane_folder(plane: dict[str, Any]) -> str:
    """The folder (inside ``tangent_plane_image/``) of one plane's system and analyses."""
    return f"{TANGENT_PLANE_IMAGE}/field_{angle_label(plane['field_y_deg'])}_deg"


def control_folder(field_y_deg: float) -> str:
    """The folder of the control: the paraboloid as exported, at one field."""
    return f"{TANGENT_PLANE_IMAGE}/paraboloid_field_{angle_label(field_y_deg)}_deg"


def normal(slope: float) -> tuple[float, float, float]:
    """The unit normal, towards +z, of a surface z(y) with slope dz/dy at the point."""
    length = math.hypot(1.0, slope)
    return (0.0, -slope / length, 1.0 / length)


def plane_analyses(sampling: dict[str, Any], field: int) -> list[tuple[str, str, dict[str, Any]]]:
    """The ``ANALYSES`` of one field with the reference run's settings (``beam_analyses``)."""
    chosen = [each for each in beam_analyses(sampling, field) if each[0] in ANALYSES]
    missing = set(ANALYSES) - {each[0] for each in chosen}
    if missing:
        raise SystemExit(f"{TANGENT_PLANE_IMAGE}: the settings ask for no {sorted(missing)}.")
    return chosen


def field_pupil_point(system: dict[str, Any], field: int) -> tuple[float, float, float]:
    """``(field_y, hx, hy)`` of one of the system's fields: normalised by the largest field, as
    ``make_zemax_reference.normalised_fields`` does."""
    fields = system["fields"]
    largest = max(math.hypot(f["x"], f["y"]) for f in fields) or 1.0
    chosen = fields[field - 1]
    return chosen["y"], chosen["x"] / largest, chosen["y"] / largest


def global_frame(run: Run, surface: int) -> tuple[list[list[float]], list[float]]:
    """Zemax's global matrix of a surface: its rotation (by rows, turning local into global) and
    its vertex (mm).

    Raises
    ------
    RuntimeError
        If Zemax says it could not work the matrix out.
    """
    matrix = list(run.oss.LDE.GetGlobalMatrix(surface))  # success, 9 rotation terms, x, y, z
    if not matrix[0]:
        raise RuntimeError(f"Zemax gives no global matrix for surface {surface}")
    terms = [float(value) for value in matrix[1:13]]
    return [terms[0:3], terms[3:6], terms[6:9]], terms[9:12]


def chief_ray(run: Run, hx: float, hy: float) -> dict[str, Any]:
    """The chief ray of a field at the image, in the image's own axes: the first ray of the
    trace ``require_okay`` makes."""
    ray = trace_pupil(run, hx, hy, "Image", pupil=CHECK_PUPIL)[0]
    if ray["ErrorCode"] != 0:
        raise RuntimeError(f"the chief ray did not reach the image (error {ray['ErrorCode']})")
    return ray


# --------------------------------------------------------------------------------------------
# The step (Zemax)
# --------------------------------------------------------------------------------------------


def do_tangent_plane_image(
    run: Run,
    load: Callable[[], dict[str, Any]],
    read_system: Callable[[Any], dict[str, Any]],
) -> None:
    """The control fields on the paraboloid, then each plane of the plan, each its own step (one
    that fails is recorded and the others still run).

    Parameters
    ----------
    run
        The run; its settings' ``tangent_plane_image`` entry is the plan.
    load
        Opens the design afresh and returns what was read of it
        (``make_zemax_reference.open_design``).
    read_system
        Reads the system back (``make_zemax_reference.read_system``), for ``system.json``.
    """
    plan = tangent_plane_plan(run.settings)
    sampling = run.settings["sampling"]
    LOG.info("==== %s", TANGENT_PLANE_IMAGE)
    for field in plan["control_fields"]:
        run.attempt(
            f"{TANGENT_PLANE_IMAGE} paraboloid field {field}",
            lambda field=field: one_control(run, field, sampling, load),
        )
    for plane in plan["planes"]:
        run.attempt(
            f"{TANGENT_PLANE_IMAGE} field {plane['field']}",
            lambda plane=plane: one_plane(run, plan, plane, sampling, load, read_system),
        )


def one_control(
    run: Run, field: int, sampling: dict[str, Any], load: Callable[[], dict[str, Any]]
) -> None:
    """The analyses of one field on the file as exported, with the reference run's settings."""
    system = load()
    require_okay(run, f"{TANGENT_PLANE_IMAGE} as exported")
    field_y, _, _ = field_pupil_point(system, field)
    folder = control_folder(field_y)
    LOG.info("==== %s", folder)
    write_analyses(run, folder, plane_analyses(sampling, field))


def one_plane(
    run: Run,
    plan: dict[str, Any],
    plane: dict[str, Any],
    sampling: dict[str, Any],
    load: Callable[[], dict[str, Any]],
    read_system: Callable[[Any], dict[str, Any]],
) -> None:
    """One plane of ``do_tangent_plane_image``: the image replaced by its tangent plane at the
    field's chief ray, checked against Zemax's own geometry, saved and analysed."""
    folder = plane_folder(plane)
    LOG.info("==== %s", folder)
    system = load()
    require_okay(run, f"{folder} as exported")
    field_y, hx, hy = field_pupil_point(system, plane["field"])
    if abs(field_y - plane["field_y_deg"]) > VALUE_TOLERANCE:
        raise RuntimeError(
            f"field {plane['field']} is at {field_y} deg, not {plane['field_y_deg']}"
        )
    lde = run.oss.LDE
    image = plan["image_surface"]
    if lde.NumberOfSurfaces - 1 != image:
        raise RuntimeError(f"the image is surface {lde.NumberOfSurfaces - 1}, not {image}")

    # Where Zemax's chief ray meets the paraboloid: it must be the plan's P.
    before = chief_ray(run, hx, hy)
    found = (before["X"], before["Y"], before["Z"])
    wanted = (0.0, plane["chief_y_mm"], plane["sag_mm"])
    if any(abs(a - b) > POSITION_TOLERANCE_MM for a, b in zip(found, wanted, strict=True)):
        raise RuntimeError(f"the chief ray meets the image at {found}, not at {wanted}")
    _, vertex_before = global_frame(run, image)

    gap = shorten_gap(run, image - 1, plane["sag_mm"])
    require_okay(run, f"{folder} gap shortened")
    insert_coordinate_break(run, image, plane)
    require_okay(run, f"{folder} coordinate break")
    image += 1
    flatten_to_standard(run, image)
    require_okay(run, f"{folder} flat image")

    # Saved before the geometry is checked, so that a plane Zemax put elsewhere can be looked at.
    run.oss.save_as(run.path(f"{folder}/system.zmx").resolve())
    run.write_json(f"{folder}/system.json", read_system(run))
    record = check_plane(run, image, plane, vertex_before, before, hx, hy)
    record.update(
        {"gap_before_mm": gap[0], "gap_mm": gap[1], "status": str(run.oss.update_status())}
    )
    run.write_json(f"{folder}/tangent_plane.json", {**plane, **record})
    write_analyses(run, folder, plane_analyses(sampling, plane["field"]))


def shorten_gap(run: Run, surface: int, sag_mm: float) -> tuple[float, float]:
    """Add ``sag_mm`` (negative for a paraboloid that curves back) to the thickness of the surface
    in front of the image, read it back; return the thickness before and after."""
    row = run.oss.LDE.GetSurfaceAt(surface)
    before = float(row.Thickness)
    wanted = before + sag_mm
    row.Thickness = wanted
    run.oss.update_status()
    held = float(row.Thickness)
    if abs(held - wanted) > VALUE_TOLERANCE:
        raise RuntimeError(f"surface {surface}'s thickness is {held} mm, not {wanted} mm")
    return before, held


def insert_coordinate_break(run: Run, number: int, plane: dict[str, Any]) -> None:
    """Insert a coordinate break at ``number`` (in front of the image), decentred by
    ``chief_y_mm`` in y and tilted by ``tilt_about_x_deg`` about x, thickness 0; read back."""
    lde = run.oss.LDE
    count = lde.NumberOfSurfaces
    row = lde.InsertNewSurfaceAt(number)
    if lde.NumberOfSurfaces != count + 1:
        raise RuntimeError(f"inserting a surface left {lde.NumberOfSurfaces} surfaces")
    surface_types = run.zos.ZOSAPI.Editors.LDE.SurfaceType
    row.ChangeType(row.GetSurfaceTypeSettings(getattr(surface_types, COORDINATE_BREAK)))
    if str(row.TypeName) != COORDINATE_BREAK_NAME:
        raise RuntimeError(f"surface {number} is a {row.TypeName}, not a coordinate break")
    row.Comment = COMMENT
    row.Thickness = 0.0
    for column, name, value in (
        (DECENTRE_Y_COLUMN, DECENTRE_Y_PROPERTY, plane["chief_y_mm"]),
        (TILT_ABOUT_X_COLUMN, TILT_ABOUT_X_PROPERTY, plane["tilt_about_x_deg"]),
    ):
        set_parameter(run, row, column, name, float(value))
    if abs(float(row.Thickness)) > VALUE_TOLERANCE:
        raise RuntimeError(f"the coordinate break's thickness is {row.Thickness} mm, not 0")
    if lde.NumberOfSurfaces - 1 != number + 1:
        raise RuntimeError("the image surface is not right behind the coordinate break")


def parameter_held(run: Run, row: Any, column: str) -> float:
    """A coordinate break's parameter as the lens data holds it, read as a double cell (the read
    that has run: ``make_zemax_reference.tilt_about_x_deg``, ``coordinate_break_parameters``)."""
    return float(
        row.GetSurfaceCell(getattr(run.zos.ZOSAPI.Editors.LDE.SurfaceColumn, column)).DoubleValue
    )


def set_parameter(run: Run, row: Any, column: str, name: str, value: float) -> None:
    """Set one of a coordinate break's parameters and read it back.

    First as the editor cell's ``DoubleValue`` (``Par2`` and ``Par3`` of a coordinate break are
    double cells: Zemax's committed runs read them so; its setter refused a double only for an
    integer cell, ``set_paraxial_opd_mode``). Never yet set in a run, so if Zemax refuses that or
    does not hold the value, then through the surface's own properties (``SurfaceData``, which
    ZOSPy casts to ``ISurfaceCoordinateBreak``: ``Decenter_Y``, ``TiltAbout_X``). The log says
    which way took.

    Raises
    ------
    RuntimeError
        If neither way leaves the value in the lens data.
    """
    cell = row.GetSurfaceCell(getattr(run.zos.ZOSAPI.Editors.LDE.SurfaceColumn, column))
    try:
        cell.DoubleValue = value
        run.oss.update_status()
        held = parameter_held(run, row, column)
        if abs(held - value) <= VALUE_TOLERANCE:
            LOG.info("  coordinate break %s = %r (as the cell's DoubleValue)", column, held)
            return
        problem = f"the cell holds {held}"
    except Exception as error:  # noqa: BLE001  (tried the other way below; both are logged)
        problem = f"setting the cell failed: {error}"
    LOG.info("  coordinate break %s: %s; set as SurfaceData.%s instead", column, problem, name)
    setattr(row.SurfaceData, name, value)
    run.oss.update_status()
    held = parameter_held(run, row, column)
    if abs(held - value) > VALUE_TOLERANCE:
        raise RuntimeError(f"the coordinate break's {column} is {held}, not {value} ({problem})")
    LOG.info("  coordinate break %s = %r (as SurfaceData.%s)", column, held, name)


def flatten_to_standard(run: Run, image: int) -> None:
    """Make the image a flat Standard surface (no aspheric term left; a conic does nothing at zero
    curvature), read back."""
    row = run.oss.LDE.GetSurfaceAt(image)
    surface_types = run.zos.ZOSAPI.Editors.LDE.SurfaceType
    row.ChangeType(row.GetSurfaceTypeSettings(getattr(surface_types, STANDARD)))
    row.Radius = float("inf")
    run.oss.update_status()
    if str(row.TypeName) != STANDARD_NAME:
        raise RuntimeError(f"the image is a {row.TypeName}, not a Standard surface")
    if abs(float(row.Radius)) < 1e9:
        raise RuntimeError(f"the image surface is still curved (radius {row.Radius} mm)")


def check_plane(
    run: Run,
    image: int,
    plane: dict[str, Any],
    vertex_before: list[float],
    before: dict[str, Any],
    hx: float,
    hy: float,
) -> dict[str, Any]:
    """Check Zemax's own geometry of the new image, and return it for ``tangent_plane.json``.

    The image's vertex must be P (the old vertex moved by ``chief_y_mm`` in y and ``sag_mm`` in
    z), its local z axis the paraboloid's normal there and its local x the global x; the chief ray
    must meet it at its vertex, and its direction there must be the one it had at P.

    Raises
    ------
    RuntimeError
        Naming the first number that is not as it should be.
    """
    rotation, vertex = global_frame(run, image)
    wanted_vertex = [
        vertex_before[0],
        vertex_before[1] + plane["chief_y_mm"],
        vertex_before[2] + plane["sag_mm"],
    ]
    if any(abs(a - b) > POSITION_TOLERANCE_MM for a, b in zip(vertex, wanted_vertex, strict=True)):
        raise RuntimeError(f"the plane's vertex is at {vertex}, not at P {wanted_vertex}")
    axis_z = [rotation[row][2] for row in range(3)]  # local z in global axes: the third column
    axis_x = [rotation[row][0] for row in range(3)]
    wanted_normal = normal(plane["slope"])
    if any(abs(a - b) > DIRECTION_TOLERANCE for a, b in zip(axis_z, wanted_normal, strict=True)):
        raise RuntimeError(f"the plane's axis is {axis_z}, not the normal {wanted_normal}")
    if any(abs(a - b) > DIRECTION_TOLERANCE for a, b in zip(axis_x, (1.0, 0.0, 0.0), strict=True)):
        raise RuntimeError(f"the plane's x axis is {axis_x}, not x")

    after = chief_ray(run, hx, hy)
    if abs(after["X"]) > POSITION_TOLERANCE_MM or abs(after["Y"]) > POSITION_TOLERANCE_MM:
        raise RuntimeError(f"the chief ray meets the plane at ({after['X']}, {after['Y']}), not 0")
    # At P on the paraboloid the image's axes were the global ones, so the chief ray's direction
    # cosine along the plane's normal is that direction dotted with the normal.
    along_normal = before["M"] * wanted_normal[1] + before["N"] * wanted_normal[2]
    if abs(after["N"] - along_normal) > RAY_DIRECTION_TOLERANCE:
        raise RuntimeError(f"the chief ray's N on the plane is {after['N']}, not {along_normal}")
    return {
        "vertex_mm": vertex,
        "vertex_before_mm": vertex_before,
        "local_z_axis": axis_z,
        "chief_ray_on_paraboloid": {key: before[key] for key in ("X", "Y", "Z", "L", "M", "N")},
        "chief_ray_on_plane": {key: after[key] for key in ("X", "Y", "Z", "L", "M", "N")},
        "chief_ray_to_normal_deg": math.degrees(math.acos(min(1.0, abs(after["N"])))),
    }
