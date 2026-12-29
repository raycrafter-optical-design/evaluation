"""Compare RayCrafter with Zemax on designs made in RayCrafter.

Usage::

    uv run python -m evaluation_tools.from_raycrafter.compare_zemax            # every design
    uv run python -m evaluation_tools.from_raycrafter.compare_zemax <name> ...

RayCrafter opens the ``.raycrafter`` project itself; Zemax's numbers are of the ``.zmx`` exported
from it. So a difference may be in the export, in a calculation, or in what a quantity means.
RayCrafter does all its own calculating (``raycrafter.Bench``) and draws its own plots
(``Bench.plot``, what its window shows); here Zemax's points are only drawn over them.

Writes ``raycrafter_analysis/zemax_comparison.json``, ``figs/*.png`` and ``README.md``. Verdicts and
tolerances are in ``pages/raycrafter_page.py``. Something RayCrafter declines to give is recorded
with its own reason.
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from raycrafter import Bench
from raycrafter.core import cage_cubes, project_file
from raycrafter.core.fields import chief_ray_angle_deg
from raycrafter.core.image_surface import image_normal, image_shape
from raycrafter.core.optic_builder import build_optic

from evaluation_tools.designs import load_json
from evaluation_tools.differences import largest, largest_size, worst_absolute
from evaluation_tools.from_raycrafter import (
    black_box_export,
    folds,
    opd_probe,
    saved_shapes,
    scanned_pupil,
    tissue_cones,
)
from evaluation_tools.from_raycrafter.blocked_rays import (
    coarse_pattern,
    place_survivors,
    through,
)
from evaluation_tools.from_raycrafter.export_record import (
    RECORD_FILE,
    design_folders_made_in_raycrafter,
    record_problems,
    zemax_output_is_stale,
)
from evaluation_tools.from_raycrafter.footprint_comparison import (
    compare_footprints,
    footprint_entries,
    footprint_figures,
)
from evaluation_tools.from_raycrafter.geometric_mtf import (
    geometric_mtf_entry,
    instead_of_diffraction,
    is_geometric,
)
from evaluation_tools.from_raycrafter.grazing_rays import left_out_as_grazing
from evaluation_tools.from_raycrafter.image_rays import (
    MAX_PLACING,
    drawn_rays,
    pair_ray_differences,
    through_focus_against_curve,
)
from evaluation_tools.from_raycrafter.mtf_cutoff import (
    ENDS_EARLY,
    cutoff_is_readable,
    stops_on_a_null,
    zemax_cutoff_per_mm,
)
from evaluation_tools.from_raycrafter.overlays import (
    field_curvature_overlay,
    per_mm,
    widen_to_include,
)
from evaluation_tools.from_raycrafter.plate_tilt_comparison import compare_plate_tilt
from evaluation_tools.from_raycrafter.scan_configurations import (
    compare_configurations,
    put_scanners_at_rest,
    scanning_fields_at_rest,
)
from evaluation_tools.from_raycrafter.seidel_comparison import compare_seidel
from evaluation_tools.from_raycrafter.seidel_ideal_comparison import compare_seidel_ideal
from evaluation_tools.from_raycrafter.spider_comparison import compare_spider
from evaluation_tools.from_raycrafter.spot_convergence import (
    declined,
    divergence_at_pupil_points,
    fine_rms_spot,
    is_not_yet_refusal,
    ray_fan_at_pupil_points,
    rms_angle_urad,
    rms_projected_angle_urad,
    rms_spot_at_pupil_points,
)
from evaluation_tools.from_raycrafter.strehl_evidence import (
    converged_evidence,
    equal_amplitude_rays,
    strehl_bound_of,
    strehl_on_zemax_grid,
)
from evaluation_tools.from_raycrafter.sweep_side import object_points_swept_to
from evaluation_tools.from_raycrafter.tolerancing_builds import compare_builds
from evaluation_tools.from_raycrafter.tolerancing_designs import compare_tolerancing
from evaluation_tools.from_raycrafter.tolerancing_sensitivity import compare_sensitivity
from evaluation_tools.from_raycrafter.wavefront_map_nodes import stopped_field_wavefront
from evaluation_tools.from_raycrafter.zemax_refusal import refused_by_zemax, refused_results
from evaluation_tools.from_raycrafter.zernike_comparison import compare_zernike
from evaluation_tools.from_raycrafter.zmx_round_trip import compare_zmx_round_trip
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.compare_optiland import area_weighted_rms, hexapolar_weights
from evaluation_tools.from_zemax.exact_mtf_comparison import (
    against_exact,
    exact_curves,
    one_wavelength,
)
from evaluation_tools.from_zemax.extra_fields import read_extra_fields
from evaluation_tools.from_zemax.huygens_trust import (
    huygens_mtf_unexplained_reason,
    huygens_mtf_untrusted_reason,
)
from evaluation_tools.from_zemax.mtf_at_zemax_frequencies import (
    COMPARED_AT,
    ZEMAX_FREQUENCIES,
    MtfAt,
    at_zemax_frequencies,
    carried_on,
    curve_ends_early,
)
from evaluation_tools.from_zemax.pupil_share import pupil_share
from evaluation_tools.from_zemax.zemax_settings import FIELD_UNITS, angle_label
from evaluation_tools.grid_distortion_plot import grid_distortion_comparison_figure
from evaluation_tools.image_simulation_figure import FOLDER as IMAGE_SIMULATION_FOLDER
from evaluation_tools.image_simulation_figure import image_simulation_figure
from evaluation_tools.mtf_plot import plot_zemax_mtf
from evaluation_tools.plot_style import (
    RAYCRAFTER_COLOUR,
    RAYCRAFTER_SPOT_MARKS,
    ZEMAX_MARKS,
    ZEMAX_SPOT_MARKS,
)
from evaluation_tools.ray_diagram import ray_diagram
from evaluation_tools.raycrafter_label import branch_text
from evaluation_tools.refraction import direction_before, sphere_normals
from evaluation_tools.replaced_runs import remove_if_in_git, replaced_runs
from evaluation_tools.strehl_plot import strehl_spread_figure
from evaluation_tools.versions import versions
from evaluation_tools.zemax_spread import mtf_two_methods

SYSTEM = "as_exported"
OUTPUT = "raycrafter_analysis"
COMPARISON = "zemax_comparison.json"
# Which script writes a design's predictions_check.json, where it is not ``instrument_check.py``
PREDICTIONS_WRITTEN_BY = {
    "diesel2p": "scan_positions_check.py",
    "two_LSM54_850_back_to_back": "scan_lens_pair_check.py",
}
ZEMAX = ZEMAX_MARKS
ZEMAX_SECOND = {**ZEMAX, "marker": "s"}


# ------------------------------------------------------------------------ helpers ---
def worst(ours: Any, theirs: Any) -> float:
    """Largest absolute difference; NaN where RayCrafter has no number and Zemax has one."""
    return worst_absolute(ours, theirs)


def plain(value: Any) -> float | None:
    """A number for JSON; None where there is none."""
    return None if value is None or not np.isfinite(value) else float(value)


def stops_rays_at(spot: Any, traced: dict[str, np.ndarray], pattern_size: int) -> bool:
    """Whether an aperture stops any ray of a field, in either program."""
    return bool((~through(traced)).any() or spot.pattern_rays_through != pattern_size)


def rays_on_image(
    rays: dict[str, np.ndarray], afocal: bool = True
) -> tuple[np.ndarray, np.ndarray]:
    """Where Zemax's rays meet the image surface (mm).

    With Afocal Image Space ticked, Zemax's ray trace ends on the exit pupil instead (``Z`` is
    then its distance from the image surface, not 0), so the rays are carried on from there.
    Otherwise they end on the image, and ``Z`` is the sag of a curved one.
    """
    if not afocal:
        return rays["X"], rays["Y"]
    to_image = -rays["Z"] / rays["N"]
    return rays["X"] + to_image * rays["L"], rays["Y"] + to_image * rays["M"]


def radius_of(rays: dict[str, np.ndarray]) -> np.ndarray:
    """The pupil radius of each ray off the pupil's centre."""
    radius = np.hypot(rays["px"], rays["py"])
    return radius[radius > 0]


# -------------------------------------------------------------- the prescription ---
def element_faces(element: dict) -> list[dict[str, Any]]:
    """The faces of an element that the project does not list surface by surface.

    A window is a flat plate: its front, its ``thickness_mm`` of ``material``, and its back. So is
    a wave plate or polariser (raycrafter #592), whose polarisation Zemax's file leaves out. A beam
    splitter cube is one as long as it is wide, whether it turns the light or not (raycrafter
    #592): its diagonal is compared among the mirrors (``folds.project_mirrors``).
    A curved mirror is its face as the light meets it: radius ``-radius_mm`` (Zemax's and
    Optiland's sign for light along +z; the project's ``radius_mm`` is positive when concave)
    and its conic. Anything else (an aperture, an ideal lens) is one flat surface.
    """
    if folds.is_curved_mirror(element):
        return [
            {
                "radius_mm": -element["radius_mm"],
                "thickness_after_mm": 0.0,
                "material_after": "air",
                "conic": element.get("conic", 0.0),
            }
        ]
    if element["type"] in ("window", folds.PLATE_TYPE, folds.CUBE_TYPE):
        length = "size_mm" if element["type"] == folds.CUBE_TYPE else "thickness_mm"
        return [
            {
                "radius_mm": None,
                "thickness_after_mm": element[length],
                "material_after": element["material"],
                "conic": 0.0,
            },
            {"radius_mm": None, "thickness_after_mm": 0.0, "material_after": "air", "conic": 0.0},
        ]
    return [{"radius_mm": None, "thickness_after_mm": 0.0, "material_after": "air", "conic": 0.0}]


def with_square_faces(element: dict) -> dict:
    """A beam splitter cube with the ``rectangle_mm`` of its faces, as a square window has it;
    any other element as it is."""
    if element.get("type") != folds.CUBE_TYPE:
        return element
    return {**element, "rectangle_mm": [element["size_mm"], element["size_mm"]]}


def is_black_box(element: dict) -> bool:
    """Whether a project's element is a vendor's black box (RayCrafter's "Whitebox" part)."""
    return element.get("type") == "black_box"


def entry_z_mm(element: dict) -> float:
    """z of the plane where light enters an element: its front, or for a black box the first of the
    vendor's planes (``black_box_export``; for a box turned round, the box itself). For a tilted
    plate, where its front face crosses the axis (``tilted_plate_overhang_mm``)."""
    if is_black_box(element):
        return black_box_planes(element).input_z_mm
    return element["front_z_mm"] - tilted_plate_overhang_mm(element)


def black_box_planes(element: dict) -> black_box_export.Planes:
    """Where the vendor's file has its three surfaces for a black box of the project."""
    flipped = bool(element.get("flipped"))
    return black_box_export.planes_at(element["part_number"], element["front_z_mm"], flipped)


def tilted_plate_overhang_mm(element: dict) -> float:
    """How much further from a tilted plate's centre its faces cross the axis than when straight:
    (t / 2)(1 / cos i - 1); 0 for anything not tilted (raycrafter #425).

    RayCrafter turns a plate about its centre, and its project file keeps the straight plate's
    front. The export's coordinate breaks put Zemax's gaps to and from where the turned faces
    cross the axis, so the gap in front of the plate and the one behind it are each this much
    shorter in Zemax, for the same plate in the same place.
    """
    tilt_deg = max(abs(element.get("tilt_x_deg") or 0.0), abs(element.get("tilt_y_deg") or 0.0))
    if tilt_deg == 0.0:
        return 0.0
    # A window holds its thickness; a lens that is a flat plate holds its faces.
    thickness_mm = element.get("thickness_mm")
    if thickness_mm is None:
        faces = element.get("surfaces") or element_faces(element)
        thickness_mm = sum(face["thickness_after_mm"] for face in faces[:-1])
    return 0.5 * thickness_mm * (1.0 / math.cos(math.radians(tilt_deg)) - 1.0)


def black_box_rows(element: dict, next_z_mm: float) -> list[dict[str, Any]]:
    """The three surfaces Zemax has for a black box, as the vendor's file does: the plane the
    rays enter (a negative gap to the box's own surface if that is in front of the plane; none for a
    box turned round), the box, and the plane they leave. What is inside is not a surface, and
    RayCrafter gives no radius, glass or size for any of these (``None`` is not compared)."""
    planes = black_box_planes(element)
    gaps_mm = [*planes.inner_gaps_mm, next_z_mm - planes.output_z_mm]
    last_material = element.get("medium_after") or "air"
    return [
        {
            "radius_mm": None,
            "thickness_mm": gap_mm,
            "material": "" if material.lower() == "air" else material,
            "conic": 0.0,
            "semi_diameter_mm": None,
        }
        for gap_mm, material in zip(gaps_mm, ["air", "air", last_material])
    ]


def project_surfaces(project: dict) -> list[dict[str, Any]]:
    """The design's surfaces in the order of the light, as the project file holds them.

    A flipped lens is turned round; gaps are between an element's back and the next one's front,
    in the element's ``medium_after``. An open aperture (no diameter, such as a mark of where the
    back aperture is) is no surface in the export, so it is left out and its gap joins the one
    in front of it. A curved mirror is one surface with the material ``MIRROR``, as Zemax holds
    it; a flat mirror is no surface here (take it out first, ``folds.without_flat_mirrors``).
    """
    rows: list[dict[str, Any]] = []
    elements = [
        with_square_faces(element)
        for element in project["elements"]
        if not folds.is_open_aperture(element)
    ]
    for number, element in enumerate(elements):
        last = number == len(elements) - 1
        next_z = project["image_z_mm"] if last else entry_z_mm(elements[number + 1])
        if is_black_box(element):
            rows += black_box_rows(element, next_z)
            continue
        own = element.get("surfaces") or element_faces(element)
        # An aperture in air has no part, only the diameter of its opening.
        diameter = element.get("part", element)
        diameter = diameter.get("clear_diameter_mm", diameter.get("diameter_mm"))
        thicknesses = [each["thickness_after_mm"] for each in own[:-1]]
        materials = [each["material_after"] for each in own[:-1]]
        # A cylinder turned by 90 degrees has its radius in x, which Zemax holds as a toroid's
        # radius of rotation; a rectangular lens's size is its rectangle (``saved_shapes``).
        shapes = saved_shapes.project_shapes(element, own)
        radii = [shape["y_radius_mm"] for shape in shapes]
        x_radii = [shape["x_radius_mm"] for shape in shapes]
        rectangles = [shape["rectangle_half_mm"] for shape in shapes]
        conics = [each.get("conic", 0.0) for each in own]
        # A part with a size for each face (a catalogue objective's surfaces, raycrafter #318)
        # is exported with those sizes; a face without one has the part's clear diameter.
        if element.get("rectangle_mm"):
            # Zemax's semi-diameter of a rectangular lens is the circle round its corners. A
            # rectangular window or aperture has no diameter in the project (raycrafter #23).
            semi_diameters = [None] * len(own)
        else:
            semi_diameters = [
                diameter / 2 if each.get("semi_aperture_mm") is None else each["semi_aperture_mm"]
                for each in own
            ]
        if folds.is_curved_mirror(element) and element.get("shape") != "round":
            # Zemax's semi-diameter of a rectangle or ellipse is no measure of it; its outline
            # is compared among the mirrors (``folds.compare_mirrors``).
            semi_diameters = [None]
        if element.get("flipped"):
            radii = [None if radius is None else -radius for radius in reversed(radii)]
            x_radii = [None if radius is None else -radius for radius in reversed(x_radii)]
            rectangles = rectangles[::-1]
            conics, thicknesses, materials = conics[::-1], thicknesses[::-1], materials[::-1]
            semi_diameters = semi_diameters[::-1]
        back = element["front_z_mm"] + sum(thicknesses) + tilted_plate_overhang_mm(element)
        thicknesses.append(next_z - back)
        # The medium behind the element (water, a model glass), air unless the design says. A
        # curved mirror's glass in Zemax is MIRROR (it is in air: the export refuses it in glass).
        if folds.is_curved_mirror(element):
            materials.append("MIRROR")
        else:
            materials.append(element.get("medium_after") or "air")
        for radius, x_radius, thickness, material, conic, semi_diameter, rectangle in zip(
            radii, x_radii, thicknesses, materials, conics, semi_diameters, rectangles
        ):
            rows.append(
                {
                    "radius_mm": radius,
                    "x_radius_mm": x_radius,
                    "thickness_mm": thickness,
                    "material": "" if material.lower() == "air" else material,
                    "conic": conic,
                    "semi_diameter_mm": semi_diameter,
                    "rectangle_half_mm": rectangle,
                }
            )
    return rows


def with_cube_openings(project: dict) -> dict:
    """The project with each cage cube as the round apertures of its openings, as Save ZMX
    writes it (RayCrafter's own ``cage_cubes.with_round_openings``, #471); the same project if
    it has no cube. A cube section is no surface itself: only its openings are."""
    if not any(element["type"] == "cube_section" for element in project["elements"]):
        return project
    state = project_file.project_from_dict(project)
    return {**project, **project_file.project_to_dict(cage_cubes.with_round_openings(state))}


def glass_names_agree(ours: dict, theirs: dict) -> bool:
    """Whether a surface's glass has the same name in the project and in Zemax.

    Zemax writes a model glass (water, or one given by its index and Abbe number) as numbers
    such as ``1.33,55.8``, never the project's name, so for one of those only whether there is
    a glass at all is checked here; its index is compared in the glass rows.
    """
    if theirs.get("material_solve") == "MaterialModel":
        return bool(ours["material"]) == bool(theirs["material"])
    return ours["material"] == theirs["material"]


def filled_fraction(project: dict) -> float:
    """The part of the stop's radius that the fields fill: 1 unless they fill the stop and the
    project says a smaller part."""
    return float(project.get("stop_fill_fraction", 1.0)) if project.get("fields_fill_stop") else 1.0


def filled_stop_differences(rows: list[dict], fraction: float) -> list[float]:
    """How far a stop the fields fill only in part is from what Save ZMX should write (mm).

    Its fixed semi-diameter (DIAM, which Zemax fills: raycrafter #564) is that part of the rim's
    radius, and its circular aperture (CLAP) is the rim. Both are compared, a missing aperture
    as size 0. Empty if the fields fill the whole stop.
    """
    if fraction >= 1.0:
        return []
    differences = []
    for r in rows:
        rim_mm = r["raycrafter"]["semi_diameter_mm"]
        if r["zemax"]["is_stop"] and rim_mm is not None:
            differences.append(abs(fraction * rim_mm - (r["zemax"]["semi_diameter_mm"] or 0.0)))
            differences.append(abs(rim_mm - (r["zemax"].get("aperture_max_radius_mm") or 0.0)))
    return differences


def compare_prescription(project: dict, system: dict) -> dict:
    """Every surface of the project beside what Zemax holds, and the worst differences.

    Flat mirrors change no surface along the path and are compared in ``folds.compare_mirrors``;
    a curved mirror is a surface here (radius, conic, gap, semi-diameter and glass ``MIRROR``).
    A stop the fields fill only in part is two sizes in the export: the filled part
    (``filled_stop_differences``) and the rim. Light that starts in a tissue phantom has the
    tissue's top as a surface of the file, and the object's depth is compared too
    (``tissue_cones``).
    """
    ours = project_surfaces(folds.without_flat_mirrors(project))
    tissue_top = tissue_cones.tissue_top_surface(project)
    if tissue_top is not None:  # in the file only: the project says what it must be
        ours = [tissue_top, *ours]
    theirs, _, image_radius = folds.straight_path(system, project)
    if len(ours) != len(theirs):
        raise ValueError(f"{len(ours)} surfaces in the project and {len(theirs)} in Zemax")

    def curvature(radius: float | None) -> float:
        return 0.0 if radius is None else 1 / radius

    rows = [{"raycrafter": mine, "zemax": their} for mine, their in zip(ours, theirs)]

    for r in rows:
        # An obstruction's size is its obscuration's radius; Zemax's semi-diameter of it is
        # worked out from the beam (``saved_shapes``).
        # Vanes with no body (a bar) have no obscuration: the body's size is 0.
        if r["zemax"].get("aperture_type") in ("CircularObscuration", "Spider"):
            size = r["zemax"].get("obscuration_radius_mm")
            if size is None and r["zemax"]["aperture_type"] == "Spider":
                size = 0.0
            r["zemax"] = {**r["zemax"], "semi_diameter_mm": size}

    partly_filled = filled_fraction(project) < 1.0

    def largest(key: str) -> float:
        # Zemax has no conic for a PARAXIAL surface. Not compared: a black box's own thickness,
        # which Zemax's API does not read, and the size of a box's planes, which RayCrafter does
        # not have. Any other value Zemax does not give counts as 0, and so shows.
        differences = [
            abs(r["raycrafter"][key] - (r["zemax"][key] or 0.0))
            for r in rows
            if r["raycrafter"][key] is not None
            and not (key == "semi_diameter_mm" and r["zemax"]["is_stop"] and partly_filled)
            and not (r["zemax"][key] is None and r["zemax"]["type"] == folds.BLACK_BOX)
        ]
        return max(differences, default=0.0)

    depth_mm = tissue_cones.object_depth_mm(project)
    depth_difference_mm = (
        0.0 if depth_mm is None else abs(depth_mm - system["surfaces"][0]["thickness_mm"])
    )
    image_difference = abs(
        curvature(project.get("image_tangential_radius_mm")) - curvature(image_radius)
    )
    # A toroid's x section (its radius of rotation, ``saved_shapes``), where either side has one.
    x_curvatures = [
        abs(
            curvature(r["raycrafter"].get("x_radius_mm")) - curvature(r["zemax"].get("x_radius_mm"))
        )
        for r in rows
        if r["zemax"]["type"] == "Toroidal" or r["raycrafter"].get("x_radius_mm") is not None
    ]
    # A rectangular lens: its half width and height against Zemax's rectangular aperture; a
    # surface with none counts its whole size as the difference.
    rectangle_differences = [
        max(
            abs(mine - theirs)
            for mine, theirs in zip(
                r["raycrafter"]["rectangle_half_mm"], r["zemax"].get("rectangle_half_mm") or (0, 0)
            )
        )
        for r in rows
        if r["raycrafter"].get("rectangle_half_mm") is not None
    ]
    return {
        "surfaces": [
            {
                "surface": row["zemax"]["surface"],
                "type": row["zemax"]["type"],
                "is_stop": row["zemax"]["is_stop"],
                "zemax_index": row["zemax"]["index"],
                "zemax_catalogue": row["zemax"]["material_catalogue"],
                "zemax_radius_mm": row["zemax"]["radius_mm"],
                **row["raycrafter"],
            }
            for row in rows
        ],
        "glasses_agree": all(glass_names_agree(r["raycrafter"], r["zemax"]) for r in rows),
        "curvature_worst_difference_per_mm": max(
            [
                image_difference,
                *(
                    abs(
                        curvature(r["raycrafter"]["radius_mm"]) - curvature(r["zemax"]["radius_mm"])
                    )
                    for r in rows
                ),
                *x_curvatures,
            ]
        ),
        "thickness_worst_difference_mm": max(largest("thickness_mm"), depth_difference_mm),
        "conic_worst_difference": largest("conic"),
        "semi_diameter_worst_difference_mm": max(
            [
                largest("semi_diameter_mm"),
                *rectangle_differences,
                *filled_stop_differences(rows, filled_fraction(project)),
            ]
        ),
    }


def primary_wavelength_um(system: dict) -> float:
    """The primary wavelength (um) of Zemax's system: the one its indices were read at."""
    return next(each["wavelength"] for each in system["wavelengths_um"] if each["primary"])


def glass_surface_positions(project: dict) -> list[int]:
    """Where the glasses are among the surfaces between RayCrafter's object and image.

    Those surfaces are the project's, in order, with one for each mirror. A glass is a surface
    that has a material after it, whatever its index.
    """
    glass: list[bool] = []
    for element in project["elements"]:
        if element["type"] == folds.MIRROR_TYPE:
            glass.append(False)
        else:
            rows = project_surfaces({**project, "elements": [element]})
            glass += [bool(row["material"]) for row in rows]
    return [position for position, is_glass in enumerate(glass) if is_glass]


def pair_glass_indices(
    surface_indices: list[float], project: dict, system: dict
) -> list[dict[str, Any]]:
    """Zemax's index of each glass beside RayCrafter's, the glasses paired by position.

    Parameters
    ----------
    surface_indices : list of float
        RayCrafter's index after each surface between its object and image, at Zemax's primary
        wavelength.
    project, system : dict
        The ``.raycrafter`` project and Zemax's ``system.json``.
    """
    positions = glass_surface_positions(project)
    # A curved mirror's MIRROR is no glass.
    theirs = [
        s for s in folds.straight_path(system, project)[0] if s["material"] not in ("", "MIRROR")
    ]
    if len(positions) != len(theirs) or positions and positions[-1] >= len(surface_indices):
        raise ValueError(
            f"{len(positions)} glasses in RayCrafter's system and {len(theirs)} in Zemax"
        )
    return [
        {"glass": their["material"], "zemax": their["index"], "raycrafter": surface_indices[at]}
        for at, their in zip(positions, theirs)
    ]


def glass_indices(bench: Bench, project: dict, system: dict) -> list[dict[str, Any]]:
    """The index of every glass at Zemax's primary wavelength: RayCrafter's and Zemax's."""
    wavelength_um = primary_wavelength_um(system)
    # A cage cube as the openings Save ZMX writes, as the project is (``with_cube_openings``).
    # The object's medium is the bench's own: with the source plane on a cube's entry face, that
    # opening would stand in front of it, in air (Save ZMX's ``_put_object_in``, raycrafter #549).
    opened = build_optic(cage_cubes.with_round_openings(bench.state())).surfaces.surfaces
    surfaces = opened[1:-1]  # not object or image
    indices = [float(np.ravel(each.material_post.n(wavelength_um))[0]) for each in surfaces]
    object_surface = build_optic(bench.state()).surfaces.surfaces[0]
    object_index = float(np.ravel(object_surface.material_post.n(wavelength_um))[0])
    # RayCrafter's own system starts at the top of the tissue, the file inside it.
    tissue = tissue_cones.tissue_indices(project, system)
    if tissue is not None:
        return tissue + pair_glass_indices(indices, project, system)
    return object_medium_row(system, object_index) + pair_glass_indices(indices, project, system)


def object_medium_row(system: dict, raycrafter_index: float) -> list[dict[str, Any]]:
    """The object's medium (Zemax's glass on surface 0) as a row beside RayCrafter's; empty if
    Zemax has none (an object in air). Its index is part of what a design in water or oil tests."""
    material = system["surfaces"][0]["material"]
    if not material:
        return []
    return [
        {
            "glass": f"{material} (object medium)",
            "zemax": system["surfaces"][0]["index"],
            "raycrafter": raycrafter_index,
        }
    ]


# ------------------------------------------------------------------ one design ---
def directions_before_image(rays: dict[str, np.ndarray], system: dict) -> np.ndarray:
    """``(n, 3)``: the unit direction of each of Zemax's rays in the medium in front of the image.

    Zemax gives a ray's direction cosines after the surface it ends on, so at the image they are
    in the image surface's own material (air in every file so far), after refraction into it.
    That refraction is undone here, by Snell's law at the image surface (flat, or a sphere of
    the image's radius; a conic image is taken as its sphere). In water before a flat image in
    air this makes L and M 1/1.337 of Zemax's, which its own ray heights confirm
    (immersion_*_into_water). With the same medium on both sides it changes nothing.
    """
    # N from L and M, so that the direction is of unit length however Zemax rounded it.
    along_z = np.sign(rays["N"]) * np.sqrt(1 - rays["L"] ** 2 - rays["M"] ** 2)
    after = np.column_stack([rays["L"], rays["M"], along_z]).astype(float)
    ratio = abs(system["surfaces"][-1]["index"]) / image_space_index(system)  # n_after / n_before
    if ratio == 1.0:
        return after
    normal = sphere_normals(rays["X"], rays["Y"], system["surfaces"][-1]["radius_mm"], rays["Z"])
    return direction_before(after, normal, ratio)


def divergence_on_zemax_rays(
    bench: Bench, system: dict, index: int, traced: dict[str, np.ndarray]
) -> dict[str, float | None]:
    """RayCrafter's definition of the divergence (RMS angle to the mean direction, urad) on
    Zemax's own rays that get through, and on RayCrafter's rays launched at the same pupil points.

    The rays are summed with the hexapolar weights of Zemax's pupil points, so the two numbers
    differ only by the rays. ``raycrafter`` is None if none of RayCrafter's rays get through.
    ``zemax_definition`` is Zemax's definition (``rms_projected_angle_urad``) on the same rays of
    Zemax: with ``zemax``, how much the definitions alone differ, which is what lets a divergence
    row be set aside as a different definition (``definitions.divergence_definitions``, #270).
    """
    weight = hexapolar_weights(traced["px"], traced["py"])
    kept = through(traced)
    directions = directions_before_image(traced, system)[kept]
    return {
        "zemax": rms_angle_urad(directions, weight[kept]),
        "raycrafter": divergence_at_pupil_points(bench, index, traced["px"], traced["py"], weight),
        "zemax_definition": rms_projected_angle_urad(directions, weight[kept]),
    }


def geometric_slopes(rays: dict[str, np.ndarray], system: dict) -> tuple[np.ndarray, np.ndarray]:
    """dx/dz and dy/dz of Zemax's rays in front of the image (``directions_before_image``)."""
    direction = directions_before_image(rays, system)
    return direction[:, 0] / direction[:, 2], direction[:, 1] / direction[:, 2]


def image_space_index(system: dict) -> float:
    """The refractive index Zemax holds in front of the image (a mirror's is -1, so its size)."""
    return abs(system["surfaces"][-2]["index"])


def light_share(bench: Bench, index: int, traced: dict[str, np.ndarray]) -> dict[str, Any]:
    """The share of one field's light that gets through, in both programs (evaluation #59).

    RayCrafter's is its own vignetting analysis (``Bench.vignetting``: many rays, each weighed by
    the area of the pupil it stands for) at the field's angle. Zemax's is the share of the area
    of its hexapolar pupil whose rays get through, with the bounds that the rings of rays allow
    (``from_zemax.pupil_share``): where Zemax traced many rings the bounds are narrow.

    The field's angle is that of its chief ray, as RayCrafter defines it (``chief_ray_angle_deg``:
    for an object point, the line from it to the first lens). RayCrafter's sweep swings a field
    to positive angles only, so a field below the axis (or an object point above it) is read at
    the same angle on the other side, which assumes apertures symmetric about the axis.
    """
    zemax_share = pupil_share(traced["px"], traced["py"], through(traced))
    state = bench.state()
    angle_deg = abs(chief_ray_angle_deg(state, state.fields[index]))
    # An angle of exactly 0 is not accepted as a range to swing the field over.
    zemax_bounds = {
        "estimate": zemax_share.estimate,
        "low": zemax_share.low,
        "high": zemax_share.high,
    }
    try:
        swung = bench.vignetting(index, max_angle_deg=max(angle_deg, 1e-6), points=2)
    except AssertionError as error:
        # RayCrafter's vignetting fails with the evaluation plane in front of the stop (raycrafter
        # #263): recorded as declined, not hidden, and not asked of the rows that need a number.
        return {
            "zemax_share": zemax_bounds,
            "raycrafter_vignetting_declined": f"Bench.vignetting raised {type(error).__name__}",
        }
    return {
        "zemax_share": zemax_bounds,
        "raycrafter_vignetting_share": float(swung.transmitted[-1]),
    }


def drop_fields_the_export_merges(bench: Bench) -> list[dict[str, float]]:
    """Take from the bench the beams RayCrafter's ``.zmx`` export writes only once, and say which.

    The export writes each pair of absolute angles once, sorted (a bench of round parts cannot
    tell the signs: raycrafter ``zmx_export.exported_tilts``), so a bench with beams at -7.5, 0
    and +7.5 degrees gives Zemax 0 and 7.5. The bench here keeps, of beams that differ only in
    sign, the one with no negative angle (the first if there is none), so that its fields are
    Zemax's, one for one.

    Returns
    -------
    list of dict
        The beams taken out: ``angle_deg`` and ``angle_x_deg`` of each, and ``same_as_angle_deg``
        and ``same_as_angle_x_deg`` of the one kept in its place.
    """
    groups: dict[tuple[float, float], list[Any]] = {}
    for field in bench.fields:
        if field.kind == "beam":
            groups.setdefault((abs(field.angle_deg), abs(field.angle_x_deg)), []).append(field)
    dropped, merged = [], []
    for members in groups.values():
        kept = next((f for f in members if f.angle_deg >= 0 and f.angle_x_deg >= 0), members[0])
        for field in members:
            if field is not kept and field.index not in dropped:
                dropped.append(field.index)
                merged.append(
                    {
                        "angle_deg": field.angle_deg,
                        "angle_x_deg": field.angle_x_deg,
                        "same_as_angle_deg": kept.angle_deg,
                        "same_as_angle_x_deg": kept.angle_x_deg,
                    }
                )
    if dropped:
        bench.remove_fields(dropped)
    return merged


def rms_field_unavailable(run: dict) -> bool:
    """Whether Zemax's RMS wavefront against field (RMSField) is missing from a run: the step
    failed (it aborts where a ray cannot be traced, evaluation #294) or the design skips it."""
    failed = any("rms_wavefront_vs_field" in step for step in run.get("failed_steps", []))
    skipped = run.get("settings", {}).get("sampling", {}).get("skip") or []
    return failed or "rms_wavefront_vs_field" in skipped


class Comparison:
    """One design: RayCrafter's bench, Zemax's folder, and what the two are asked.

    Parameters
    ----------
    design_dir : pathlib.Path
        A folder in ``designs/from_raycrafter/`` on which Zemax has been run.
    system : str
        The Zemax system compared: ``as_exported``, or one of the evaluation plane's
        (``evaluation_plane_comparison.py``).
    evaluation_plane_mm : float, optional
        Put RayCrafter's evaluation plane here, so that every analysis that follows it is
        taken there (raycrafter #245); the image plane if None.
    """

    # Whether Zemax made ray and OPD fans and a through-focus scan of each field.
    has_fans = True

    def __init__(
        self, design_dir: Path, system: str = SYSTEM, evaluation_plane_mm: float | None = None
    ) -> None:
        self.design_dir = design_dir
        self.system_name = system
        self.record = load_json(design_dir / RECORD_FILE)
        self.folder = zemax.reference_folder(design_dir) / system
        self.system = saved_shapes.with_saved_shapes(
            folds.with_global_vertices(load_json(self.folder / "system.json"), self.folder),
            self.folder,
        )
        self.run = load_json(zemax.reference_folder(design_dir) / "run.json")
        self.numbers = self.read_numbers()
        self.rays = zemax.rays_by(self.folder / "rays_at_image.csv", "field")
        self.unit = FIELD_UNITS[self.system["field_type"]]
        self.afocal = bool(self.system["afocal_image_space"])
        if self.afocal and abs(self.system["surfaces"][-1]["index"]) != image_space_index(
            self.system
        ):
            # rays_on_image carries an afocal trace on from the exit pupil by its L/N; which
            # medium Zemax's L and M are then in has not been checked (see the log).
            raise ValueError("afocal image space in a medium other than the image surface's")
        self.parity = folds.parity(self.system)  # of Zemax's z at the image
        self.field_values = [row[f"field_y_{self.unit}"] for row in self.numbers]
        self.largest = max(self.field_values)
        self._field_results: list[dict[str, Any]] | None = None
        self.bench = Bench(empty=True)
        self.bench.load_project(design_dir / self.record["raycrafter"])
        # A scanning mirror part way along (raycrafter #387): the file is saved at rest, which
        # is what this compares; each scan position is ``scan_configurations``.
        self.scans_at_rest = put_scanners_at_rest(self.bench)
        self.merged_fields = drop_fields_the_export_merges(self.bench)
        if evaluation_plane_mm is not None:
            self.bench.evaluation_plane = evaluation_plane_mm
        # The bench as saved, and its field of each beam at rest: only for a Gaussian beam on a
        # scanner, whose edge moves when the scanners are stopped (``diffraction_field``).
        self.scanning, self.scanning_index = None, None
        if self.scans_at_rest:
            self.scanning = Bench(empty=True)
            self.scanning.load_project(design_dir / self.record["raycrafter"])
            if evaluation_plane_mm is not None:
                self.scanning.evaluation_plane = evaluation_plane_mm
            self.scanning_index = scanning_fields_at_rest(self.scanning, self.bench)
        self.check_fields()
        scan = self.folder / "field_scan.csv"
        self.scan = zemax.read_table(scan) if scan.exists() else []
        # Swinging a beam is for fields that are angles; object heights are compared one by one.
        self.swept = bool(self.scan) and self.unit == "deg"
        # Except where Zemax's RMS against field (RMSField) cannot run on the file (evaluation
        # #294): its field scan's RMS wavefront is then compared, as for FTH100-1064
        # (``height_scan``).
        self.height_scanned = (
            bool(self.scan) and self.unit == "mm" and rms_field_unavailable(self.run)
        )
        # A design may skip Zemax's distortion and field curvature but keep its field scan
        # (an off-axis parabola, whose field is not round the axis: oap_built_90deg).
        self.has_distortion = all(
            (self.folder / name).exists()
            for name in ("grid_distortion.txt", "field_curvature_distortion_f_tan_curves.csv")
        )

    def read_numbers(self) -> list[dict[str, Any]]:
        """Zemax's numbers of each field (``fields.csv``)."""
        return zemax.read_table(self.folder / "fields.csv")

    def chief_ray_mm(self, index: int) -> tuple[float, float]:
        """RayCrafter's chief ray at the image (x, y) of a field."""
        return tuple(self.bench.summary().chief_ray_image_mm[index])

    def diffraction_field(self, index: int) -> tuple[Bench, int]:
        """The bench and the field on it that give a field's wavefront, PSF, Strehl ratio and
        MTF, which depend on where the light ends: the bench compared, or for a Gaussian beam on
        a scanner the bench as saved, at rest (``scanning_fields_at_rest``, evaluation #303)."""
        if self.scanning_index is None:
            return self.bench, index
        return self.scanning, self.scanning_index[index]

    def ray_field(self, index: int) -> tuple[Bench, int]:
        """The bench and the field on it that give a field's rays, spot, fans and share of the
        light. As ``diffraction_field``: with its scanners stopped RayCrafter cuts a Gaussian beam
        at its 1/e^2 radius, where the bench as saved, like the exported file, leaves it to the
        apertures. The exception is light that leaves parallel, whose sweep needs them stopped."""
        return (self.bench, index) if self.afocal else self.diffraction_field(index)

    def slopes(self, traced: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        """dx/dz and dy/dz of Zemax's rays in front of the image."""
        return geometric_slopes(traced, self.system)

    def check_fields(self) -> None:
        """Stop unless RayCrafter's fields and Zemax's are the same, in the same order."""
        ours = [
            field.angle_deg if self.unit == "deg" else field.height_y_mm
            for field in self.bench.fields
        ]
        if not np.allclose(ours, self.field_values):
            raise ValueError(f"the fields differ: {ours} and {self.field_values}")

    def details(self, field: int) -> Path:
        """The folder of one field's Zemax analyses."""
        return self.folder / f"field_{angle_label(self.field_values[field])}_{self.unit}"

    def results(self) -> dict[str, Any]:
        """Every number, beside Zemax's."""
        project = with_cube_openings(load_json(self.design_dir / self.record["raycrafter"]))
        result: dict[str, Any] = {
            "versions": {**versions(), **self.run["versions"]},
            "raycrafter_branch": branch_text(versions()),
            "zemax_run": self.run["date"],
            "zemax_warnings": self.run["warnings"],
            "zemax_failed_steps": self.run["failed_steps"],
            "zmx_sha256": self.record["zmx_sha256"],
            "field_unit": self.unit,
            "afocal": self.afocal,
            "prescription": compare_prescription(project, self.system),
            "glasses": glass_indices(self.bench, project, self.system),
            "first_order": self.first_order(),
            "fields": self.field_results(),
        }
        if self.scans_at_rest:  # each scan position against Zemax's configuration (#387)
            result["scans_put_at_rest"] = self.scans_at_rest
            result["scan_configurations"] = compare_configurations(
                self.design_dir, self.design_dir / self.record["raycrafter"], self.zemax_rings()
            )
        if self.merged_fields:  # beams the export wrote once: not a verdict, but said on the page
            result["fields_merged_by_the_export"] = self.merged_fields
        probed = opd_probe.probe(self.bench, self.design_dir)
        if probed is not None:  # the ideal-lens probe (raycrafter #217)
            result["per_ray_opd"] = probed
        mirrors = folds.project_mirrors(project)
        if mirrors:
            layouts = folds.zemax_layouts(self.design_dir)
            note = folds.layouts_problem(self.design_dir)
            result["mirrors"] = folds.compare_mirrors(project, self.system, layouts, note)
        if self.swept:
            result["scan"] = self.field_scan()
        elif self.height_scanned:
            result["scan"] = self.height_scan()
        if self.scan and self.has_distortion:
            result["distortion"] = self.distortion()
        if self.swept and not self.afocal and self.has_distortion:
            result["field_curvature"] = self.field_curvature()
        extras = self.extra_fields()
        if extras:  # Zemax's extra detailed fields (raycrafter #176)
            result["extra_fields"] = extras
        footprints = compare_footprints(self.design_dir, self.bench)
        if footprints:  # surfaces the settings ask Zemax's Footprint Diagram for (raycrafter #238)
            result["footprints"] = footprints
        # The Seidel tables are of the design as saved: ``drop_fields_the_export_merges`` takes
        # out beams that differ only in wavelength, which would leave one wavelength and no
        # colour terms (CL, CT), where Zemax has all the file's wavelengths.
        saved = Bench(empty=True)
        saved.load_project(self.design_dir / self.record["raycrafter"])
        seidel = compare_seidel(self.design_dir, saved)
        if seidel:  # designs that ask for Zemax's Seidel table (raycrafter #381)
            result["seidel"] = seidel
        seidel_ideal = compare_seidel_ideal(self.design_dir, saved)
        if seidel_ideal:  # designs with an ideal lens, against Zemax's Seidel table (#232)
            result["seidel_ideal"] = seidel_ideal
        plate_tilt = compare_plate_tilt(self.design_dir, self.bench)
        if plate_tilt:  # designs with a tilted plate in a converging beam (raycrafter #425)
            result["plate_tilt"] = plate_tilt
        round_trip = compare_zmx_round_trip(self.design_dir, saved)
        if round_trip:  # the exported file imported again, against Zemax (raycrafter #552)
            result["zmx_round_trip"] = round_trip
        spider = compare_spider(self.design_dir, self.bench)
        if spider:  # designs with a spider checked by rays (raycrafter #393)
            result["spider"] = spider
        tolerancing = compare_tolerancing(self.design_dir)
        if tolerancing:  # tolerance builds, one error at a time (raycrafter #257)
            result["tolerancing"] = tolerancing
        builds = compare_builds(self.design_dir)
        if builds:  # whole tolerance builds, and builds met on a return pass (raycrafter #257)
            result["tolerancing_builds"] = builds
        sensitivity = compare_sensitivity(self.design_dir)
        if sensitivity:  # Zemax's own sensitivity table (raycrafter #257)
            result["tolerancing_sensitivity"] = sensitivity
        zernike = compare_zernike(self)
        if zernike:  # every field Zemax wrote Zernike terms for (raycrafter #504)
            result["zernike"] = zernike
        # Imported here: ``evaluation_plane_comparison`` builds on this module.
        from evaluation_tools.from_raycrafter.evaluation_plane_comparison import (
            compare_evaluation_plane,
        )

        plane = compare_evaluation_plane(self.design_dir)
        if plane:  # RayCrafter and Zemax evaluated at a plane inside the design (#245)
            result["evaluation_plane"] = plane
        return result

    def extra_fields(self) -> list[dict[str, Any]]:
        """The fields Zemax was also run at (``extra_fields.csv``), each against RayCrafter's
        number at a field of that angle added to the bench for the purpose.

        Compared: the chief ray at the image, the RMS spot (or, for an afocal image space, the
        divergence), the RMS wavefront and the share of the light that gets through. Only fields
        that are angles are taken (an object height is not added to a bench this way).
        """
        extras = read_extra_fields(self.folder)
        if not extras or self.unit != "deg":
            return []
        entries = []
        before = len(self.bench.fields)
        try:
            for extra in extras:
                self.bench.add_field(angle_deg=extra["field"])
                index = len(self.bench.fields) - 1
                entries.append(self.one_extra_field(extra, index))
        finally:  # leave the bench as it was
            self.bench.remove_fields(list(range(before, len(self.bench.fields))))
        return entries

    def one_extra_field(self, extra: dict[str, Any], index: int) -> dict[str, Any]:
        """One extra field, with RayCrafter's numbers from the field added at ``index``."""
        number, traced = extra["numbers"], extra["rays"]
        entry: dict[str, Any] = {
            "field": extra["field"],
            "extra_field": extra["number"],
            "chief_ray_mm": {
                "zemax": number["chief_y_mm"],
                "raycrafter": self.chief_ray_mm(index)[1],
            },
            "rays_stopped": {"zemax": int((~through(traced)).sum())},
            "light_through": {
                "zemax_rays_through": int(through(traced).sum()),
                "zemax_rays_traced": len(traced["px"]),
                **light_share(self.bench, index, traced),
            },
        }
        if self.afocal:
            entry["divergence_urad"] = {
                "zemax": 1000 * number["rms_spot_centroid_afocal_units"],
                "raycrafter": self.bench.collimation(index).divergence_urad,
            }
            entry["divergence_urad_same_rays"] = divergence_on_zemax_rays(
                self.bench, self.system, index, traced
            )
        else:
            entry["rms_spot_mm"] = {
                "zemax": number["rms_spot_centroid_mm"],
                "raycrafter": self.bench.spots(rings=self.zemax_rings())[index].rms_radius,
            }
        # As the field scan does (``field_scan``): RayCrafter's wavefront-against-field curve at
        # this angle, from the first field, which is the one RMS wavefront Zemax's operand gives.
        swept = self.bench.wavefront_vs_field(
            0, max_angle_deg=max(abs(extra["field"]), 1e-6), points=2
        )
        if not swept.rms_waves.size:  # RayCrafter gives none (e.g. a cylindrical lens): say why
            entry["rms_wavefront_declined"] = swept.unavailable_reason or "no reason given"
        elif np.isfinite(swept.rms_waves[0][-1]):
            entry["rms_wavefront_waves"] = {
                "zemax": number["rms_wavefront_centroid_waves"],
                "raycrafter": float(swept.rms_waves[0][-1]),
            }
        return entry

    def note_grazing_points(self, result: dict[str, Any], index: int, traced: dict) -> None:
        """Record in ``rays_stopped`` how many of the points that one program stops and the other
        passes are grazing (``grazing_rays``), so that the row leaves them out.

        Called only where RayCrafter's pupil is Zemax's (not a Gaussian beam on a scanner,
        ``scanned_pupil``, whose rays are launched at other points). The count is used only
        if the launch at Zemax's points finds the same number of points as the pairing did.
        """
        stopped = result["rays_stopped"]
        same_points = result.get("raycrafter_at_zemax_pupil_points")
        differ = stopped.get("differ", same_points["disagree"] if same_points else 0)
        if not differ:
            return
        grazing = left_out_as_grazing(
            self.bench, index, traced["px"], traced["py"], through(traced)
        )
        if grazing and grazing["left_out"] and grazing["differ"] == differ:
            stopped["grazing_left_out"] = grazing["left_out"]
            stopped["grazing_inset_mm"] = grazing["inset_mm"]

    def first_order(self) -> dict[str, Any]:
        """Focal length and f-number, or the angular magnification of an afocal system."""
        summary, first = self.bench.summary(), self.numbers[0]
        # Which row is decided by the design alone, never by what RayCrafter returns: an
        # afocal system fed beams has an angular magnification; one whose every field is an
        # object point (an objective) has none. RayCrafter's missing value stays missing.
        objective = all(field.kind == "object_point" for field in self.bench.fields)
        if self.afocal and not objective:
            ours = plain(self.bench.collimation(0).angular_magnification)
            # Zemax's, near the axis: the pupils' sizes (the beam shrinks as the angle grows).
            magnification = first["entrance_pupil_diameter_mm"] / first["exit_pupil_diameter_mm"]
            return {"angular_magnification": {"zemax": magnification, "raycrafter": ours}}
        if self.afocal:
            # An object at a finite distance, imaged at infinity (an objective): there is no
            # angular magnification, as no beam comes in. The focal length is the first-order
            # number of such a system (raycrafter #166).
            return {
                "effective_focal_length_mm": {
                    "zemax": first["effective_focal_length_mm"],
                    "raycrafter": summary.effective_focal_length_mm,
                }
            }
        result = {
            "effective_focal_length_mm": {
                "zemax": first["effective_focal_length_mm"],
                "raycrafter": summary.effective_focal_length_mm,
            }
        }
        if summary.f_number is not None:
            result["f_number"] = {
                "zemax": first["image_space_f_number"],
                "raycrafter": summary.f_number,
            }
        return result

    def zemax_rings(self) -> int:
        """The hexapolar rings of Zemax's spot diagram, as the run was made."""
        return int(self.run["settings"]["sampling"]["ray_rings"])

    def spots(self) -> list[Any]:
        """RayCrafter's spot of each field, drawn with as many rings as Zemax's, so the rays pair
        one to one."""
        fields = [self.ray_field(index) for index in range(len(self.numbers))]
        spots = fields[0][0].spots(rings=self.zemax_rings())  # every field is on the same bench
        return [spots[index] for _bench, index in fields]

    def field_results(self) -> list[dict[str, Any]]:
        """``one_field`` of every field, worked out once (each costs several analyses)."""
        if self._field_results is None:
            self._field_results = [self.one_field(index) for index in range(len(self.numbers))]
        return self._field_results

    def one_field(self, index: int) -> dict[str, Any]:
        """Rays, spot, fans, wavefront, Strehl ratio and MTF of one field."""
        number, spot = self.numbers[index], self.spots()[index]
        ray_bench, ray_index = self.ray_field(index)
        as_saved = ray_bench is not self.bench  # a Gaussian beam on a scanner (``ray_field``)
        traced = self.rays[number["field"]]
        x, y = rays_on_image(traced, self.afocal)
        their_rings = self.zemax_rings()
        slope_x, slope_y = self.slopes(traced)
        slope_x, slope_y = self.parity * slope_x, self.parity * slope_y
        # RayCrafter draws Zemax's own hexapolar grid (same rings, same order), so ray i is ray i.
        pattern_size = 1 + 3 * their_rings * (their_rings + 1)
        theirs = np.column_stack([x, y, slope_x, slope_y])
        # Where RayCrafter's pupil is not Zemax's (a Gaussian beam on a scanner), its rays are
        # launched at Zemax's own points instead of its pattern's (``scanned_pupil``).
        # On a bench that scans, always: its own vignetting analysis swings a beam, not a scan.
        at_points = scanned_pupil.rays_at_zemax_points(
            ray_bench, ray_index, self.system, traced, even_if_same=as_saved
        )
        if at_points is None:
            found = pair_ray_differences(spot, theirs, through(traced), their_rings)
        else:
            found = scanned_pupil.pair_at_zemax_points(at_points, theirs, through(traced))
        paired = found["paired"]
        counts = found["stopped"]
        chief = self.chief_ray_mm(index)
        lit_bench, lit_index = self.diffraction_field(index)
        psf = lit_bench.psf(lit_index)
        result: dict[str, Any] = {
            "field": self.field_values[index],
            "rays_paired": paired,
            "rays_stopped": {**counts, "zemax_all_traced": int((~through(traced)).sum())},
            "chief_ray_mm": {"zemax": number["chief_y_mm"], "raycrafter": chief[1]},
        }
        # How much light each program gets through, whether or not the rays can be paired: this is
        # the only thing that shows an aperture that one program has and the other lacks.
        result["light_through"] = {
            "zemax_rays_through": int(through(traced).sum()),
            "zemax_rays_traced": len(traced["px"]),
            "raycrafter_pattern_rays_through": int(spot.pattern_rays_through),
            "raycrafter_pattern_size": pattern_size,
            "raycrafter_pattern_refitted": bool(spot.pattern_rays_through != len(spot.x)),
            **light_share(self.bench, index, traced),
        }
        if at_points is not None:
            # RayCrafter's own share is of its own pupil: here, of Zemax's points.
            result["light_through"]["raycrafter_pattern_rays_through"] = int(
                at_points["through"].sum()
            )
            result["light_through"]["raycrafter_vignetting_share"] = (
                scanned_pupil.share_at_zemax_points(at_points, traced)
            )
            result["light_through"]["raycrafter_at_zemax_points"] = True
        if found.get("compared"):  # a field where no ray gets through in both has none to score
            result["rays_compared"] = found["compared"]
            result["ray_position_worst_difference_mm"] = found["position_worst_mm"]
            result["ray_slope_worst_difference"] = found["slope_worst"]
        if self.afocal:
            result["divergence_urad"] = {  # Zemax: RMS spot radius as an angle, in mrad
                "zemax": 1000 * number["rms_spot_centroid_afocal_units"],
                "raycrafter": self.bench.collimation(index).divergence_urad,
            }
            # RayCrafter's definition of the divergence on Zemax's own rays, and on RayCrafter's
            # launched at the same pupil points, summed the same way. Where apertures stop rays,
            # Zemax's operand counts those too (evaluation #72) and gives 0 where one of them
            # cannot be traced, so this is also the number to compare there; elsewhere it is the
            # like-for-like row that shows the definition is the whole difference (#270).
            same_rays = divergence_on_zemax_rays(self.bench, self.system, index, traced)
            if not through(traced).all():
                result["divergence_urad_through"] = same_rays
            else:
                result["divergence_urad_same_rays"] = same_rays
        else:
            kept = through(traced)
            result["rms_spot_mm"] = {
                "zemax": number["rms_spot_centroid_mm"],
                "raycrafter": spot.rms_radius,
            }
            # From Zemax's own traced rays that get through: its operand ignores apertures.
            result["zemax_own_rays_rms_spot_mm"] = area_weighted_rms(traced, kept)
            result["zemax_ray_rings"] = int(round(1 / np.min(radius_of(traced))))
            if stops_rays_at(spot, traced, pattern_size):
                # The same rays in both programs: RayCrafter's launched at Zemax's pupil points
                # (raycrafter #231); Zemax's hexapolar rings do not meet a rim that cuts the cone.
                # Where Zemax's pupil is not RayCrafter's (a Gaussian beam on a scanner), the
                # points are mapped into RayCrafter's (``scanned_pupil``).
                mapped = scanned_pupil.mapped_points(ray_bench, ray_index, self.system, traced)
                result["raycrafter_at_zemax_pupil_points"] = rms_spot_at_pupil_points(
                    ray_bench,
                    ray_index,
                    traced["px"] if mapped is None else mapped[0],
                    traced["py"] if mapped is None else mapped[1],
                    hexapolar_weights(traced["px"], traced["py"]),
                    through(traced),
                    None if mapped is None else mapped[2],
                )
            fine = fine_rms_spot(ray_bench, ray_index)
            result["raycrafter_fine_rms_spot_mm"], result["raycrafter_fine_rms_pattern"] = fine
            if self.has_fans:
                worst, blocked = self.ray_fan(index)
                if worst is not None:
                    result["ray_fan_worst_difference_mm"] = worst
                if blocked:  # fans along a vane: every ray stopped in both programs
                    result["ray_fans_stopped_in_both"] = blocked
                # A design may skip Zemax's spot through focus (``zemax_analyses.json``).
                if (self.folder / "rms_spot_vs_focus_curves.csv").exists():
                    result["through_focus"] = self.through_focus(index)
        if tissue_cones.applies(self.bench, index, self.system):
            focus = result.get("through_focus", {})
            result[tissue_cones.SAME_RAYS] = tissue_cones.same_rays(
                self.bench,
                index,
                traced,
                theirs,
                self.details(index) / "ray_fan_curves.csv",
                focus if "zemax_mm" in focus and through(traced).all() else None,
                drawn_rays(spot) if "rays_compared" in result else None,
            )
        if at_points is None:
            self.note_grazing_points(result, index, traced)
        if not self.swept and np.isfinite(psf.rms_wavefront_waves):
            result["rms_wavefront_waves"] = {
                "zemax": number["rms_wavefront_centroid_waves"],
                "raycrafter": psf.rms_wavefront_waves,
            }
        elif not self.swept:  # RayCrafter gives none here, and says why
            result["rms_wavefront_waves"] = declined(psf.unavailable_reason) | {
                "zemax": number["rms_wavefront_centroid_waves"]
            }
        # Where apertures stop rays, Zemax's RMS wavefront operand counts them too (evaluation
        # #72): its own Wavefront Map, of the rays that get through, is what RayCrafter's own
        # wavefront map, fitted the same way, is compared with, where Zemax made one.
        wavefront_map = self.details(index) / "wavefront_map_grid.csv"
        if (
            not through(traced).all()
            and wavefront_map.exists()
            and np.isfinite(psf.rms_wavefront_waves)
        ):
            result["rms_wavefront_waves_through"] = stopped_field_wavefront(
                lit_bench, lit_index, wavefront_map
            ) | {"raycrafter_reported": psf.rms_wavefront_waves}
        result["strehl"] = self.strehl(index, psf)
        # How uneven Zemax's own pupil mapping is, which its FFT MTF assumes is linear (#86).
        result["pupil_mapping_residual"] = zemax.pupil_mapping_residual(traced)
        result["pupil_density_spread"] = zemax.pupil_density_spread(traced)
        ours = lit_bench.mtf(lit_index)
        at_zemax = at_zemax_frequencies(lit_bench, lit_index, ours)
        result["mtf"] = self.zemax_mtf(index, ours, at_zemax=at_zemax)
        # The same curve for one wavelength; for several, RayCrafter gives it at its own points only
        single = one_wavelength(self.bench)
        result["all_wavelengths_mtf"] = self.zemax_mtf(
            index,
            lit_bench.polychromatic_mtf(lit_index),
            exact=single,
            at_zemax=at_zemax if single else None,
        )
        # RayCrafter's geometric MTF only against Zemax's Geometric MTF (raycrafter #551, WP8).
        geometric = geometric_mtf_entry(
            lit_bench,
            lit_index,
            self.details(index),
            self.run["settings"],
            is_geometric(ours),
        )
        if geometric:
            result["geometric_mtf"] = geometric
        return result

    def zemax_mtf(
        self, index: int, ours: Any, exact: bool = True, at_zemax: MtfAt | None = None
    ) -> dict[str, Any]:
        """One of RayCrafter's MTFs of a field against Zemax's FFT MTF, where there is one to
        compare with, and (``exact``) against the exact MTF of Zemax's rays (evaluation #265).

        ``at_zemax`` gives RayCrafter's MTF at the frequencies of a curve of Zemax's, for the
        comparisons with Zemax's own MTFs (raycrafter #440); without it ``ours`` is compared at
        its own."""
        curves = self.details(index) / "fft_mtf_curves.csv"
        if not curves.exists():
            return {"not_run": "Zemax was not asked for an MTF"}
        folder = f"{self.system_name}/{self.details(index).name}/fft_mtf:"
        for warning in self.run["warnings"]:
            if warning.startswith(folder) and "Sampling too low" in warning:
                return {"not_comparable": "Zemax says its sampling is too low at this field"}
        if is_geometric(ours):  # never against Zemax's FFT or Huygens MTF (#551, WP8)
            return instead_of_diffraction(ours)
        # Zemax's printed table where it is its plotted series, only finer (#263, #275)
        fft, fft_read = zemax.mtf_to_compare(self.details(index), "fft")
        at_fft = ours if at_zemax is None else at_zemax(fft)
        ours = carried_on(ours, at_fft)  # to the cutoff, where RayCrafter's own ends sooner
        result = self.mtf(ours, fft, cutoff_from=zemax.curves(curves), compared=at_fft)
        if "tangential" in result:
            result["zemax_curve"] = fft_read
        # Zemax's Huygens MTF, where it was asked for: it makes no assumption about the pupil
        # mapping, so it is the comparison where that mapping is uneven (#86).
        huygens_path = self.details(index) / "huygens_mtf_curves.csv"
        huygens = None
        if huygens_path.exists() and "tangential" in result:
            huygens, huygens_read = zemax.mtf_to_compare(self.details(index), "huygens")
            result["huygens"] = self.mtf(
                ours,
                huygens,
                cutoff_from=zemax.curves(huygens_path),
                compared=ours if at_zemax is None else at_zemax(huygens),
            )
            if "tangential" in result["huygens"]:
                result["huygens"]["zemax_curve"] = huygens_read
            reason = huygens_mtf_untrusted_reason(
                self.run["settings"]["sampling"],
                int(self.numbers[index]["field"]),
                self.rays[self.numbers[index]["field"]],
            )
            if reason:
                result["huygens_untrusted"] = reason
            unexplained = self.huygens_mtf_unexplained(index)
            if unexplained:
                result["huygens_unexplained"] = unexplained
            result["zemax_fft_vs_huygens"] = zemax.fft_huygens_difference(fft, huygens)
            # Whether RayCrafter lies between Zemax's two curves, which weight the pupil
            # differently where its ray density in direction cosine varies (#86).
            result["outside_zemax_range"] = zemax.outside_zemax_range(at_fft, fft, huygens)
            # Both Zemax numbers and RayCrafter's where they differ most, for the notes.
            result["zemax_two_methods"] = mtf_two_methods(at_fft, fft, huygens)
        if exact and "tangential" in result:
            result["exact"] = against_exact(ours, self.details(index), fft, huygens)
        # Zemax's Geometric MTF (rays only), where it was asked for (raycrafter #176), against
        # RayCrafter's diffraction MTF: stated beside it, not scored. RayCrafter's own geometric
        # MTF is compared with it in ``geometric_mtf`` (raycrafter #551).
        geometric_path = self.details(index) / "geometric_mtf_curves.csv"
        if geometric_path.exists() and "tangential" in result:
            result["geometric"] = self.mtf(ours, zemax.curves(geometric_path))
        return result

    def huygens_mtf_unexplained(self, index: int) -> str | None:
        """Why Zemax's Huygens MTF is not the reference at a field, where the image surface is
        curved and the chief ray meets it off its normal (evaluation #264), else None. The
        normal is the surface's at RayCrafter's chief point, the direction Zemax's chief ray."""
        shape = image_shape(self.bench.state())
        number = self.numbers[index]
        normal = image_normal(shape, *self.chief_ray_mm(index))
        direction = np.array([number["chief_l"], number["chief_m"], number["chief_n"]])
        return huygens_mtf_unexplained_reason(not shape.is_flat, normal, direction)

    def ray_fan(self, index: int) -> tuple[float | None, list[str]]:
        """Worst difference (mm) of both ray fans (Zemax's are in um), and the fans whose every
        ray both programs stop (a fan along a spider's vane, raycrafter #393), which have nothing
        to compare. The difference is None if no fan has a ray through."""
        bench, field = self.ray_field(index)
        fan = bench.ray_fan(field)
        fans = zemax.curves(self.details(index) / "ray_fan_curves.csv")
        differences = []
        blocked: list[str] = []
        for name, errors in (
            ("Tangential", fan.tangential_error),
            ("Sagittal", fan.sagittal_error),
        ):
            pupil, values = next(curve for key, curve in fans.items() if key.startswith(name))
            traced = np.isfinite(values)  # Zemax leaves the error blank where a ray is stopped
            try:
                # RayCrafter's rays at Zemax's own pupil points: the same rays, nothing interpolated
                # (evaluation #111). Zemax's points are 0.02 apart and RayCrafter's 0.05.
                # Where Zemax's pupil is wider than RayCrafter's (a Gaussian beam on a scanner),
                # its axis is mapped into RayCrafter's (``scanned_pupil``).
                mapped = scanned_pupil.fan_at_zemax_pupil(
                    bench, field, self.system, pupil, name == "Sagittal"
                )
                ours = ray_fan_at_pupil_points(
                    bench,
                    field,
                    pupil if mapped is None else mapped[0],
                    sagittal=name == "Sagittal",
                )
                if mapped is not None:
                    ours = np.where(mapped[1], ours, np.nan)  # beyond RayCrafter's reach: stopped
                if not traced.any() and not np.isfinite(ours).any():
                    blocked.append(name.lower())
                    continue
                differences.append(
                    worst_absolute(ours[traced], values[traced] / 1000, skip_missing=True)
                )
                continue
            except ValueError:
                pass  # vignetting factors turn the fan: pair only the points both have
            ours_pupil = (
                fan.pupil
                if fan.sagittal_pupil is None or name == "Tangential"
                else (fan.sagittal_pupil)
            )
            at = [int(np.argmin(np.abs(pupil - p))) for p in ours_pupil]
            both = np.abs(pupil[at] - ours_pupil) < 1e-6
            # Rays the apertures stop have no error in RayCrafter's fan; they are left out.
            differences.append(
                worst_absolute(errors[both], values[at][both] / 1000, skip_missing=True)
            )
        return (largest(differences) if differences else None), blocked

    def through_focus(self, index: int) -> dict[str, Any]:
        """RMS spot against focus where the two ranges overlap."""
        return through_focus_against_curve(
            *self.ray_field(index),
            self.folder / "rms_spot_vs_focus_curves.csv",
            f"Field  {index + 1}",
            self.parity,
        )

    def strehl(self, index: int, psf: Any) -> dict[str, Any]:
        """Strehl ratio beside that of Zemax's Huygens PSF (three decimals)."""
        path = self.details(index) / "huygens_psf.txt"
        if not path.exists():
            return {"not_run": "Zemax was not asked for a Huygens PSF"}
        theirs = zemax.huygens_strehl(path)
        if not self.afocal:
            # RayCrafter's PSF on Zemax's pixel grid, as Zemax reads its Strehl ratio (#84).
            return strehl_on_zemax_grid(
                *self.diffraction_field(index),
                self.details(index),
                self.numbers[index]["exit_pupil_position_mm"],
            )
        # The light leaves collimated: RayCrafter gives it only against field angle, from field 0
        # (on a bench that scans, not the beam at rest: so the scanners stay stopped), so the sweep
        # is read at this field's own angle, as RayCrafter defines it (an object point's is that
        # of its chief ray). Its last point is that angle; on the axis, its first.
        state = self.bench.state()
        # The sweep swings field 0 and reads its first wavelength: this assumes a design at one
        # wavelength, as afocal ones here are. An object point is swung on this field's side of
        # the axis (``object_points_swept_to``).
        height_mm = getattr(state.fields[index], "height_y_mm", 0.0)
        angle_deg = abs(chief_ray_angle_deg(state, state.fields[index]))
        largest = angle_deg or abs(chief_ray_angle_deg(state, state.fields[-1])) or 1.0
        with object_points_swept_to(height_mm):
            sweep = self.bench.wavefront_vs_field(0, max_angle_deg=largest, points=2)
        ours = float(sweep.strehl[0][-1 if angle_deg else 0])
        bounds = np.asarray(getattr(sweep, "strehl_bound", []), dtype=float)
        bound = strehl_bound_of(bounds[0][-1 if angle_deg else 0]) if bounds.size else None
        # The Strehl ratio converged from Zemax's own OPD (evaluation #287, raycrafter #465); the
        # sweep gives RayCrafter's own peak, not a pixel's
        converged = converged_evidence(self.details(index), between_pixels=True)
        if bound is not None:  # too aberrated: only a bound (raycrafter #551)
            return {"zemax": theirs, "raycrafter_bound": bound} | converged
        if not np.isfinite(ours):
            return declined(sweep.notes[-1]) | {"zemax": theirs} | converged
        # as Zemax's Huygens PSF sums them: evidence only
        with equal_amplitude_rays(), object_points_swept_to(height_mm):
            equal = self.bench.wavefront_vs_field(0, max_angle_deg=largest, points=2)
        return {
            "zemax": theirs,
            "raycrafter": ours,
            "raycrafter_equal_amplitude": float(equal.strehl[0][-1 if angle_deg else 0]),
        } | converged

    def mtf(
        self,
        ours: Any,
        theirs: dict,
        cutoff_from: dict | None = None,
        compared: Any = None,
    ) -> dict[str, Any]:
        """Worst difference of an MTF at the frequencies of ``compared``, as far as Zemax's go, and
        the cutoff of Zemax's curves ``cutoff_from`` (``theirs`` if not given).

        ``compared`` is the same MTF of RayCrafter's at Zemax's frequencies
        (``mtf_at_zemax_frequencies``, raycrafter #440); ``ours``, at RayCrafter's own, if not given.

        The cutoff is read from Zemax's plotted series even where the difference is read from
        its finer printed table (``zemax_reference.mtf_to_compare``): the rules that read it
        (``mtf_cutoff``: where the curve reaches nothing, whether it still shows the cutoff,
        whether it ends on a null) were set on the series, and the table, five times finer,
        puts two samples on finite_object_distortion's null at 300 cycles/mm where the series
        puts one (a false Fail of 14.9 %, evaluation #263, #293). The cutoff is good to about
        1 %, a step of the series 0.3 to 0.5 %: the table adds nothing to it.
        """
        if not len(ours.frequency):
            return declined(ours.unavailable_reason)
        if self.afocal:
            return {"not_comparable": "Zemax's is in cycles/mrad and RayCrafter's in cycles/mm"}
        result: dict[str, Any] = {}
        if compared is None or compared is ours:
            compared = ours
        else:
            result[COMPARED_AT] = ZEMAX_FREQUENCIES
        for name in ("tangential", "sagittal"):
            frequency, values = theirs[name.capitalize()]
            inside = compared.frequency <= frequency[-1]
            at_mm = compared.frequency[inside]
            result[name] = worst(
                getattr(compared, name)[inside], np.interp(at_mm, frequency, values)
            )
            if curve_ends_early(ours) and compared.frequency[-1] < 0.99 * frequency[-1]:
                result[name] = float("nan")  # RayCrafter gives none where Zemax goes on
            result["frequencies_compared"] = int(np.sum(at_mm > 0))  # it is 1 at 0 by definition
        # Where the curve ends: a rim that cuts the cone lowers it (raycrafter #142). Both curves
        # are read by the same rule, where they reach nothing (raycrafter #391: RayCrafter's own
        # end, the cone's edge, lies about 0.2 % beyond that), and only where Zemax's still
        # shows its cutoff.
        drawn = theirs if cutoff_from is None else cutoff_from
        their_curves = [drawn["Tangential"], drawn["Sagittal"]]
        cutoff = zemax_cutoff_per_mm(their_curves)
        our_curves = [(ours.frequency, ours.tangential), (ours.frequency, ours.sagittal)]
        our_cutoff = zemax_cutoff_per_mm(our_curves) or float(ours.frequency[-1])
        if cutoff is not None and not cutoff_is_readable(their_curves, cutoff):
            result["cutoff_not_comparable"] = (
                "Zemax's curve fades into noise well before its cutoff (an aberrated pupil)"
            )
        elif cutoff is not None and (
            curve_ends_early(ours) or np.isnan([ours.tangential, ours.sagittal]).any()
        ):
            result["cutoff_not_comparable"] = ENDS_EARLY
        elif cutoff is not None and stops_on_a_null(their_curves, our_cutoff):
            result["cutoff_not_comparable"] = (
                "Zemax's table ends on a null, short of RayCrafter's cutoff, so it does not show "
                "where its curve ends (evaluation #293)"
            )
        elif cutoff is not None:
            result["cutoff_per_mm"] = {"zemax": cutoff, "raycrafter": our_cutoff}
        return result

    def field_scan(self) -> dict[str, Any]:
        """RMS spot and RMS wavefront from the axis to the largest field."""
        points = len(self.scan)
        wavefront = self.bench.wavefront_vs_field(0, max_angle_deg=self.largest, points=points)
        result: dict[str, Any] = {
            "field_deg": zemax.column(self.scan, "field_y_deg").tolist(),
            "rms_wavefront_waves": {
                "zemax": zemax.column(self.scan, "rms_wavefront_centroid_waves").tolist(),
                "raycrafter": [None] * points
                if is_not_yet_refusal(wavefront.unavailable_reason)
                else [plain(value) for value in wavefront.rms_waves[0]],
            },
        }
        if is_not_yet_refusal(wavefront.unavailable_reason):  # a row with no verdict, and why
            result["rms_wavefront_waves"]["declined"] = wavefront.unavailable_reason
        if not self.afocal:
            rms = self.bench.rms_vs_field(0, max_angle_deg=self.largest, points=points)
            result["rms_spot_mm"] = {
                "zemax": zemax.column(self.scan, "rms_spot_centroid_mm").tolist(),
                "raycrafter": np.asarray(rms.rms_radius[0]).tolist(),
            }
        return result

    def height_scan(self) -> dict[str, Any]:
        """RMS wavefront against object height from Zemax's field scan, where RMSField cannot run
        on the file (evaluation #294), compared as FTH100-1064's scan is
        (``from_zemax.compare_raycrafter``).

        RayCrafter sweeps field 0 by its chief ray's angle; Zemax's heights are turned into
        angles by the tangent rule from the largest field (``angle_of_field``: an object height
        goes as the tangent of the chief ray's angle), and its sweeps are taken on the side of
        the axis Zemax's heights are on (evaluation #319, ``object_points_swept_to``).
        Zemax's operand is 0 where a ray it needs
        cannot be traced, which is not a value (``zemax_reference.field_scan``: NaN), and it
        counts the rays its apertures stop (evaluation #72), so from the first angle where
        either program stops rays its values are left out of the comparison and kept as
        ``zemax_operand_counts_stopped_rays`` (``leave_out_stopped``).
        """
        from evaluation_tools.from_zemax.compare_raycrafter import (
            first_angle_with_stopped_rays,
            leave_out_stopped,
            zemax_clear_fields,
        )

        state = self.bench.state()
        field_angles_deg = [abs(chief_ray_angle_deg(state, field)) for field in state.fields]
        largest_deg = max(field_angles_deg)
        widest = int(np.argmax(field_angles_deg))
        rows = zemax.field_scan(self.folder / "field_scan.csv")
        heights_mm = zemax.column(rows, "field_y_mm")
        if heights_mm.min() < 0.0 < heights_mm.max():
            raise ValueError("Zemax's field scan crosses the axis: one sweep cannot follow it")
        side_mm = float(heights_mm[np.argmax(np.abs(heights_mm))])
        slope = math.tan(math.radians(largest_deg)) / abs(self.field_values[widest])
        angles_deg = np.degrees(np.arctan(slope * np.abs(heights_mm)))
        points = 10 * (len(rows) - 1) + 1  # finer, as the heights are interpolated
        with object_points_swept_to(side_mm):
            wavefront = self.bench.wavefront_vs_field(0, max_angle_deg=largest_deg, points=points)
        scan: dict[str, Any] = {
            "zemax": zemax.column(rows, "rms_wavefront_centroid_waves").tolist(),
            "raycrafter": np.interp(
                angles_deg, wavefront.angles_deg, wavefront.rms_waves[0]
            ).tolist(),
        }
        # Zemax's detailed fields: where its own rays are stopped, and where none is
        numbered = [
            (row["field"], angle, self.rays[row["field"]])
            for row, angle in zip(self.numbers, field_angles_deg, strict=True)
        ]
        stopped_at_deg = {
            number: angle for number, angle, rays in numbered if not through(rays).all()
        }
        clear = zemax_clear_fields(self.folder)
        clear_at_deg = [
            angle for number, angle, rays in numbered if number in clear and through(rays).all()
        ]
        with object_points_swept_to(side_mm):  # the vignetting, on the same side
            first_deg = first_angle_with_stopped_rays(
                stopped_at_deg, self.bench, 0, largest_deg, points, clear_at_deg
            )
        result: dict[str, Any] = {
            "field_mm": heights_mm.tolist(),
            "field_deg": angles_deg.tolist(),
            "by_height": True,
            "rms_wavefront_waves": scan,
        }
        if first_deg is not None:
            leave_out_stopped(scan, angles_deg, first_deg)
            result["first_angle_with_stopped_rays_deg"] = first_deg
        return result

    def distortion(self) -> dict[str, Any]:
        """Distortion curves and the largest of the grid."""
        ours = self.bench.distortion()
        if is_not_yet_refusal(ours.unavailable_reason):  # a row with no verdict, and why
            return declined(ours.unavailable_reason)
        grid = zemax.grid_distortion_percent(self.folder / "grid_distortion.txt")
        largest = abs(ours.max_distortion_percent)
        if ours.magnification_x is not None:
            # With a cylinder (raycrafter #401) the curve is the y-z section's alone, and only
            # the grid's points have Zemax's Grid Distortion: the largest is of the grid. A
            # design of revolution keeps the curve's and grid's largest, which matches Zemax's
            # to 1e-6 % (the grid alone misses the curve's furthest point: up to 0.018 %).
            mine = ours.grid_distortion_percent
            mine = np.abs(mine[np.isfinite(mine)])
            largest = float(mine.max()) if mine.size else float("nan")
        result: dict[str, Any] = {
            "grid_largest_percent": {"zemax": largest_size(grid), "raycrafter": largest}
        }
        if self.unit == "mm":
            x, y = self.zemax_curve("f_tan", "Distortion")
            mine = ours.height_distortion_percent
            result["height_worst_difference_percent"] = worst(mine, np.interp(ours.heights, x, y))
            return result
        for kind, mine in (("f_tan", ours.f_tan_percent), ("f_theta", ours.f_theta_percent)):
            theirs = np.interp(ours.angles_deg, *self.zemax_curve(kind, "Distortion"))
            result[f"{kind}_worst_difference_percent"] = worst(mine, theirs)
            result[f"{kind}_at_edge_percent"] = {
                "zemax": float(theirs[-1]),
                "raycrafter": float(mine[-1]),
            }
        return result

    def zemax_curve(self, kind: str, name: str) -> tuple[np.ndarray, np.ndarray]:
        """One curve of Zemax's field curvature and distortion plot (``f_tan`` or ``f_theta``)."""
        return zemax.curves(self.folder / f"field_curvature_distortion_{kind}_curves.csv")[name]

    def field_curvature(self) -> dict[str, Any]:
        """Field curvature at RayCrafter's angles (whole degrees) inside the field."""
        ours = self.bench.field_curvature()
        if not len(ours.angles):
            return declined(ours.unavailable_reason)
        inside = ours.angles <= self.largest
        result: dict[str, Any] = {"angles_deg": ours.angles[inside].tolist()}
        for name, shift, curve in (
            ("tangential", ours.tangential_shift, "Tan Shift"),
            ("sagittal", ours.sagittal_shift, "Sag Shift"),
        ):
            # Both: from the image surface to the focus, along the light. (After the one mirror of
            # the TWINKLE lenses Zemax's sign is turned; here there is none.)
            mine = shift[inside]
            theirs = self.parity * np.interp(ours.angles[inside], *self.zemax_curve("f_tan", curve))
            if not np.isfinite(mine).any() and np.allclose(theirs, 0.0):
                # A section with no power (a single cylinder's) comes to no focus: RayCrafter
                # gives no curve, Zemax 0 at every angle (raycrafter #401).
                result[name] = {"no_focus": True}
                continue
            result[name] = {
                "worst_difference_mm": worst(mine, theirs),
                "worst_difference_from_axis_mm": worst(mine - mine[0], theirs - theirs[0]),
            }
        return result

    # ------------------------------------------------------------------ figures ---
    def figures(self) -> dict[str, str]:
        """RayCrafter's own plots, with Zemax's points over them where it has them."""
        output = self.design_dir / OUTPUT
        (output / "figs").mkdir(parents=True, exist_ok=True)
        for old in (output / "figs").glob("*.png"):
            old.unlink()
        saved: dict[str, str] = {}

        def save(figure: Any, name: str) -> None:
            figure.savefig(output / "figs" / f"{name}.png", dpi=130)
            plt.close(figure)
            saved[name] = f"figs/{name}.png"

        # The bench as saved, where its scanners were stopped to compare it: the scan is drawn
        save(ray_diagram(self.bench if self.scanning is None else self.scanning), "layout")
        save(self.spots_figure(), "spots")
        if any(field.get("rays_compared") for field in self.field_results()):
            save(self.ray_differences_figure(), "ray_differences")
        if folds.project_mirrors(load_json(self.design_dir / self.record["raycrafter"])):
            save(folds.layout_views(self.bench), "layout_3d")
        if any(not through(rays).all() for rays in self.rays.values()):
            save(self.stopped_figure(), "stopped_rays")
        footprints = footprint_figures(
            self.design_dir, self.bench, footprint_entries(self.design_dir)
        )
        for name, figure in footprints.items():
            save(figure, name)
        if self.unit == "mm" and self.scan and self.has_distortion:
            save(self.height_distortion_figure(), "height_distortion")
        grid = grid_distortion_comparison_figure(self.bench, self.folder / "grid_distortion.txt")
        if grid is not None:
            save(grid, "grid_distortion")
        chessboard = image_simulation_figure(
            self.bench, zemax.reference_folder(self.design_dir) / IMAGE_SIMULATION_FOLDER
        )
        if chessboard is not None:
            save(chessboard, "image_simulation")
        if self.swept:
            self.sweep_figures(save)
        for index in range(len(self.numbers)):
            self.field_figures(index, save)
        return saved

    def sweep_figures(self, save: Any) -> None:
        """The plots against field angle."""
        angle = zemax.column(self.scan, "field_y_deg")
        if not self.afocal:
            figure = self.bench.plot("rms_vs_field", 0)
            axes = figure.axes[0]
            values = zemax.column(self.scan, "rms_spot_centroid_mm") * per_mm(axes.get_ylabel())
            axes.plot(angle, values, **ZEMAX, label="Zemax")
            widen_to_include(axes, angle, values)
            axes.legend(fontsize=8)
            save(figure, "rms_vs_field")

        figure = self.bench.plot("wavefront_vs_field", 0)
        for axes in figure.axes:
            label = axes.get_ylabel().lower()
            if "rms" in label or "wave" in label:
                values = zemax.column(self.scan, "rms_wavefront_centroid_waves")
                axes.plot(angle, values, **ZEMAX, label="Zemax")
                widen_to_include(axes, angle, values)
                axes.legend(fontsize=8)
        save(figure, "wavefront_vs_field")

        if not self.has_distortion:
            return
        figure = self.bench.plot("distortion", 0)
        axes = figure.axes[0]
        for kind, mark in (("f_tan", ZEMAX), ("f_theta", ZEMAX_SECOND)):
            x, y = self.zemax_curve(kind, "Distortion")
            across = (y, x) if "%" in axes.get_xlabel() else (x, y)
            axes.plot(across[0][::10], across[1][::10], **mark, label=f"Zemax, {kind}")
        axes.legend(fontsize=8)
        save(figure, "distortion")

        if not self.afocal and len(self.bench.field_curvature().angles):
            figure = self.bench.plot("field_curvature", 0)
            axes = figure.axes[0]
            for name, mark in (("Tan Shift", ZEMAX), ("Sag Shift", ZEMAX_SECOND)):
                x, y = self.zemax_curve("f_tan", name)
                across = field_curvature_overlay(axes, x, self.parity * y)
                axes.plot(across[0][::10], across[1][::10], **mark, label=f"Zemax, {name}")
                widen_to_include(axes, *across)
            axes.legend(fontsize=8)
            save(figure, "field_curvature")

    def field_figures(self, index: int, save: Any) -> None:
        """The two MTF plots of one field."""
        if self.afocal:
            return
        path = self.details(index) / "fft_mtf_curves.csv"
        if not path.exists():
            return
        theirs = zemax.curves(path)
        huygens_path = self.details(index) / "huygens_mtf_curves.csv"
        huygens = zemax.curves(huygens_path) if huygens_path.exists() else None
        geometric_path = self.details(index) / "geometric_mtf_curves.csv"
        geometric = zemax.curves(geometric_path) if geometric_path.exists() else None
        lit_bench, lit_index = self.diffraction_field(index)
        for kind, result in (
            ("mtf", lit_bench.mtf(lit_index)),
            ("colour_mtf", lit_bench.polychromatic_mtf(lit_index)),
        ):
            if not len(result.frequency):
                continue
            figure = lit_bench.plot(kind, lit_index)
            axes = figure.axes[0]
            exact = (
                exact_curves(self.details(index), result.frequency)
                if not is_geometric(result) and (kind == "mtf" or one_wavelength(self.bench))
                else None
            )
            plot_zemax_mtf(axes, theirs, huygens, geometric_curves=geometric, exact_curves=exact)
            axes.set_xlim(0, theirs["Tangential"][0][-1])
            legend_below(figure, axes)
            save(figure, f"{kind}_field_{index + 1}")

    def drawn_points(self, index: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The rays one field's spot figure draws, the same pupil points in both programs.

        Zemax's rings can be many (96 rings are 28 000 dots a field, which hide each other), so
        only the points of a coarser hexapolar pattern of at most ``DRAWN_RINGS`` rings are
        drawn. Both programs' rays are chosen by their point of Zemax's pattern, so the same
        pupil points are drawn in each. The numbers and the rows use every ray.

        Returns
        -------
        drawn_x, drawn_y : numpy.ndarray
            RayCrafter's drawn rays at the image (mm, absolute).
        kept : numpy.ndarray of bool
            Which of Zemax's rays are drawn: those that get through at a drawn point.
        """
        rings = self.zemax_rings()
        pattern_size = 1 + 3 * rings * (rings + 1)
        coarse = coarse_pattern(rings)
        traced = self.rays[self.numbers[index]["field"]]
        spot = self.spots()[index]
        ours = drawn_rays(spot)
        zemax_kept = through(traced) & coarse[: len(traced["px"])]
        if not len(ours):
            return ours[:, 0], ours[:, 1], zemax_kept
        if len(ours) == pattern_size:
            point_of_ray = np.arange(pattern_size)
        elif spot.pattern_rays_through != len(spot.x) or pattern_size * len(ours) > MAX_PLACING:
            # A refitted pattern has no points of Zemax's, and placing a huge one is too slow:
            # draw about as many of RayCrafter's rays, evenly through its own order.
            every = max(1, round(len(ours) / max(1, coarse.sum())))
            return ours[::every, 0], ours[::every, 1], zemax_kept
        else:
            # Some of RayCrafter's points are stopped: find which ones got through.
            pairs = [(point, point) for point in range(pattern_size)]
            x, y = rays_on_image(traced, self.afocal)
            slope_x, slope_y = geometric_slopes(traced, self.system)
            theirs = np.column_stack([x, y, self.parity * slope_x, self.parity * slope_y])
            point_of_ray = np.array(
                place_survivors(pairs, pattern_size, ours, theirs, through(traced)), dtype=int
            )
        drawn = coarse[point_of_ray]
        return ours[drawn, 0], ours[drawn, 1], zemax_kept

    def spots_figure(self) -> Any:
        """Spot diagrams about the chief ray: RayCrafter's rays and Zemax's on the image plane."""
        count = len(self.numbers)
        columns = min(count, 3)  # more in one row would be too small to read on the page
        rows = math.ceil(count / columns)
        figure, all_axes = plt.subplots(
            rows, columns, figsize=(3.6 * columns, 3.6 * rows), squeeze=False
        )
        for axes in all_axes.flat[count:]:
            axes.set_axis_off()
        for index, axes in enumerate(all_axes.flat[:count]):
            # About RayCrafter's chief ray, not its first drawn ray: a field may have no drawn
            # ray at the image, or a first one that is not the chief ray.
            drawn_x, drawn_y, kept = self.drawn_points(index)
            chief_x_mm, chief_y_mm = self.chief_ray_mm(index)
            rays = self.rays[self.numbers[index]["field"]]
            x, y = rays_on_image(rays, self.afocal)
            axes.plot(
                1000 * (x[kept] - x[0]),
                1000 * (y[kept] - y[0]),
                **ZEMAX_SPOT_MARKS,
                label="Zemax",
            )
            axes.plot(
                1000 * (drawn_x - chief_x_mm),
                1000 * (drawn_y - chief_y_mm),
                **RAYCRAFTER_SPOT_MARKS,
                label="RayCrafter",
            )
            axes.set_title(f"{self.field_values[index]:g} {self.unit}", fontsize=10)
            axes.set_xlabel("x (µm)")
            axes.set_aspect("equal", adjustable="datalim")
            axes.grid(color="#e5e5e5", lw=0.8)
        for first in all_axes[:, 0]:
            first.set_ylabel("y (µm)")
        # One legend below all panels, so it covers no dots; it names every colour drawn.
        handles, labels = all_axes[0][0].get_legend_handles_labels()
        figure.legend(
            handles, labels, loc="lower center", ncol=len(labels), fontsize=10, markerscale=2.5
        )
        figure.tight_layout(rect=(0, 0.5 / (3.6 * rows) + 0.02, 1, 1))
        return figure

    def stopped_figure(self) -> Any:
        """The pupil of each field: which of Zemax's rays get through, and how many of
        RayCrafter's pattern."""
        count = len(self.numbers)
        figure, all_axes = plt.subplots(1, count, figsize=(3.2 * count, 3.4), squeeze=False)
        for index, axes in enumerate(all_axes[0]):
            rays = self.rays[self.numbers[index]["field"]]
            kept = through(rays)
            for chosen, color, label in (
                (kept, "#0f766e", "through"),
                (~kept, "#c2410c", "stopped"),
            ):
                axes.plot(
                    rays["px"][chosen], rays["py"][chosen], ".", color=color, ms=3, label=label
                )
            axes.set_title(f"{self.field_values[index]:g} {self.unit}", fontsize=10)
            axes.set_xlabel("pupil x")
            axes.set_aspect("equal")
        all_axes[0][0].set_ylabel("pupil y")
        all_axes[0][-1].legend(fontsize=8, title="Zemax")
        figure.tight_layout()
        return figure

    def height_distortion_figure(self) -> Any:
        """Distortion against object height: RayCrafter's curve and Zemax's points."""
        ours = self.bench.distortion()
        figure, axes = plt.subplots(figsize=(6.5, 3.8))
        axes.plot(
            ours.heights,
            ours.height_distortion_percent,
            color=RAYCRAFTER_COLOUR,
            label="RayCrafter",
        )
        x, y = self.zemax_curve("f_tan", "Distortion")
        axes.plot(x[::5], y[::5], **ZEMAX, label="Zemax")
        axes.set_xlabel("Object height (mm)")
        axes.set_ylabel("Distortion (%)")
        axes.grid(color="#e5e5e5", lw=0.8)
        axes.legend(fontsize=8)
        figure.tight_layout()
        return figure

    def ray_differences_figure(self) -> Any:
        """Worst difference of the paired rays against field, position and slope, at the fields
        where rays are paired."""
        fields = [
            (value, field)
            for value, field in zip(self.field_values, self.field_results())
            if field.get("rays_compared")
        ]
        figure, axes = plt.subplots(figsize=(6.5, 3.6))
        for key, mark, label in (
            ("ray_position_worst_difference_mm", "o", "position (mm)"),
            ("ray_slope_worst_difference", "s", "slope"),
        ):
            values = np.maximum([field[key] for _, field in fields], 1e-17)
            axes.semilogy([value for value, _ in fields], values, mark, label=label)
        axes.set_xlabel(f"Field ({self.unit})")
        axes.set_ylabel("Worst |RayCrafter - Zemax|")
        axes.grid(color="#e5e5e5", lw=0.8)
        axes.legend(fontsize=8)
        figure.tight_layout()
        return figure


def legend_below(figure: Any, axes: Any) -> None:
    """Put a plot's legend under it, in a figure made taller for it: ten entries inside the axes
    cover the curves."""
    width_in, height_in = figure.get_size_inches()
    entries = len(axes.get_legend_handles_labels()[0])
    legend_in = 0.35 + 0.2 * math.ceil(entries / 2)  # two columns
    if axes.get_legend():
        axes.get_legend().remove()
    figure.set_size_inches(width_in, height_in + legend_in)
    legend = figure.legend(
        *axes.get_legend_handles_labels(), loc="lower center", ncol=2, fontsize=8
    )
    room = 0.98 * figure.bbox.width / legend.get_window_extent().width
    for text in legend.get_texts() if room < 1 else ():  # a long entry: smaller, not cut off
        text.set_fontsize(8 * room)
    figure.tight_layout(rect=(0, legend_in / (height_in + legend_in), 1, 1))


def write_readme(design_dir: Path, figures: dict[str, str]) -> None:
    """List every file of the analysis."""
    lines = [
        f"# RayCrafter analysis: {design_dir.name}",
        "",
        "RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` "
        "project, against our Zemax run of the `.zmx` exported from it. "
        "Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax "
        f"{design_dir.name}`.",
        "",
        "| File | What it is |",
        "|---|---|",
        "| `zemax_comparison.json` | Versions, and every number beside Zemax's |",
        "| `figs/layout.png` | RayCrafter's ray diagram |",
        "| `figs/spots.png` | Spot diagrams about the chief ray, both programs |",
        "| `figs/ray_differences.png` | Rays both traced: worst difference at the image |",
    ]
    if "ray_differences" not in figures:  # rays not paired (``cut_beam``, or a rim that cuts)
        lines = [line for line in lines if "ray_differences" not in line]
    if "spots" not in figures:  # a light guide has no spot diagram
        lines = [line for line in lines if "figs/spots.png" not in line]
    rest = [name for name in figures if name not in ("layout", "spots", "ray_differences")]
    other = {
        "layout_3d": "RayCrafter's 3D scene from three sides",
        "stopped_rays": "The pupil: which rays get through",
        "light_guide_image": "Where a sample of the rays land on the image surface, both programs",
        "height_distortion": "Distortion against object height, both programs",
        "grid_distortion": "Image of a grid, both programs, and the difference in distortion",
        "image_simulation": "A chessboard imaged by RayCrafter and by Zemax (three ways)",
        "strehl_zemax_spread": "Strehl ratio against field: each of Zemax's own numbers, the band "
        "between them, and RayCrafter's",
    }
    plot = "RayCrafter's own plot, with Zemax's points over it"
    lines += [f"| `{figures[name]}` | {other.get(name, plot)} |" for name in rest]
    if (design_dir / OUTPUT / "wave_check.json").exists():
        lines.append("| `wave_check.json` | Written by `from_raycrafter/diesel2p_wave_check.py` |")
    if (design_dir / OUTPUT / "predictions_check.json").exists():
        written_by = PREDICTIONS_WRITTEN_BY.get(design_dir.name, "instrument_check.py")
        lines.append(
            "| `predictions_check.json` | Zemax against the numbers predicted before its run, "
            f"written by `from_raycrafter/{written_by}` |"
        )
    if (design_dir / OUTPUT / "scan_positions_check.json").exists():
        lines.append(
            "| `scan_positions_check.json` | Strehl ratio and RMS wavefront at every scan position, both "
            "programs' and a plain trace's, written by `from_raycrafter/scan_positions_check.py` |"
        )
    if (design_dir / OUTPUT / "causes_check.json").exists():
        lines.append(
            "| `causes_check.json` | Why some numbers differ from Zemax's, each cause put to a "
            "test by `from_raycrafter/instrument_causes.py` |"
        )
    path = design_dir / OUTPUT / "README.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_refused(design_dir: Path) -> Path:
    """The comparison of a file Zemax refuses: its message, and RayCrafter's ray diagram."""
    results = refused_results(design_dir)  # first: it stops if the log does not hold the message
    output = design_dir / OUTPUT
    (output / "figs").mkdir(parents=True, exist_ok=True)
    for old in (output / "figs").glob("*.png"):
        old.unlink()
    bench = Bench(empty=True)
    bench.load_project(design_dir / load_json(design_dir / RECORD_FILE)["raycrafter"])
    figure = ray_diagram(bench)
    figure.savefig(output / "figs" / "layout.png", dpi=130)
    plt.close(figure)
    results["figs"] = {"layout": "figs/layout.png"}
    path = output / COMPARISON
    path.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    write_readme(design_dir, results["figs"])
    return path


def compare_design(design_dir: Path) -> Path:
    """Compare one design; return the file written."""
    problems = record_problems(design_dir)
    if zemax_output_is_stale(design_dir):
        problems.append("the Zemax output is of another export")
    if problems:
        raise SystemExit(f"{design_dir.name}: " + "; ".join(problems))
    if refused_by_zemax(zemax.reference_folder(design_dir)):
        return write_refused(design_dir)
    # Imported here: ``cut_beam`` and ``light_guide_throughput`` build on this module.
    from evaluation_tools.from_raycrafter import cut_beam, light_guide_throughput

    settings = cut_beam.cut_beam_settings(design_dir)
    guide_settings = light_guide_throughput.light_guide_settings(design_dir)
    if guide_settings is not None:  # a fibre end: its throughput, by a count of Zemax's rays
        comparison = light_guide_throughput.LightGuideComparison(design_dir, guide_settings)
    elif settings is None:
        comparison = Comparison(design_dir)
    else:
        comparison = cut_beam.CutBeamComparison(design_dir, settings)
    (design_dir / OUTPUT).mkdir(exist_ok=True)
    results = comparison.results()
    results["figs"] = comparison.figures()
    # Where Zemax's own Strehl numbers disagree, a plot of all of them with RayCrafter's.
    results["figs"] |= strehl_spread_figure(
        [
            (field["field"], field["strehl"])
            for field in results["fields"]
            if isinstance(field.get("strehl"), dict)
        ],
        results["field_unit"],
        f"{design_dir.name}: Strehl ratio, every Zemax number",
        design_dir / OUTPUT,
    )
    path = design_dir / OUTPUT / COMPARISON
    path.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    write_readme(design_dir, results["figs"])
    return path


def main() -> None:
    """Run the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("designs", nargs="*", help="design folders; every one if none is named")
    options = parser.parse_args()
    warnings.filterwarnings("ignore")
    for design_dir in design_folders_made_in_raycrafter():
        if options.designs and design_dir.name not in options.designs:
            continue
        if not (zemax.reference_folder(design_dir) / "run.json").exists():
            print(f"{design_dir.name}: Zemax has not been run")
            continue
        print("wrote", compare_design(design_dir))
        for folder in replaced_runs(design_dir):  # the new run is in and compared
            if remove_if_in_git(folder):
                print(f"removed superseded/{folder.name} (git has it)")


if __name__ == "__main__":
    main()
