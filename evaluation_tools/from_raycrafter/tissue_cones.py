"""The rays of a tissue phantom's emitter: its surface in Zemax's file, and its cones of light.

RayCrafter launches these rays where they leave the tissue, so the tissue is no element of the
project. The file has the object inside it, with a flat surface at its top where another medium
is above it: ``tissue_top_surface`` says from the project alone what that surface must be, so
that it is compared like any other.

The cones are about the axis, a telecentric object space. RayCrafter spreads the rays evenly in
the sine of their angle (as an objective fills its back aperture), Zemax in the tangent. So
Zemax's ray at 0.1 of the pupil is not RayCrafter's ray at 0.1. ``same_rays`` compares RayCrafter
with Zemax ray for ray, RayCrafter's launched at the angles of an even spread in the tangent.
Those rays are launched here, not by the analyses whose numbers the page scores, so it also checks
that launched evenly in the sine they give RayCrafter's own numbers. Without that, a fault of an
analysis (its image plane, say) would pass for the difference in spread.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core import project_file
from raycrafter.core.analysis import transmitted
from raycrafter.core.media import medium_index
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_rays, trace_rays
from raycrafter.core.state import ObjectPoint, OpticalState
from raycrafter.core.zmx_emitter_points import SAME_INDEX

from evaluation_tools.differences import worst_absolute
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_raycrafter.spot_convergence import (
    pupil_quadrature,
    ray_fan_at_pupil_points,
)
from evaluation_tools.from_zemax import zemax_reference as zemax

SAME_RAYS = "rays_even_in_the_tangent"  # the key of ``same_rays`` in a field's results


def _point_in_tissue(state: OpticalState, index: int | None = None) -> ObjectPoint | None:
    """A field (the selected one if no index is given) if it starts inside a tissue phantom."""
    point = state.selected_field if index is None else state.fields[index]
    return point if isinstance(point, ObjectPoint) and point.in_tissue is not None else None


def tissue_state(project: dict) -> OpticalState | None:
    """The project's design if its light starts inside a tissue phantom, else None."""
    if not project.get("tissue_phantom") or not project.get("emitter"):
        return None
    state = project_file.project_from_dict(project)
    return state if _point_in_tissue(state) else None


def index_above_tissue(state: OpticalState) -> float:
    """RayCrafter's index of what is above the tissue, at the source plane."""
    return medium_index(state.medium_at_source(), state.selected_field.wavelength_nm)


def object_depth_mm(project: dict) -> float | None:
    """How far the object must be in front of the file's first surface (mm), for a design whose
    light starts in a tissue phantom, else None: the emitter's depth, and under a coverslip also
    the tissue between the source plane and the glass."""
    state = tissue_state(project)
    if state is None:
        return None
    depth_mm = state.selected_field.in_tissue.depth_mm
    if tissue_top_surface(project) is None:
        depth_mm += state.first_surface_z() - state.source_z
    return depth_mm


def tissue_top_surface(project: dict) -> dict[str, Any] | None:
    """The flat surface the file must have at the tissue's top, as a row of
    ``compare_zemax.project_surfaces``; None if the light starts in no tissue, or if the tissue
    reaches the first element (a coverslip on it), where the file needs none."""
    state = tissue_state(project)
    if state is None:
        return None
    if abs(index_above_tissue(state) - state.selected_field.in_tissue.index) <= SAME_INDEX:
        return None
    medium = state.medium_at_source()
    return {
        "radius_mm": None,
        "x_radius_mm": None,
        "thickness_mm": state.first_surface_z() - state.source_z,
        "material": "" if medium.lower() == "air" else medium,
        "conic": 0.0,
        "semi_diameter_mm": None,  # it has no edge; Zemax's is worked out from the beam
        "rectangle_half_mm": None,
    }


def tissue_indices(project: dict, system: dict) -> list[dict[str, Any]] | None:
    """The media on the two sides of the tissue's top, RayCrafter's index beside Zemax's; None if
    the file has no such surface."""
    if tissue_top_surface(project) is None:
        return None
    state = tissue_state(project)
    tissue, above = system["surfaces"][:2]
    return [
        {
            "glass": f"{tissue['material']} (object medium)",
            "zemax": tissue["index"],
            "raycrafter": state.selected_field.in_tissue.index,
        },
        {
            "glass": f"{above['material'] or 'air'} (above the tissue)",
            "zemax": above["index"],
            "raycrafter": index_above_tissue(state),
        },
    ]


def even_in_the_tangent(pupil: np.ndarray, sine: float) -> np.ndarray:
    """How far from the middle, in an even spread in the sine, the ray is that an even spread in
    the tangent has at ``pupil`` (both are 1 at the edge ray, whose sine is ``sine``)."""
    tangent = np.asarray(pupil, dtype=float) * sine / math.sqrt(1.0 - sine**2)
    return tangent / np.sqrt(1.0 + tangent**2) / sine


def rms_spot_mm(rays: np.ndarray, weight: np.ndarray, offsets_mm: np.ndarray) -> np.ndarray:
    """RMS spot radius (mm) about the centroid with a flat image moved by each offset, of rays
    given as x, y (mm), dx/dz, dy/dz, ``weight`` adding up to 1."""
    places = rays[None, :, :2] + np.asarray(offsets_mm)[:, None, None] * rays[None, :, 2:]
    centroids = np.einsum("r,ora->oa", weight, places)[:, None, :]
    return np.sqrt(np.einsum("r,ora->o", weight, (places - centroids) ** 2))


def applies(bench: Bench, index: int, system: dict) -> bool:
    """Whether a field is such a cone about the axis in both programs."""
    point = _point_in_tissue(bench.state(), index)
    return bool(
        point
        and point.in_tissue.cone_about_axis
        and system.get("telecentric_object_space") is True
        and system["aperture_type"] == "ObjectSpaceNA"
    )


def same_rays(
    bench: Bench,
    index: int,
    traced: dict[str, np.ndarray],
    theirs: np.ndarray,
    fan_path: Path,
    focus: dict[str, Any] | None,
    drawn: np.ndarray | None,
) -> dict[str, Any]:
    """RayCrafter's rays launched evenly in the tangent, against Zemax's rays of the same points.

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    index : int
        The field.
    traced : dict
        Zemax's rays of the field (``rays_at_image.csv``).
    theirs : numpy.ndarray
        ``(n, 4)``: x, y (mm), dx/dz, dy/dz of each of them.
    fan_path : pathlib.Path
        Zemax's ``ray_fan_curves.csv`` of the field.
    focus : dict, optional
        The RMS spot against focus as compared (``image_rays.through_focus_against_curve``).
    drawn : numpy.ndarray, optional
        ``(n, 4)``: the rays of RayCrafter's spot diagram (``image_rays.drawn_rays``), where they
        were compared with Zemax's one by one.

    Returns
    -------
    dict
        ``rays_compared``; ``rays_differ``, how many get through in one program only;
        ``position_worst_mm``; ``slope_worst``; ``ray_fan_worst_mm``; and ``through_focus`` as
        ``image_rays.through_focus_against_curve`` has it. How far RayCrafter's own numbers are
        from the same rays launched evenly in the sine: ``reported_position_worst_mm``,
        ``reported_slope_worst`` (NaN if not the same number of rays) and
        ``through_focus["reported_worst_mm"]``.
    """
    state = bench.state()
    point = _point_in_tissue(state, index)
    sine = point.numerical_aperture / point.in_tissue.index
    optic = build_optic(state)

    def launched(
        pupil_x: np.ndarray, pupil_y: np.ndarray, in_the_sine: bool = False
    ) -> tuple[np.ndarray, np.ndarray]:
        """The rays at these points of an even spread in the tangent (or in the sine, as
        RayCrafter's analyses launch them), and which get through."""
        radius = np.hypot(pupil_x, pupil_y)
        inward = np.ones_like(radius)
        if not in_the_sine:
            np.divide(even_in_the_tangent(radius, sine), radius, out=inward, where=radius > 0)
        rays = trace_rays(
            optic, launch_rays(state, point, optic, pupil_x * inward, pupil_y * inward)
        )
        x, y, along_x, along_y, along_z = (
            np.asarray(each, dtype=float) for each in (rays.x, rays.y, rays.L, rays.M, rays.N)
        )
        lit = np.asarray(transmitted(rays), dtype=bool)
        return np.column_stack([x, y, along_x / along_z, along_y / along_z]), lit

    ours, lit = launched(traced["px"], traced["py"])
    theirs_lit = through(traced)
    both = lit & theirs_lit
    apart = ours[both] - theirs[both]
    fans = zemax.curves(fan_path)
    fan_differences = []
    for name in ("Tangential", "Sagittal"):
        pupil, values = next(curve for key, curve in fans.items() if key.startswith(name))
        mapped = np.sign(pupil) * even_in_the_tangent(np.abs(pupil), sine)
        errors = ray_fan_at_pupil_points(bench, index, mapped, sagittal=name == "Sagittal")
        fan_differences.append(worst_absolute(errors, values / 1000))
    found: dict[str, Any] = {
        "rays_compared": int(both.sum()),
        "rays_differ": int((lit != theirs_lit).sum()),
        "position_worst_mm": float(np.hypot(apart[:, 0], apart[:, 1]).max()),
        "slope_worst": float(np.hypot(apart[:, 2], apart[:, 3]).max()),
        "ray_fan_worst_mm": float(max(fan_differences)),
    }
    if drawn is not None:
        own, own_lit = launched(traced["px"], traced["py"], in_the_sine=True)
        apart = own[own_lit] - drawn if len(drawn) == own_lit.sum() else np.full((1, 4), np.nan)
        found["reported_position_worst_mm"] = float(np.hypot(apart[:, 0], apart[:, 1]).max())
        found["reported_slope_worst"] = float(np.hypot(apart[:, 2], apart[:, 3]).max())
    if focus is not None:
        pupil_x, pupil_y, weight = pupil_quadrature()
        rays, _ = launched(pupil_x, pupil_y)
        own, _ = launched(pupil_x, pupil_y, in_the_sine=True)
        offsets_mm = np.array(focus["offset_mm"])
        found["through_focus"] = {
            "offset_mm": focus["offset_mm"],
            "zemax_mm": focus["zemax_mm"],
            "raycrafter_mm": rms_spot_mm(rays, weight, offsets_mm).tolist(),
            "reported_worst_mm": worst_absolute(
                rms_spot_mm(own, weight, offsets_mm), focus["raycrafter_mm"]
            ),
        }
    return found
