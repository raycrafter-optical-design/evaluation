"""Run Optiland's analyses on the SMOD4.5 scan system, and write figures and ``results.json``.

Usage::

    uv run python -m evaluation_tools.from_zemax.analyze_smod45 designs/from_zemax/SMOD4.5

Outputs go to ``<design>/optiland_analysis/`` (figures in ``figs/``, numbers in
``results.json`` and three CSVs). This is SMOD4.5's own analysis, made before the generic one
(``analyze_zmx.py``); the comparison with our own Zemax run is ``compare_optiland.py``.

The system is loaded twice: **folded**, as in the Zemax file (with the thin-lens patch of
``load_system``), and **unfolded**, with the fold mirror replaced by straight propagation, which
is optically the same but lets Optiland's paraxial engine (pupils, focal length, distortion) run.
"""

from __future__ import annotations

import json
import re
import sys
import time
import traceback
from collections.abc import Callable
from importlib import metadata
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.spatial import ConvexHull

from evaluation_tools.from_zemax import optiland_output
from evaluation_tools.from_zemax.export_3d import export_3d
from evaluation_tools.from_zemax.load_system import load
from evaluation_tools.from_zemax.optiland_output import image_na, local_xy, save, to_np
from evaluation_tools.plot_style import OPTILAND_COLOUR, OPTILAND_SPOT_MARKS

# Optiland's index of the objective's back aperture (Zemax surface 21, a paraxial lens of
# f = 12.5 mm). Optiland folds Zemax's two coordinate breaks into their neighbours, so its
# indices run up to two behind Zemax's.
BACK_APERTURE = 19
ZEMAX_COORDINATE_BREAKS = (17, 19)
ZEMAX_SURFACE_COUNT = 23
WAVELENGTH_COLOURS = {0.85: "#1f77b4", 0.94: "#2ca02c", 1.1: "#d62728"}
# The back aperture's semi-diameter in the Zemax file (DIAM of surface 21), mm.
ZEMAX_BACK_APERTURE_SEMI_DIAMETER_MM = 10.0
# RMS wavefront error of a Strehl ratio of 0.8 (Maréchal): λ/14.
MARECHAL_LIMIT_WAVES = 0.0716


def max_field_deg(op: Any) -> float:
    """The largest field angle of the system (degrees); fields are in y only."""
    return float(max(abs(field.y) for field in op.fields.fields))


def wavelengths_um(op: Any) -> list[float]:
    """The system's wavelengths (µm)."""
    return [wavelength.value for wavelength in op.wavelengths.wavelengths]


# --------------------------------------------------------------------- data ---
def zemax_surface_comments(path: Path) -> dict[int, str]:
    """The comment (COMM) of each surface of a Zemax file, by Zemax surface number."""
    comments, surface_number = {}, None
    for line in path.read_text(encoding="utf-16").splitlines():
        surface = re.match(r"SURF (\d+)", line)
        if surface:
            surface_number = int(surface.group(1))
        comment = re.match(r"\s+COMM (.*)", line)
        if comment and surface_number is not None:
            comments[surface_number] = comment.group(1).strip()
    return comments


def lens_table(op: Any) -> list[dict]:
    """The prescription, with Zemax's comments put back (Optiland drops COMM).

    Optiland folds the two coordinate breaks (Zemax surfaces 17 and 19) into the neighbouring
    surfaces' coordinate systems, so its indices run up to two behind Zemax's.
    """
    comments = zemax_surface_comments(optiland_output.ZMX_SOURCE)
    zemax_numbers = [
        number for number in range(ZEMAX_SURFACE_COUNT) if number not in ZEMAX_COORDINATE_BREAKS
    ]
    wavelengths = wavelengths_um(op)
    rows = []
    for index, surface in enumerate(op.surfaces):
        geometry = surface.geometry
        radius = float(to_np(getattr(geometry, "radius", np.inf)))
        material = surface.material_post
        material_name = getattr(material, "name", None) or type(material).__name__.replace(
            "Material", ""
        )
        if material_name in ("Ideal", "IdealMaterial"):
            material_name = "Air"
        interaction = surface.interaction_model
        if interaction.is_reflective:
            material_name = "MIRROR"
        try:
            indices = [
                round(float(to_np(material.n(wavelength)).ravel()[0]), 5)
                for wavelength in wavelengths
            ]
        except Exception:  # noqa: BLE001  (a material with no index, e.g. a mirror)
            indices = None
        if type(interaction).__name__ == "ThinLensInteractionModel":
            kind = f"Paraxial f={float(interaction.f):g}"
        elif interaction.is_reflective:
            kind = "Mirror"
        else:
            kind = type(geometry).__name__.replace("Geometry", "")
        zemax_number = zemax_numbers[index]
        rows.append(
            {
                "optiland": index,
                "zemax": zemax_number,
                "comment": comments.get(zemax_number, ""),
                "type": kind,
                "radius": None if not np.isfinite(radius) else round(radius, 3),
                "material": material_name,
                "n": indices,
                "semi_ap": round(float(to_np(surface.semi_aperture)), 3)
                if surface.semi_aperture is not None
                else None,
                "stop": bool(getattr(surface, "is_stop", False)),
            }
        )
    # Thickness: the signed axial spacing to the next surface, from the prescription.
    for index, row in enumerate(rows[:-1]):
        thickness = float(to_np(op.surfaces.get_thickness(index)).ravel()[0])
        row["thickness"] = round(thickness, 4) if np.isfinite(thickness) else None
    return rows


# ------------------------------------------------------------------ analyses --
def layout(op: Any, results: dict) -> None:
    """Two layout drawings: the whole system, and the end (fold mirror, objective, focus)."""
    figure, _ = op.draw(
        fields="all", wavelengths="primary", num_rays=5, figsize=(14, 5), show=False
    )
    results["figs"]["layout_yz"] = save(figure, "layout_yz")
    figure, _ = op.draw(
        fields="all",
        wavelengths="primary",
        num_rays=7,
        figsize=(8, 6),
        show=False,
        xlim=(440, 520),
        ylim=(-15, 175),
    )
    results["figs"]["layout_fold"] = save(figure, "layout_fold")


def back_aperture_footprint(op: Any, results: dict) -> None:
    """The beam on the objective's back aperture: footprints, pupil walk, and the galvo image.

    A scan system should image the galvo onto the back aperture, so that the beam stays put
    there while it scans. The three parts check that.
    """
    footprints = footprint_outlines(op, results)
    walk = pupil_walk_and_galvo_image(op, results)
    results["ba"] = {"footprint": footprints, **walk}


def footprint_outlines(op: Any, results: dict) -> dict[str, list[dict]]:
    """Outline and centroid of the footprint on the back aperture, every field and wavelength."""
    wavelengths = wavelengths_um(op)
    largest_field_deg = max_field_deg(op)
    relative_fields = [-1, -0.7, -0.35, 0, 0.35, 0.7, 1]
    colour_map = plt.get_cmap("viridis")

    def field_colour(position: int) -> Any:
        return colour_map(position / (len(relative_fields) - 1))

    figure, all_axes = plt.subplots(
        1, len(wavelengths), figsize=(5 * len(wavelengths), 5), sharey=True
    )
    footprints = {}
    for axes, wavelength in zip(all_axes, wavelengths):
        rows = []
        for position, relative_field in enumerate(relative_fields):
            op.trace(0, relative_field, wavelength, 1500, "uniform")
            x, y = local_xy(op, BACK_APERTURE)
            traced = np.isfinite(x) & np.isfinite(y)
            hull = ConvexHull(np.c_[x[traced], y[traced]])
            outline = np.r_[hull.vertices, hull.vertices[:1]]
            axes.plot(x[traced][outline], y[traced][outline], color=field_colour(position), lw=1.3)
            distance_from_centroid = np.hypot(x - x.mean(), y - y.mean())
            rows.append(
                {
                    "Hy": relative_field,
                    "deg": relative_field * largest_field_deg,
                    "cx": x.mean(),
                    "cy": y.mean(),
                    "radius": distance_from_centroid.max(),
                    "max_r_from_axis": np.hypot(x, y).max(),
                }
            )
        for position, row in enumerate(rows):
            axes.plot(row["cx"], row["cy"], "+", color=field_colour(position), ms=10)
        angle = np.linspace(0, 2 * np.pi, 400)
        semi_diameter = ZEMAX_BACK_APERTURE_SEMI_DIAMETER_MM
        axes.plot(
            semi_diameter * np.cos(angle),
            semi_diameter * np.sin(angle),
            "k--",
            lw=1,
            label=f"Back aperture Ø{2 * semi_diameter:g} mm (Zemax DIAM)",
        )
        axes.set_aspect("equal")
        axes.set_title(f"λ = {wavelength} µm")
        axes.set_xlabel("x (mm)")
        axes.grid(alpha=0.3)
        footprints[str(wavelength)] = rows
    all_axes[0].set_ylabel("y (mm)")
    all_axes[0].legend(loc="lower left", fontsize=8)
    scale = plt.cm.ScalarMappable(
        cmap=colour_map, norm=plt.Normalize(-largest_field_deg, largest_field_deg)
    )
    figure.colorbar(scale, ax=all_axes, label="Scan angle (deg)", shrink=0.8)
    figure.suptitle("Beam footprint outlines on objective back aperture (+ = centroid)")
    results["figs"]["ba_footprint"] = save(figure, "ba_footprint")
    return footprints


def pupil_walk_and_galvo_image(op: Any, results: dict) -> dict[str, dict]:
    """How far the footprint's centroid walks with scan angle, and where the galvo is imaged.

    The galvo (the stop) is imaged where the chief rays cross the axis; its distance from the
    back aperture is found from each chief ray's height and direction there.
    """
    wavelengths = wavelengths_um(op)
    largest_field_deg = max_field_deg(op)
    figure, (walk_axes, image_axes) = plt.subplots(1, 2, figsize=(12, 4.2))

    relative_fields = np.linspace(0, 1, 21)
    walks = {}
    for wavelength in wavelengths:
        centroid_y = []
        for relative_field in relative_fields:
            op.trace(0, relative_field, wavelength, 800, "uniform")
            _, y = local_xy(op, BACK_APERTURE)
            centroid_y.append(y.mean())
        centroid_y = np.array(centroid_y)
        walk_axes.plot(
            relative_fields * largest_field_deg,
            centroid_y,
            "-o",
            ms=3,
            color=WAVELENGTH_COLOURS.get(wavelength),
            label=f"{wavelength} µm",
        )
        walks[str(wavelength)] = {
            "deg": (relative_fields * largest_field_deg).tolist(),
            "walk_mm": centroid_y.tolist(),
        }
    walk_axes.set_xlabel("Scan angle (deg)")
    walk_axes.set_ylabel("Footprint centroid shift on BA (mm)")
    walk_axes.set_title("Pupil walk at the back aperture (0 = perfectly conjugate)")
    walk_axes.grid(alpha=0.3)
    walk_axes.legend()

    chief_fields = np.linspace(0.1, 1, 10)
    image_offsets = {}
    for wavelength in wavelengths:
        offsets_mm = [
            galvo_image_offset_mm(op, relative_field, wavelength) for relative_field in chief_fields
        ]
        image_offsets[str(wavelength)] = float(np.median(offsets_mm))
        image_axes.plot(
            chief_fields * largest_field_deg,
            offsets_mm,
            "-o",
            ms=3,
            color=WAVELENGTH_COLOURS.get(wavelength),
            label=f"{wavelength} µm",
        )
    image_axes.axhline(0, color="k", lw=0.8)
    image_axes.set_xlabel("Scan angle (deg)")
    image_axes.set_ylabel("Axial position of galvo image\nrelative to BA (mm)")
    image_axes.set_title("Where the chief rays cross the axis")
    image_axes.grid(alpha=0.3)
    image_axes.legend()
    figure.tight_layout()
    results["figs"]["ba_conjugation"] = save(figure, "ba_conjugation")
    return {"walk": walks, "galvo_image_offset_mm": image_offsets}


def galvo_image_offset_mm(op: Any, relative_field: float, wavelength: float) -> float:
    """Where one chief ray crosses the axis, along the back aperture's axis (mm; positive
    towards the objective and sample)."""
    op.trace_generic(0, relative_field, 0, 0, wavelength)
    # The ray's direction as it reaches the back aperture is that leaving the surface before
    # (Zemax 20, the underside of the flip cube).
    before = op.surfaces[BACK_APERTURE - 1]
    direction_global = np.array([to_np(before.L)[0], to_np(before.M)[0], to_np(before.N)[0]])
    _, height = local_xy(op, BACK_APERTURE)
    rotation = to_np(op.surfaces[BACK_APERTURE].geometry.cs.get_rotation_matrix())
    direction = direction_global @ rotation  # in the back aperture's own axes
    slope = direction[1] / direction[2]
    return float(-height[0] / slope * np.sign(direction[2]))


def zemax_comparison_numbers(op: Any, results: dict) -> None:
    """The numbers Zemax prints on its footprint diagrams, for comparison.

    Zemax uses a 60-ring hexapolar pupil, every wavelength and the five fields 0, 5, 6.5, 7 and
    10 degrees.
    """
    wavelengths = wavelengths_um(op)
    largest_field_deg = max_field_deg(op)
    primary = results["primary_um"]
    zemax_fields_deg = [0.0, 5.0, 6.5, 7.0, 10.0]
    aperture_x, aperture_y, image_x, image_y = [], [], [], []
    for field_deg in zemax_fields_deg:
        for wavelength in wavelengths:
            op.trace(0, field_deg / largest_field_deg, wavelength, 60, "hexapolar")
            x, y = local_xy(op, BACK_APERTURE)
            aperture_x.append(x)
            aperture_y.append(y)
            if wavelength == primary:
                x, y = local_xy(op, len(op.surfaces) - 1)
                image_x.append(x)
                image_y.append(y)
    aperture_x, aperture_y = np.concatenate(aperture_x), np.concatenate(aperture_y)
    image_x, image_y = np.concatenate(image_x), np.concatenate(image_y)
    chief_y_mm = {}
    for field_deg in zemax_fields_deg:
        op.trace_generic(0, field_deg / largest_field_deg, 0, 0, primary)
        _, y = local_xy(op, len(op.surfaces) - 1)
        chief_y_mm[str(field_deg)] = abs(float(y[0]))
    results["zemax_comparison"] = {
        "back_aperture_x_max_abs_mm": float(np.nanmax(np.abs(aperture_x))),
        "back_aperture_y_min_mm": float(np.nanmin(aperture_y)),
        "back_aperture_y_max_mm": float(np.nanmax(aperture_y)),
        "image_max_radius_primary_mm": float(np.nanmax(np.hypot(image_x, image_y))),
        "image_x_max_abs_primary_mm": float(np.nanmax(np.abs(image_x))),
        "image_chief_height_mm": chief_y_mm,
    }


def focal_plane_fov(op: Any, results: dict) -> None:
    """Where the chief rays land in the focal plane for a 2D (x and y galvo) scan."""
    largest_field_deg = max_field_deg(op)
    primary = op.wavelengths.primary_wavelength.value
    steps = 11
    relative_fields = np.linspace(-1, 1, steps)
    landing_um = np.zeros((steps, steps, 2))
    for column, relative_x in enumerate(relative_fields):
        for row, relative_y in enumerate(relative_fields):
            op.trace_generic(relative_x, relative_y, 0, 0, primary)
            x, y = local_xy(op, len(op.surfaces) - 1)
            landing_um[column, row] = x[0] * 1e3, y[0] * 1e3

    figure, axes = plt.subplots(figsize=(6.5, 6))
    for line in range(steps):
        axes.plot(
            landing_um[line, :, 0], landing_um[line, :, 1], "-", color=OPTILAND_COLOUR, lw=0.8
        )
        axes.plot(
            landing_um[:, line, 0], landing_um[:, line, 1], "-", color=OPTILAND_COLOUR, lw=0.8
        )
    axes.plot(
        landing_um[..., 0].ravel(), landing_um[..., 1].ravel(), ".", color=OPTILAND_COLOUR, ms=3
    )
    axes.set_aspect("equal")
    axes.set_xlabel("x (µm)")
    axes.set_ylabel("y (µm)")
    axes.set_title(
        f"Scanned field in focal plane, ±{largest_field_deg:g}° in x and y (λ={primary} µm)"
    )
    axes.grid(alpha=0.3)
    figure.tight_layout()
    results["figs"]["fov"] = save(figure, "fov")
    results["fov"] = {
        "x_extent_um": float(landing_um[..., 0].max() - landing_um[..., 0].min()),
        "y_extent_um": float(landing_um[..., 1].max() - landing_um[..., 1].min()),
        "y_halfheight_um_at_max_field": float(landing_um[steps // 2, -1, 1]),
        "corner_um": landing_um[-1, -1].tolist(),
    }


def rms_vs_field(op: Any, results: dict) -> tuple[np.ndarray, np.ndarray]:
    """RMS spot radius and RMS wavefront error against field, from Optiland's own analyses.

    Returns the fields (degrees) and wavefront errors (waves; fields by wavelengths), which
    ``strehl_vs_field`` turns into Maréchal's estimate of the Strehl ratio.
    """
    from optiland.analysis import RmsSpotSizeVsField, RmsWavefrontErrorVsField

    largest_field_deg = max_field_deg(op)
    wavelengths = wavelengths_um(op)
    numerical_aperture = {wavelength: image_na(op, wavelength) for wavelength in wavelengths}
    results["image_NA"] = {str(w): numerical_aperture[w] for w in wavelengths}

    spot = RmsSpotSizeVsField(op, num_fields=41, wavelengths="all", num_rings=12)
    spot_um = to_np(spot._spot_size) * 1e3  # mm to µm; fields by wavelengths
    spot_fields_deg = to_np(spot._field)[:, 1] * largest_field_deg
    figure, axes = plt.subplots(figsize=(8, 4.8))
    for column, wavelength in enumerate(wavelengths):
        colour = WAVELENGTH_COLOURS.get(wavelength)
        axes.plot(
            spot_fields_deg, spot_um[:, column], color=colour, label=f"{wavelength} µm RMS spot"
        )
        airy_radius_um = 0.61 * wavelength / numerical_aperture[wavelength]
        axes.axhline(
            airy_radius_um,
            color=colour,
            ls="--",
            lw=1,
            label=f"{wavelength} µm Airy radius {airy_radius_um:.2f} µm",
        )
    axes.set_xlabel("Scan angle (deg)")
    axes.set_ylabel("RMS spot radius (µm)")
    axes.set_title(
        f"RMS spot radius vs field (image NA ≈ {numerical_aperture[wavelengths[0]]:.3f})"
    )
    axes.set_ylim(bottom=0)
    axes.grid(alpha=0.3)
    axes.legend(fontsize=8, ncol=2)
    results["figs"]["rms_spot"] = save(figure, "rms_spot")

    wavefront = RmsWavefrontErrorVsField(op, num_fields=41, wavelengths="all", num_rays=32)
    wavefront_waves = to_np(wavefront._wavefront_error)
    wavefront_fields_deg = to_np(wavefront._field)[:, 1] * largest_field_deg
    figure, axes = plt.subplots(figsize=(8, 4.8))
    for column, wavelength in enumerate(wavelengths):
        axes.plot(
            wavefront_fields_deg,
            wavefront_waves[:, column],
            color=WAVELENGTH_COLOURS.get(wavelength),
            label=f"{wavelength} µm",
        )
    axes.axhline(
        MARECHAL_LIMIT_WAVES, color="k", ls="--", lw=1, label="Maréchal limit λ/14 (Strehl 0.8)"
    )
    axes.set_xlabel("Scan angle (deg)")
    axes.set_ylabel("RMS wavefront error (waves)")
    axes.set_title("RMS wavefront error vs field")
    axes.set_ylim(bottom=0)
    axes.grid(alpha=0.3)
    axes.legend(fontsize=8)
    results["figs"]["rms_wfe"] = save(figure, "rms_wfe")
    results["rms"] = {
        "deg": spot_fields_deg.tolist(),
        "spot_um": {str(w): spot_um[:, column].tolist() for column, w in enumerate(wavelengths)},
        "deg_wfe": wavefront_fields_deg.tolist(),
        "wfe_waves": {
            str(w): wavefront_waves[:, column].tolist() for column, w in enumerate(wavelengths)
        },
    }
    return wavefront_fields_deg, wavefront_waves


def strehl_vs_field(
    op: Any, results: dict, wavefront_fields_deg: np.ndarray, wavefront_waves: np.ndarray
) -> None:
    """Strehl ratio against field from Optiland's FFT PSF, beside Maréchal's estimate
    exp(-(2π W)²) from the RMS wavefront error W."""
    from optiland.psf import FFTPSF

    largest_field_deg = max_field_deg(op)
    wavelengths = wavelengths_um(op)
    relative_fields = np.linspace(0, 1, 11)
    strehl = np.zeros((len(relative_fields), len(wavelengths)))
    for row, relative_field in enumerate(relative_fields):
        for column, wavelength in enumerate(wavelengths):
            psf = FFTPSF(
                op,
                field=(0, float(relative_field)),
                wavelength=wavelength,
                num_rays=128,
                grid_size=512,
            )
            strehl[row, column] = psf.strehl_ratio()
    figure, axes = plt.subplots(figsize=(8, 4.8))
    for column, wavelength in enumerate(wavelengths):
        colour = WAVELENGTH_COLOURS.get(wavelength)
        axes.plot(
            relative_fields * largest_field_deg,
            strehl[:, column],
            "-o",
            ms=4,
            color=colour,
            label=f"{wavelength} µm (FFT PSF)",
        )
        axes.plot(
            wavefront_fields_deg,
            np.exp(-((2 * np.pi * wavefront_waves[:, column]) ** 2)),
            ":",
            color=colour,
            label=f"{wavelength} µm (Maréchal from RMS WFE)",
        )
    axes.axhline(0.8, color="k", ls="--", lw=1, label="Diffraction limited (0.8)")
    axes.set_ylim(0, 1.05)
    axes.set_xlabel("Scan angle (deg)")
    axes.set_ylabel("Strehl ratio")
    axes.set_title("Strehl ratio vs field")
    axes.grid(alpha=0.3)
    axes.legend(fontsize=8, ncol=2)
    results["figs"]["strehl"] = save(figure, "strehl")
    results["strehl"] = {
        "deg": (relative_fields * largest_field_deg).tolist(),
        "fft": {str(w): strehl[:, column].tolist() for column, w in enumerate(wavelengths)},
    }


def optiland_dots_only(figure: Any) -> None:
    """Redraw Optiland's own spot diagram in the site's one colour for Optiland.

    Optiland colours the rays by wavelength. The site's only colour code is the program, so
    every ray becomes an amber dot and the wavelength legend is replaced by one entry.
    """
    from matplotlib.lines import Line2D
    from matplotlib.path import Path as MarkerPath

    for axes in figure.axes:
        for collection in axes.collections:
            collection.set_paths([MarkerPath.unit_circle()])
            # A unit circle has radius 1, twice a scatter marker's 0.5: halve the diameter.
            collection.set_sizes([(OPTILAND_SPOT_MARKS["ms"] / 2) ** 2])
            collection.set_facecolor(OPTILAND_SPOT_MARKS["color"])
            collection.set_edgecolor("none")
            collection.set_alpha(OPTILAND_SPOT_MARKS["alpha"])
        legend = axes.get_legend()
        if legend is not None:
            legend.remove()
    for legend in figure.legends:
        legend.remove()
    handle = Line2D([], [], **OPTILAND_SPOT_MARKS, label="Optiland (all wavelengths)")
    figure.legend(handles=[handle], loc="lower center", markerscale=2.5)


def builtin_views(op: Any, results: dict) -> None:
    """Optiland's own plots as they come: field curvature, distortion, grid distortion, spots."""
    from optiland.analysis import Distortion, FieldCurvature, GridDistortion, SpotDiagram

    figure, _ = FieldCurvature(op, wavelengths="all", num_points=64).view(show=False)
    results["figs"]["field_curvature"] = save(figure, "field_curvature")

    for kind, name in (("f-tan", "distortion_ftan"), ("f-theta", "distortion_ftheta")):
        distortion = Distortion(op, wavelengths="all", num_points=64, distortion_type=kind)
        figure, _ = distortion.view(show=False)
        results["figs"][name] = save(figure, name)

    for kind in ("f-tan", "f-theta"):
        grid = GridDistortion(op, wavelength="primary", num_points=11, distortion_type=kind)
        figure, _ = grid.view(show=False)
        results["figs"][f"grid_{kind}"] = save(figure, f"grid_{kind.replace('-', '')}")
        results.setdefault("grid_max_distortion_pct", {})[kind] = float(
            to_np(grid.data["max_distortion"]) if "max_distortion" in grid.data else np.nan
        )

    spots = SpotDiagram(op, fields="all", wavelengths="all", num_rings=8)
    figure, _ = spots.view(figsize=(16, 4), add_airy_disk=True, show=False)
    optiland_dots_only(figure)
    results["figs"]["spots"] = save(figure, "spots")


def fold_check(folded: Any, unfolded: Any, primary: float) -> list[dict]:
    """Chief-ray heights on the image and the back aperture, folded and unfolded: unfolding
    must change neither."""
    rows = []
    for relative_field in (0.5, 1.0):
        row: dict[str, Any] = {"Hy": relative_field}
        for name, op in (("folded", folded), ("unfolded", unfolded)):
            op.trace_generic(0, relative_field, 0, 0, primary)
            _, image_y = local_xy(op, len(op.surfaces) - 1)
            _, aperture_y = local_xy(op, len(op.surfaces) - 2)
            row[name] = {"image_mm": abs(float(image_y[0])), "ba_mm": abs(float(aperture_y[0]))}
        rows.append(row)
    return rows


def write_csvs(results: dict) -> None:
    """Write the plotted curves as CSV files, one column per wavelength."""

    def write(name: str, fields_deg: list, series: dict, unit: str) -> None:
        wavelengths = list(series)
        lines = ["field_deg," + ",".join(f"{unit}_{w}um" for w in wavelengths)]
        for row, field_deg in enumerate(fields_deg):
            lines.append(
                f"{field_deg:.4f}," + ",".join(f"{series[w][row]:.6g}" for w in wavelengths)
            )
        (optiland_output.OUT / name).write_text("\n".join(lines) + "\n")

    write("rms_spot_vs_field.csv", results["rms"]["deg"], results["rms"]["spot_um"], "rms_spot_um")
    write(
        "rms_wavefront_vs_field.csv",
        results["rms"]["deg_wfe"],
        results["rms"]["wfe_waves"],
        "rms_wfe_waves",
    )
    write("strehl_fft_vs_field.csv", results["strehl"]["deg"], results["strehl"]["fft"], "strehl")


def run_step(results: dict, name: str, step: Callable[[], Any]) -> Any:
    """Run one analysis, timing it; a failure is recorded in ``results`` and the run goes on."""
    started = time.time()
    try:
        return step()
    except Exception as error:  # noqa: BLE001  (record what failed, and keep going)
        results.setdefault("errors", {})[name] = traceback.format_exc()
        print(f"!! {name} failed: {error!r}")
        return None
    finally:
        results["timings"][name] = round(time.time() - started, 1)
        print(f"{name}: {results['timings'][name]} s")


def main(design_dir: Path) -> None:
    """Run every analysis of the design and write ``results.json`` and the CSVs."""
    optiland_output.configure(design_dir)
    started = time.time()
    zmx_path, work_dir = optiland_output.ZMX_SOURCE, optiland_output.OUT
    folded = load(zmx_path, work_dir)  # as in Zemax, with the thin-lens patch
    unfolded = load(zmx_path, work_dir, unfolded=True)  # the fold replaced by straight propagation
    results: dict = {"figs": {}, "timings": {}}
    results["versions"] = {"optiland": metadata.version("optiland")}
    results["wavelengths_um"] = wavelengths_um(unfolded)
    results["primary_um"] = unfolded.wavelengths.primary_wavelength.value
    results["fields_deg"] = [float(field.y) for field in unfolded.fields.fields]
    results["EPD"] = float(to_np(unfolded.paraxial.EPD()).ravel()[0])
    results["EFL"] = float(to_np(unfolded.paraxial.f2()).ravel()[0])
    results["FNO"] = float(to_np(unfolded.paraxial.FNO()).ravel()[0])
    results["lens_table"] = lens_table(folded)
    results["fold_check"] = fold_check(folded, unfolded, results["primary_um"])

    run_step(results, "layout", lambda: layout(folded, results))
    run_step(results, "back_aperture", lambda: back_aperture_footprint(folded, results))
    run_step(results, "fov", lambda: focal_plane_fov(folded, results))
    run_step(results, "zemax_comparison", lambda: zemax_comparison_numbers(folded, results))
    run_step(results, "builtin", lambda: builtin_views(unfolded, results))
    run_step(results, "3d", lambda: export_3d(folded, results))

    wavefront = run_step(results, "rms", lambda: rms_vs_field(unfolded, results))
    if wavefront is not None:
        run_step(results, "strehl", lambda: strehl_vs_field(unfolded, results, *wavefront))

    results["timings"]["total"] = round(time.time() - started, 1)
    (optiland_output.OUT / "results.json").write_text(json.dumps(results, indent=1, default=float))
    if "rms" in results and "strehl" in results:
        write_csvs(results)
    print("done in", results["timings"]["total"], "s")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
