"""What fold mirrors change in the comparison with Zemax.

RayCrafter keeps a folded design straight: z is the distance along the light, and a mirror
changes nothing but where that path goes in space. Zemax's file holds coordinate breaks and
mirror surfaces, and after an odd number of mirrors its z points against the light, so that
thicknesses, radii, focus shifts and ray slopes there have the other sign. This module takes
Zemax's surfaces back to a straight path, and compares the mirrors themselves.

A curved mirror (raycrafter #373, #380) is a ``fold_mirror`` element too, with ``radius_mm``
(positive for a concave mirror) and ``conic``. Unlike a flat fold it is an optical surface:
Zemax holds it as one standard surface with the glass ``MIRROR`` (radius ``-radius_mm`` as the
light along +z meets it, no coordinate breaks), and so it is compared in the prescription as
well as among the mirrors.

An off-axis parabola (raycrafter #376) is written by RayCrafter's export
(``raycrafter.core.zmx_off_axis_mirror``) as a break to the parent's vertex, the paraboloid with
a decentred clear aperture, and a break onto the reflected path at P, the point where the path
meets the mirror. Its thicknesses are not distances along the path: the surface in front reaches
to the parent's vertex plane, and the mirror's own goes back to P's plane. The path's distances
are taken from Zemax's own geometry instead, P being the global origin of the second break
(``global_vertex_mm``, from ``surfaces.csv``: ``with_global_vertices``). A stop the export
writes on a flat surface at P is not an element either.

A beam splitter cube that turns the light (raycrafter #592) is one element of the project and, in
the file, its block of glass with its diagonal inside: a flat mirror between two breaks, half the
cube behind its entry face. The straight path sees the block; the diagonal is compared among the
mirrors (``project_mirrors``).
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
from raycrafter import Bench
from raycrafter.core import mirror_outline, scene
from raycrafter.core.zmx_import_surfaces import SOURCE_PLANE_MARKER

from evaluation_tools import plot_style  # noqa: F401 - the site's lettering on every figure
from evaluation_tools.designs import load_json
from evaluation_tools.differences import largest
from evaluation_tools.from_raycrafter.export_record import fingerprint

MIRROR_TYPE = "fold_mirror"  # of an element in a project file
CUBE_TYPE = "beam_splitter_cube"
PLATE_TYPE = "polarisation_plate"  # a wave plate or a polariser
BLACK_BOX = "Black Box Lens"  # of a surface in Zemax's system.json
LAYOUTS_FOLDER = "Zemax_layouts"
# The comments of an off-axis parabola's two breaks in RayCrafter's export (see the module text).
OAP_TO_VERTEX = "to the parent's vertex"
OAP_ONTO_PATH = "onto the path"
MISSING_LAYOUTS = "no Zemax_layouts/layouts.json"


def project_mirrors(project: dict) -> list[dict]:
    """The mirrors of a project file in the order of the light: flat and curved ones, and the
    diagonal of each beam splitter cube that turns the light on the pass it stands for (a cube
    met twice is two elements)."""
    mirrors = []
    for element in project["elements"]:
        if element["type"] == MIRROR_TYPE:
            mirrors.append(element)
        elif element["type"] == CUBE_TYPE and element["turns"]:
            mirrors.append(cube_diagonal(element))
    return mirrors


def cube_diagonal(cube: dict) -> dict:
    """A beam splitter cube's diagonal as a fold mirror of a project file: through the middle of
    the cube at 45 degrees, as wide as the cube and the square root of 2 times as long, along its
    tilt."""
    size_mm = cube["size_mm"]
    return {
        "type": MIRROR_TYPE,
        "front_z_mm": cube["front_z_mm"] + 0.5 * size_mm,
        "turn_deg": cube["turn_deg"],
        "shape": "rectangle",
        "width_mm": size_mm,
        "length_mm": math.sqrt(2.0) * size_mm,
    }


def is_curved_mirror(element: dict) -> bool:
    """Whether an element is a curved mirror: a ``fold_mirror`` with a radius."""
    return element.get("type") == MIRROR_TYPE and element.get("radius_mm") is not None


def is_flat_mirror(element: dict) -> bool:
    """Whether an element is a flat fold mirror, which changes no distance along the path."""
    return element.get("type") == MIRROR_TYPE and element.get("radius_mm") is None


def without_flat_mirrors(project: dict) -> dict:
    """The project with its flat mirrors taken out: the straight system. Curved mirrors stay,
    as they are surfaces of it."""
    elements = [element for element in project["elements"] if not is_flat_mirror(element)]
    return {**project, "elements": elements}


def parity(system: dict) -> int:
    """+1 if Zemax's z at the image points along the light, -1 after an odd number of mirrors."""
    mirrors = sum(surface["material"] == "MIRROR" for surface in system["surfaces"])
    return -1 if mirrors % 2 else 1


def with_global_vertices(system: dict, folder: Path) -> dict:
    """``system`` with each surface's global vertex (mm) as ``global_vertex_mm``, from the
    ``surfaces.csv`` of the first field in ``folder`` (the same for every field). Unchanged if
    there is no such file."""
    path = folder / "surfaces.csv"
    if not path.exists():
        return system
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    first_field = rows[0]["field"]
    vertices = {
        int(float(row["surface"])): [float(row[f"global_{axis}_mm"]) for axis in "xyz"]
        for row in rows
        if row["field"] == first_field
    }
    surfaces = [
        {**surface, "global_vertex_mm": vertices.get(surface["surface"])}
        for surface in system["surfaces"]
    ]
    return {**system, "surfaces": surfaces}


def is_oap_break(surface: dict, comment: str) -> bool:
    """Whether a surface is one of the two breaks of an exported off-axis parabola."""
    return surface["type"] == "Coordinate Break" and surface.get("comment") == comment


def is_oap_stop(surfaces: list[dict], number: int) -> bool:
    """Whether ``surfaces[number]`` is the flat stop the export writes at an off-axis
    parabola's P, in front of its first break."""
    surface = surfaces[number]
    return (
        number + 1 < len(surfaces)
        and is_oap_break(surfaces[number + 1], OAP_TO_VERTEX)
        and bool(surface.get("is_stop"))
        and surface["radius_mm"] is None
        and not surface["material"]
    )


def oap_point_mm(surfaces: list[dict], number: int) -> list[float]:
    """P of the off-axis parabola whose first break is ``surfaces[number]``: the global origin
    of its break onto the path, two surfaces on (Zemax's own geometry)."""
    if number + 2 >= len(surfaces) or not is_oap_break(surfaces[number + 2], OAP_ONTO_PATH):
        raise ValueError(
            f"surface {surfaces[number]['surface']}: an off-axis parabola's break with no "
            "mirror and break onto the path behind it"
        )
    point = surfaces[number + 2].get("global_vertex_mm")
    if point is None:
        raise ValueError("an off-axis parabola needs Zemax's global vertices (surfaces.csv)")
    return point


def is_spider_of_body(surface: dict, surfaces: list[dict]) -> bool:
    """Whether a surface holds the vanes (Zemax's ``Spider`` aperture) of the obstruction just in
    front of it, at no distance: the export writes an obstruction with a body and vanes as two
    surfaces (raycrafter #393), which are one element of the project."""
    return (
        surface.get("aperture_type") == "Spider"
        and bool(surfaces)
        and surfaces[-1].get("aperture_type") == "CircularObscuration"
        and surfaces[-1]["thickness_mm"] == 0.0
    )


def is_open_aperture(element: dict) -> bool:
    """Whether an element is an aperture with no opening size, round or rectangular: it stops no
    light."""
    return (
        element.get("type") == "aperture"
        and element.get("diameter_mm") is None
        and element.get("rectangle_mm") is None
    )


def first_element(project: dict) -> dict | None:
    """The project's first element that is a surface of the file: neither a flat mirror nor an
    open aperture (one with no diameter, which the export leaves out of the file). A curved
    mirror is one. None if there is no such element."""
    return next(
        (
            element
            for element in project["elements"]
            if not is_flat_mirror(element) and not is_open_aperture(element)
        ),
        None,
    )


def in_source_medium(in_glass: bool, project: dict) -> bool:
    """Whether a surface with (or without) a glass behind it can be in the project's source
    medium: in glass exactly when that medium is not air (raycrafter #489). Zemax names a model
    glass by its numbers ("1.33,55.9"), never the project's name, so only whether there is a
    glass is checked."""
    in_air = (project.get("source_medium") or "air").lower() == "air"
    return in_glass != in_air


def is_source_stop(surface: dict, project: dict) -> bool:
    """Whether Zemax's first surface only marks where the beam starts: a flat stop in the source
    medium (air unless the project names one, raycrafter #489) as far in front of the first
    element as the project's source is. An obstruction is an element (raycrafter #374): the
    stop is never on it. In front of a first aperture, or on it at gap 0 (a cage cube's entry
    face on the source plane, raycrafter #549), it is a surface with no aperture of its own."""
    first = first_element(project)
    if "source_z_mm" not in project or first is None:
        return False
    gap_mm = first["front_z_mm"] - project["source_z_mm"]
    # The stop at a source in front of an aperture (rectangular_aperture_and_block, raycrafter #23)
    # or on one (a cage cube's entry face, at gap 0, #549) is a surface of its own with no
    # aperture: the aperture is the next surface.
    before_aperture = first["type"] == "aperture" and surface.get("aperture_type", "None") == "None"
    return (
        surface["is_stop"]
        and surface["radius_mm"] is None
        and in_source_medium(bool(surface["material"]), project)
        and (
            first["type"] in ("lens", "paraxial", "obstruction", "window", PLATE_TYPE, CUBE_TYPE)
            or is_curved_mirror(first)
            or before_aperture
        )
        and abs(surface["thickness_mm"] - gap_mm) < 1e-6
    )


def without_stop_behind_front_surfaces(between: list[dict], project: dict) -> list[dict]:
    """Zemax's surfaces with the stop the export puts at the source plane, behind the apertures
    and obstructions in front of it (raycrafter #553, #561), taken out; ``between`` as it is if
    there is none.

    That stop is a flat surface in the source medium, its thickness the gap from the source plane
    to the next element. It is no element of the design: the gap of the surface in front of it,
    to the source plane, and its own make the project's gap from that surface to the next.
    """
    if "source_z_mm" not in project:
        return between
    source_z = project["source_z_mm"]
    elements = project["elements"]
    in_front = 0
    while (
        in_front < len(elements)
        and elements[in_front]["type"] in ("aperture", "obstruction")
        and elements[in_front]["front_z_mm"] <= source_z + 1e-9
    ):
        in_front += 1
    if not 0 < in_front < min(len(elements), len(between)):
        return between
    stop, behind = between[in_front], elements[in_front]
    is_that_stop = (
        stop["is_stop"]
        and stop["radius_mm"] is None
        and stop.get("aperture_type", "None") == "None"  # the export's stop has no aperture
        and in_source_medium(bool(stop["material"]), project)
        and abs(stop["thickness_mm"] - (behind["front_z_mm"] - source_z)) < 1e-6
    )
    if not is_that_stop:
        return between
    joined = {**between[in_front - 1]}
    joined["thickness_mm"] = joined["thickness_mm"] + stop["thickness_mm"]
    return [*between[: in_front - 1], joined, *between[in_front + 1 :]]


def is_marked_source_plane(surface: dict, project: dict) -> bool:
    """Whether Zemax's first surface is the source plane the export marks (raycrafter #548, #555).

    Beams that fill a stop behind the source get a flat surface at the source plane, in the
    source medium, whose comment holds RayCrafter's ``SOURCE_PLANE_MARKER``; its thickness leads
    to the first element. It is not an element of the design.
    """
    first = first_element(project)
    if "source_z_mm" not in project or first is None:
        return False
    gap_mm = first["front_z_mm"] - project["source_z_mm"]
    return (
        SOURCE_PLANE_MARKER in (surface.get("comment") or "")
        and not surface["is_stop"]
        and surface["radius_mm"] is None
        and in_source_medium(bool(surface["material"]), project)
        and abs(surface["thickness_mm"] - gap_mm) < 1e-6
    )


def virtual_stop_pivot_z(surface: dict, project: dict) -> float | None:
    """Where (the project's z, mm) Zemax's first surface puts a virtual stop, or None.

    The export writes one where every beam pivots, when that is not the source plane
    (raycrafter #433): a flat stop in the source medium whose thickness leads back to the
    source plane. The surface behind it is the source plane, a flat surface with no glass.
    """
    pivots = {field.get("pivot_z_mm") for field in project.get("fields", [])}
    if "source_z_mm" not in project or len(pivots) != 1 or None in pivots:
        return None
    pivot_z = pivots.pop()
    if abs(pivot_z - project["source_z_mm"]) < 1e-6:
        return None  # beams pivoting at the source plane need no virtual stop
    if (
        surface["is_stop"]
        and surface["radius_mm"] is None
        and in_source_medium(bool(surface["material"]), project)
        and abs(surface["thickness_mm"] - (project["source_z_mm"] - pivot_z)) < 1e-6
    ):
        return pivot_z
    return None


def straight_path(system: dict, project: dict) -> tuple[list[dict], list[dict], float | None]:
    """Zemax's surfaces along a straight path.

    Parameters
    ----------
    system : dict
        A ``system.json``.
    project : dict
        The ``.raycrafter`` project. If its first element is a flat mirror, the file has a flat
        dummy surface in front of it; a stop at the source is a surface of its own too, and so
        are a marked source plane, and a virtual stop and the source plane behind it. None is
        an element of the design.

    Returns
    -------
    surfaces : list of dict
        Neither object, image, coordinate breaks, flat mirrors nor dummy; radii and thicknesses
        with the sign they have along the light, and ``z_mm``, the distance along the path. A
        curved mirror is among them (``material`` ``MIRROR``), with its radius as the light
        meets it, as RayCrafter's straight system has it (``-radius_mm``).
    mirrors : list of dict
        Each mirror's ``surface`` number and ``z_mm``, flat and curved.
    image_radius_mm : float or None
        The image surface's radius along the light; None if flat.
    """
    surfaces: list[dict] = []
    mirrors: list[dict] = []
    sign, z = 1, 0.0
    dummy = bool(project["elements"]) and is_flat_mirror(project["elements"][0])
    between = system["surfaces"][1:-1]
    if virtual_stop_pivot_z(between[0], project) is not None:
        # The stop's path back to the source plane is not a gap of the design. Behind a flat
        # mirror the source plane is the dummy in front of it; else the plane is the source's.
        between = between[1:]
        if not dummy:
            z, between = between[0]["thickness_mm"], between[1:]
    elif is_source_stop(between[0], project) or is_marked_source_plane(between[0], project):
        z, between = between[0]["thickness_mm"], between[1:]
    else:
        between = without_stop_behind_front_surfaces(between, project)
    for number, surface in enumerate(between):
        # Zemax does not give a black box's own thickness (None); the plane in front of a box
        # has a negative gap in the vendor's files (its back aperture is inside the barrel), which
        # is not a sign from a mirror.
        in_front_of_box = number + 1 < len(between) and between[number + 1]["type"] == BLACK_BOX
        raw = surface["thickness_mm"]
        # Along the light, with the sign Zemax's z has behind the surface (reversed by a
        # mirror): a break that steps back (a scanner's pivot, which the export reaches and
        # leaves again, raycrafter zmx_scanner) takes its distance off again.
        along = -sign if surface["material"] == "MIRROR" else sign
        thickness = 0.0 if raw is None else raw if in_front_of_box else along * raw
        in_front_of_oap = number + 1 < len(between) and is_oap_break(
            between[number + 1], OAP_TO_VERTEX
        )
        if in_front_of_oap:
            # The written gap reaches the parent's vertex plane; the path's ends at P.
            point = oap_point_mm(between, number + 1)
            thickness = math.dist(point, surface["global_vertex_mm"])
        if is_oap_stop(between, number):
            pass  # not an element: its gap (to P) is counted in z
        elif surface["material"] == "MIRROR" and surface["radius_mm"] is not None:
            # A curved mirror: a surface met with the sign in front of it; the light goes back.
            mirrors.append({"surface": surface["surface"], "z_mm": z})
            off_axis = number > 0 and is_oap_break(between[number - 1], OAP_TO_VERTEX)
            # The breaks of an off-axis parabola turn its axes onto the parent's, or the
            # parent's reversed (a collimating one behind an odd number of mirrors, raycrafter
            # #367, so that Zemax meets it on its face): its written radius's sign says only
            # which. It is concave, as the light along +z meets it: negative.
            radius = -abs(surface["radius_mm"]) if off_axis else sign * surface["radius_mm"]
            row = {**surface, "radius_mm": radius, "thickness_mm": thickness, "z_mm": z}
            if off_axis:
                # An off-axis parabola: its own thickness goes back to P's plane, no path; the
                # break onto the path behind it holds the gap on. Its semi-diameter is the
                # parent's (Zemax's DIAM); the part is its decentred clear aperture.
                row["thickness_mm"] = 0.0
                row["semi_diameter_mm"] = surface.get("aperture_max_radius_mm")
                thickness = 0.0
            surfaces.append(row)
            sign, dummy = -sign, False
        elif surface["material"] == "MIRROR":
            mirrors.append({"surface": surface["surface"], "z_mm": z})
            if surfaces:  # the exporter may put the gap to the next surface on the mirror
                surfaces[-1]["thickness_mm"] += thickness
            sign, dummy = -sign, False
        elif is_spider_of_body(surface, surfaces):
            surfaces[-1]["thickness_mm"] += thickness  # the obstruction's vanes: one element
        elif surface["type"] != "Coordinate Break" and not dummy:
            radius, x_radius = surface["radius_mm"], surface.get("x_radius_mm")
            surfaces.append(
                {
                    **surface,
                    "radius_mm": None if radius is None else sign * radius,
                    "x_radius_mm": None if x_radius is None else sign * x_radius,
                    "thickness_mm": None if raw is None else thickness,
                    "z_mm": z,
                }
            )
        elif surfaces:  # a break: its distance belongs to the surface in front
            surfaces[-1]["thickness_mm"] += thickness
        z += thickness
    image = system["surfaces"][-1]["radius_mm"]
    return surfaces, mirrors, None if image is None else sign * image


def half_sizes_mm(mirror: dict) -> tuple[float, float]:
    """The half widths (x, y) a project's mirror should have in Zemax: across its tilt and
    along it, swapped where the light turns sideways (a tilt about y)."""
    if mirror["shape"] in ("rectangle", "ellipse_free"):  # a CRS scanner's oval: its own sizes
        across, along = mirror["width_mm"] / 2, mirror["length_mm"] / 2
    elif mirror["shape"] == "polygon":
        # A catalogue scanner's plate: the export writes the rectangle that holds it (raycrafter
        # 53fcdc8), as far as it reaches from the axis point each way.
        across, along = mirror_outline.half_extents_mm(mirror["outline_mm"])
    elif mirror["shape"] == "round":
        across = along = mirror["diameter_mm"] / 2
    else:  # RayCrafter's ellipse is sqrt(2) times longer along the tilt, at any incidence
        across = mirror["diameter_mm"] / 2
        along = across * math.sqrt(2)
    sideways = round(mirror["turn_deg"]) % 180 == 0
    return (along, across) if sideways else (across, along)


def first_surface_z_mm(surfaces: list[dict]) -> float:
    """The distance along the path (mm) from which the mirrors' places are measured: that of
    RayCrafter's first element.

    Normally Zemax's first surface of ``straight_path``. When a vendor's black box is the first
    element, the export writes the plane of the box's back aperture in front of it as a surface
    of its own (a flat placeholder, 37.8 mm in front of the SL50-2P2, between the scanner's two
    mirrors). That plane is no element of the design: RayCrafter's black box starts at the box
    surface behind it, so the distances are measured from there.
    """
    if len(surfaces) > 1 and surfaces[0]["type"] != BLACK_BOX and surfaces[1]["type"] == BLACK_BOX:
        return surfaces[1]["z_mm"]
    return surfaces[0]["z_mm"]


def compare_mirrors(
    project: dict, system: dict, layouts: dict | None, layouts_note: str = ""
) -> dict[str, Any]:
    """Where the mirrors are along the path, and the outline Zemax holds for each.

    Distances are from the first surface (a lens, or a curved mirror). ``layouts`` is ``Zemax_layouts/layouts.json``
    (use ``zemax_layouts``, which returns None for a missing or stale file), which holds the half
    widths of each aperture. What cannot be compared is recorded, never dropped, so that the page
    shows it:

    - ``outline_not_compared``: why no outline was compared at all (no usable file, no
      ``mirrors`` list in it); ``layouts_note`` says why the file is unusable.
    - ``outline_no_aperture``: surface numbers of mirrors for which Zemax holds no half widths
      (neither a rectangular nor a circular aperture): a failure, as every mirror of a project has
      an edge. Zemax's semi-diameter is not a stand-in:
      it is a circle around the clear area, whatever the shape of the mirror.
    - ``outline_missing_surfaces``: mirror surfaces that are not in the layouts file (the surface
      numbering has changed): a failure.
    """
    ours = project_mirrors(project)
    surfaces, theirs, _ = straight_path(system, project)
    if len(ours) != len(theirs):
        raise ValueError(f"{len(ours)} mirrors in the project and {len(theirs)} in Zemax")
    first = first_element(project)
    if first is None or not surfaces:
        raise ValueError("no surface but flat mirrors: nothing to measure their places from")
    reference_z_mm = first_surface_z_mm(surfaces)
    positions = [
        abs((mine["front_z_mm"] - first["front_z_mm"]) - (their["z_mm"] - reference_z_mm))
        for mine, their in zip(ours, theirs)
    ]
    result: dict[str, Any] = {"count": len(ours), "position_worst_difference_mm": max(positions)}
    if layouts is None:
        result["outline_not_compared"] = layouts_note or MISSING_LAYOUTS
        return result
    if "mirrors" not in layouts:
        result["outline_not_compared"] = "Zemax_layouts/layouts.json has no mirror apertures"
        return result
    held = {mirror["surface"]: mirror for mirror in layouts["mirrors"]}
    differences = []
    result["outline_no_aperture"] = []
    result["outline_missing_surfaces"] = []
    for mine, their in zip(ours, theirs):
        aperture = held.get(their["surface"])
        if aperture is None:
            result["outline_missing_surfaces"].append(their["surface"])
            continue
        expected = half_sizes_mm(mine)
        if "XHalfWidth" in aperture and "YHalfWidth" in aperture:
            found = (aperture["XHalfWidth"], aperture["YHalfWidth"])
        elif "MaximumRadius" in aperture:
            found = (aperture["MaximumRadius"],) * 2
        else:
            result["outline_no_aperture"].append(their["surface"])
            continue
        differences += [abs(a - b) for a, b in zip(expected, found)]
    if differences:
        result["outline_worst_difference_mm"] = largest(differences)
    return result


def layouts_problem(design_dir: Path) -> str:
    """Why ``Zemax_layouts/`` of a design cannot be used; empty if it is of the present export.

    Missing, or made from another ``.zmx``: a stale picture must never be shown as current.
    """
    path = design_dir / LAYOUTS_FOLDER / "layouts.json"
    if not path.exists():
        return MISSING_LAYOUTS
    layouts = load_json(path)
    zmx = design_dir / layouts.get("zmx", "")
    if not zmx.is_file():
        return f"Zemax_layouts is of {layouts.get('zmx')}, which is not in the design"
    if layouts.get("zmx_sha256") != fingerprint(zmx):
        return "Zemax_layouts is of another export than the present .zmx"
    return ""


def zemax_layouts(design_dir: Path) -> dict | None:
    """``Zemax_layouts/layouts.json`` of a design; None if missing or not of the present export
    (see ``layouts_problem``)."""
    if layouts_problem(design_dir):
        return None
    return load_json(design_dir / LAYOUTS_FOLDER / "layouts.json")


def layout_views(bench: Bench) -> Any:
    """The design in space, from RayCrafter's own 3D scene, seen from the three directions of
    Zemax's pictures."""
    built = scene.build_scene(bench.state())
    figure, axes = plt.subplots(1, 3, figsize=(12, 4))
    views = (
        ("side (z right, y up)", 2, 1, False),
        ("end (x left, y up)", 0, 1, True),
        ("top (y right, z down)", 1, 2, False),
    )
    for axis, (title, across, up, mirrored) in zip(axes, views):
        for item in built.objects:
            if item.kind == "plane":
                continue
            for line in item.lines:
                axis.plot(line[:, across], line[:, up], color=item.colour, linewidth=0.8)
        axis.set_title(title, fontsize=10)
        axis.set_aspect("equal", adjustable="datalim")
        if mirrored:
            axis.invert_xaxis()
        if up == 2:
            axis.invert_yaxis()
    figure.tight_layout()
    return figure
