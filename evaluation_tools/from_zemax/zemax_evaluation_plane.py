"""Zemax evaluated at a plane inside the design, for ``make_zemax_reference.py`` (raycrafter #245).

RayCrafter's evaluation plane gives its spot, wavefront, Strehl ratio, MTF and field curvature at
a plane between elements, not at the image plane. A design's ``zemax_analyses.json`` asks for the
same in Zemax with an ``evaluation_plane`` entry::

    "evaluation_plane": {
      "z_mm": 146.397,            # RayCrafter's z of the plane (along the unfolded axis)
      "after_surface": 7,         # the Zemax surface the plane is behind ...
      "distance_mm": 46.18,       # ... and how far behind it (the same gap, in air)
      "afocal_image_space": false,   # the light is not collimated at the plane
      "truncated": true,          # the stop is in front of the plane: also cut the system there
      "whole_design": true        # keep the whole system, analyse at the plane's surface
    }

``from_raycrafter/evaluation_plane_placement.py`` works ``after_surface`` and ``distance_mm`` out
from the project and a test checks the settings against it. Both systems start the same way: a
dummy surface is inserted in the gap (``insert_plane_surface``), scripted, never by hand.

``as_exported_evaluation_plane``
    Every surface between the dummy one and the image is deleted and the dummy's thickness set to
    0, so that the image surface (made flat) is at the plane, and everything done for
    ``as_exported`` is done again (``cut_off_at``). The image surface itself is kept: OpticStudio
    always has one, so it is never asked to delete it. Only possible where the stop is in front
    of the plane: the stop is deleted otherwise.
``as_exported_evaluation_plane_whole_design``
    The whole system is kept, with the dummy surface in it, and the analyses are taken there:
    rays traced to the surface (``rays_at_image.csv``, so the same readers do), and the
    analyses whose ZOS-API settings have a ``Surface`` (``zemax_settings.plane_beam_analyses``).
    The stop behind the plane still sets the pupil, as in RayCrafter. Zemax's Spot Diagram, Ray
    Fan, Huygens PSF and the field operands have no ``Surface``, so for these the spot comes from
    the rays, and field curvature, distortion and the Huygens numbers are given by the first
    system alone.

ZOSPy is not imported here, so this can be tested anywhere.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_rays import trace_pupil
from evaluation_tools.from_zemax.zemax_settings import plane_beam_analyses
from evaluation_tools.from_zemax.zemax_windows import write_analyses

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

PLANE_COMMENT = "evaluation plane"
# What the editor shows as the material of a gap in air.
AIR = ("", "-", None)
POSITION_TOLERANCE_MM = 1e-6  # the dummy surface's place against the one asked for
REQUIRED = ("z_mm", "after_surface", "distance_mm")


def check_plan(plan: dict[str, Any]) -> None:
    """Stop if the ``evaluation_plane`` entry lacks something, or asks for nothing.

    Raises
    ------
    ValueError
        Naming what is wrong.
    """
    missing = [key for key in REQUIRED if key not in plan]
    if missing:
        raise ValueError(f"evaluation_plane lacks {', '.join(missing)}")
    if not plan["distance_mm"] > 0:
        raise ValueError(f"evaluation_plane: distance_mm is {plan['distance_mm']}, not above 0")
    if not (plan.get("truncated") or plan.get("whole_design")):
        raise ValueError("evaluation_plane asks for neither `truncated` nor `whole_design`")


def split_gap(gap_mm: float, distance_mm: float) -> tuple[float, float]:
    """The two thicknesses a gap becomes when a surface is put ``distance_mm`` into it.

    Raises
    ------
    ValueError
        If the surface would not be inside the gap.
    """
    if not 0 < distance_mm < gap_mm:
        raise ValueError(f"the plane is {distance_mm} mm into a gap of {gap_mm} mm: not inside it")
    return distance_mm, gap_mm - distance_mm


def global_z_mm(run: Run, surface: int) -> float:
    """The global z of a surface (the third of ``GetGlobalMatrix``'s position terms).

    Raises
    ------
    RuntimeError
        If Zemax says it could not work the matrix out.
    """
    matrix = list(run.oss.LDE.GetGlobalMatrix(surface))  # success, 9 rotation terms, x, y, z
    if not matrix[0]:
        raise RuntimeError(f"Zemax gives no global matrix for surface {surface}")
    return float(matrix[12])


def insert_plane_surface(run: Run, plan: dict[str, Any]) -> int:
    """Put a dummy surface ``plan["distance_mm"]`` behind ``plan["after_surface"]``, in its gap.

    The gap is split in two, so nothing else moves. Only a gap in air is handled: a design whose
    plane is in glass or water is for a later change.

    Returns
    -------
    int
        The new surface's number.

    Raises
    ------
    RuntimeError
        If the gap is not in air, or the new surface is not where it was asked to be.
    """
    check_plan(plan)
    lde = run.oss.LDE
    after = int(plan["after_surface"])
    previous = lde.GetSurfaceAt(after)
    if previous.Material not in AIR:
        raise RuntimeError(f"surface {after} is followed by {previous.Material}, not air")
    in_front, behind = split_gap(float(previous.Thickness), float(plan["distance_mm"]))
    placed_after = global_z_mm(run, after)
    next_z = global_z_mm(run, after + 1)
    new = lde.InsertNewSurfaceAt(after + 1)
    new.Comment = PLANE_COMMENT
    new.Thickness = behind
    lde.GetSurfaceAt(after).Thickness = in_front
    run.oss.update_status()
    found = global_z_mm(run, after + 1) - placed_after
    if abs(found - in_front) > POSITION_TOLERANCE_MM:
        raise RuntimeError(f"the plane is {found} mm behind surface {after}, not {in_front} mm")
    moved = global_z_mm(run, after + 2) - next_z
    if abs(moved) > POSITION_TOLERANCE_MM:
        raise RuntimeError(f"inserting the plane moved the surface behind it by {moved} mm")
    return after + 1


def set_afocal(run: Run, plan: dict[str, Any]) -> None:
    """Tick or clear Afocal Image Space as the plan says (cleared unless it says otherwise)."""
    wanted = bool(plan.get("afocal_image_space", False))
    run.oss.SystemData.Aperture.AFocalImageSpace = wanted
    if bool(run.oss.SystemData.Aperture.AFocalImageSpace) != wanted:
        raise RuntimeError(f"Afocal Image Space was not set to {wanted}")


def cut_off_at(run: Run, surface: int) -> int:
    """Make the image surface lie at ``surface``: every surface between the two is deleted, the
    thickness of ``surface`` set to 0, and the image made flat. The image surface is never asked
    to be deleted (OpticStudio always keeps one).

    Returns
    -------
    int
        The image surface's number (``surface + 1``).

    Raises
    ------
    RuntimeError
        If the stop is not in front of ``surface`` (cutting there would delete it), the image
        surface has an aperture (it would clip the beam at the plane), or the image is not where
        the plane is afterwards.
    """
    lde = run.oss.LDE
    if lde.StopSurface >= surface:
        raise RuntimeError(f"the stop (surface {lde.StopSurface}) is not in front of the plane")
    plane_z = global_z_mm(run, surface)
    between = lde.NumberOfSurfaces - 2 - surface  # surfaces after the plane, not the image
    if between > 0:
        removed = lde.RemoveSurfacesAt(surface + 1, between)
        if removed != between:
            raise RuntimeError(
                f"Zemax removed {removed} of the {between} surfaces behind the plane"
            )
    image_number = lde.NumberOfSurfaces - 1
    if image_number != surface + 1:
        raise RuntimeError(f"the image is surface {image_number}, not {surface + 1}")
    lde.GetSurfaceAt(surface).Thickness = 0.0
    image = lde.GetSurfaceAt(image_number)
    image.Radius = float("inf")
    aperture = str(image.ApertureData.CurrentType)
    if aperture != "None":
        raise RuntimeError(f"the image surface has an aperture ({aperture}): it would clip")
    run.oss.update_status()
    found = global_z_mm(run, image_number) - plane_z
    if abs(found) > POSITION_TOLERANCE_MM or abs(image.Radius) < 1e9:
        raise RuntimeError(f"the image is {found} mm from the plane, radius {image.Radius}")
    return image_number


def trace_plane_rays(
    run: Run,
    relative: str,
    surface: int,
    fields: list[tuple[int, tuple[float, float, float, float]]],
    unit: str,
) -> None:
    """Every field's pupil grid traced to ``surface``, written as ``relative`` with the columns
    of ``rays_at_image.csv`` (so ``zemax_reference.rays_by`` reads it)."""
    rows: list[dict[str, Any]] = []
    for number, (x, y, hx, hy) in fields:
        label = {"field": number, f"field_x_{unit}": x, f"field_y_{unit}": y}
        traced = trace_pupil(run, hx, hy, surface)
        rows += [{**label, **ray} for ray in traced]
    run.write_csv(relative, rows)


def plane_field_analyses(run: Run, name: str, surface: int, fields: list[tuple[int, str]]) -> None:
    """The Surface-setting analyses of every field, each in its own folder as for ``do_fields``.

    Parameters
    ----------
    fields : list of tuple
        ``(the file's field number, the folder name of that field)``.
    """
    for number, folder in fields:
        write_analyses(
            run,
            f"{name}/{folder}",
            plane_beam_analyses(run.settings["sampling"], number, surface),
        )
