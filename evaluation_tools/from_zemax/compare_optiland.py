"""Compare Optiland with our own Zemax run of a design, quantity by quantity.

Usage::

    uv run python -m evaluation_tools.from_zemax.compare_optiland designs/from_zemax/twinkle_scan_lens

Reads ``Zemax_reference_output/`` and writes ``optiland_analysis/zemax_comparison.json`` (both
tools' numbers, side by side) and ``optiland_analysis/figs/zemax_*.png``. Only Optiland is used,
with the file preparation and patches of ``load_system.py``; what each quantity is for is in the
design's ``zemax_analyses.md``.

Optiland's own analyses are called with their default meanings. Where one means something else
than Zemax's, the number is kept as Optiland gives it and a second one, worked out from Optiland's
own OPD or rays with Zemax's meaning, is put beside it.
"""

from __future__ import annotations

import json
import sys
import tempfile
import warnings
from collections.abc import Callable
from importlib import metadata
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from optiland import analysis
from optiland.distribution import BaseDistribution
from optiland.mtf import FFTMTF
from optiland.psf import FFTPSF, HuygensPSF
from optiland.wavefront import Wavefront, ZernikeOPD

from evaluation_tools.from_zemax import optiland_output
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.load_system import load
from evaluation_tools.from_zemax.make_zemax_reference import FIELD_SCAN_POINTS
from evaluation_tools.from_zemax.optiland_output import local_xy, save, to_np
from evaluation_tools.from_zemax.zemax_settings import planned_systems

ZEMAX_COLOUR, OPTILAND_COLOUR, SECOND_COLOUR = "#1a1a1a", "#2a78d6", "#c2410c"
# The systems with fields of their own, compared field by field.
FIELD_SYSTEMS = ("field_sweep", "field_sweep_flat_image", "own_fields")
ZEMAX_MARK = {"color": ZEMAX_COLOUR, "ls": "none", "marker": "o", "ms": 6, "mfc": "none"}
OPTILAND_LINE = {"color": OPTILAND_COLOUR, "lw": 2}


class GivenPoints(BaseDistribution):
    """A pupil distribution of points given from outside: the ones Zemax traced."""

    def __init__(self, px: np.ndarray, py: np.ndarray) -> None:
        self.x, self.y = px, py

    def generate_points(self, num_points: int) -> None:
        """Nothing to do: the points are given."""


def attempt(function: Callable[[], Any]) -> Any:
    """The value, or ``{"error": ...}``: that Optiland cannot do something is a result here."""
    try:
        return function()
    except Exception as error:  # noqa: BLE001
        return {"error": f"{type(error).__name__}: {str(error).splitlines()[0][:160]}"}


# ------------------------------------------------------------------------- rays ---
def trace(
    op: Any, hy: float, px: np.ndarray, py: np.ndarray, wavelength: float | None = None
) -> None:
    """Trace these pupil points of one field, at the primary wavelength unless told (µm)."""
    zeros = np.zeros_like(px)
    op.trace_generic(zeros, zeros + hy, px, py, wavelength or op.primary_wavelength)


def image_directions(op: Any) -> np.ndarray:
    """Ray directions at the image, in its own axes, shape (3, rays)."""
    surface = op.surfaces[-1]
    rotation = to_np(surface.geometry.cs.get_rotation_matrix())
    return rotation.T @ np.stack([to_np(surface.L), to_np(surface.M), to_np(surface.N)])


def rms_about_centroid(x: np.ndarray, y: np.ndarray) -> float:
    """RMS distance from the centroid, every ray counting the same."""
    return float(np.sqrt(np.mean((x - x.mean()) ** 2 + (y - y.mean()) ** 2)))


def ray_differences(
    op: Any, hy: float, rays: dict[str, np.ndarray], wavelength: float | None = None
) -> dict[str, float]:
    """Worst differences from Zemax's rays at the image, ray by ray.

    Zemax gives direction cosines reversed after an odd number of mirrors, so directions are
    compared with the sign that makes the chief rays agree. A ray an aperture stops is still
    traced on by both (Zemax marks it with the surface's number, Optiland with no intensity), so
    positions are compared for every ray, and the spots for the rays that get through.
    """
    trace(op, hy, rays["px"], rays["py"], wavelength)
    x, y = local_xy(op, len(op.surfaces) - 1)
    ours_blocked = to_np(op.surfaces[-1].intensity).ravel() <= 0
    theirs_blocked = rays["vignetteCode"] != 0
    through = ~theirs_blocked
    directions = image_directions(op)
    theirs = np.stack([rays["L"], rays["M"], rays["N"]])
    theirs = theirs * np.sign(np.dot(theirs[:, 0], directions[:, 0]))
    return {
        "position_mm": float(np.max(np.hypot(x - rays["X"], y - rays["Y"]))),
        "direction_cosine": float(np.max(np.abs(directions - theirs))),
        "rms_spot_same_rays_zemax_mm": rms_about_centroid(rays["X"][through], rays["Y"][through]),
        "rms_spot_same_rays_optiland_mm": rms_about_centroid(x[through], y[through]),
        "rays": int(len(x)),
        "blocked_zemax": int(theirs_blocked.sum()),
        "blocked_optiland": int(ours_blocked.sum()),
        "blocked_differently": int((ours_blocked != theirs_blocked).sum()),
    }


def area_weighted_rms(rays: dict[str, np.ndarray]) -> float:
    """RMS spot radius (mm) about the centroid of hexapolar rays, each weighed by the area of
    the pupil it stands for, every ray counted (as Zemax's operands do).

    Ring k of n stands for the annulus from (k - 1/2)/n to (k + 1/2)/n, shared by its 6k rays;
    the outer ring has half of one, the centre the disc inside 1/(2n). Good to about 1% for a
    smooth spot, which is enough to tell whether two numbers of Zemax agree.
    """
    radius = np.hypot(rays["px"], rays["py"])
    rings = int(round(1 / np.min(radius[radius > 0])))
    ring = np.rint(radius * rings).astype(int)
    outer = np.minimum((ring + 0.5) / rings, 1.0) ** 2
    inner = np.maximum((ring - 0.5) / rings, 0.0) ** 2
    weight = (outer - inner) / np.maximum(6 * ring, 1)
    weight = weight / weight.sum()
    x, y = rays["X"], rays["Y"]
    return float(np.sqrt(weight @ ((x - weight @ x) ** 2 + (y - weight @ y) ** 2)))


def same_ray_opd(
    op: Any, hy: float, rays: dict[str, np.ndarray], wavelength: float | None = None
) -> np.ndarray:
    """Optiland's OPD (waves) of the rays Zemax traced."""
    wavefront = Wavefront(
        op,
        fields=[(0, hy)],
        wavelengths=[wavelength or op.primary_wavelength],
        distribution=GivenPoints(rays["px"], rays["py"]),
    )
    return to_np(next(iter(wavefront.data.values())).opd)


def quadrature_pupil(rings: int = 6, arms: int = 12) -> dict[str, np.ndarray]:
    """Gaussian quadrature over a uniformly lit pupil, as Zemax's RMS operands use.

    Returns ``px``, ``py`` and the ``weight`` of each point; the weights add up to 1. The rays of
    the Zemax run are hexapolar, which is right for comparing rays one by one, but averaged
    with equal weights they count the pupil's rim too much.
    """
    nodes, weights = np.polynomial.legendre.leggauss(rings)
    radius = np.sqrt((nodes + 1) / 2)  # equal steps in radius squared are equal areas
    angle = 2 * np.pi * (np.arange(arms) + 0.5) / arms
    return {
        "px": np.outer(radius, np.cos(angle)).ravel(),
        "py": np.outer(radius, np.sin(angle)).ravel(),
        "weight": np.repeat(weights / 2 / arms, arms),
    }


QUADRATURE = quadrature_pupil()


def rms_spot(op: Any, hy: float, wavelength: float | None = None) -> float:
    """RMS spot radius (mm) about the centroid, over a uniformly lit pupil."""
    trace(op, hy, QUADRATURE["px"], QUADRATURE["py"], wavelength)
    weight = QUADRATURE["weight"]
    x, y = local_xy(op, len(op.surfaces) - 1)
    square = (x - weight @ x) ** 2 + (y - weight @ y) ** 2
    return float(np.sqrt(weight @ square))


def rms_wavefront(op: Any, hy: float, wavelength: float | None = None) -> float:
    """RMS of Optiland's OPD (waves), piston and tilt removed (Zemax's "centroid")."""
    px, py, weight = QUADRATURE["px"], QUADRATURE["py"], QUADRATURE["weight"]
    opd = same_ray_opd(op, hy, QUADRATURE, wavelength)
    root = np.sqrt(weight)
    matrix = np.stack([np.ones_like(px), px, py], axis=1)
    coefficients, *_ = np.linalg.lstsq(matrix * root[:, None], opd * root, rcond=None)
    return float(np.sqrt(weight @ (opd - matrix @ coefficients) ** 2))


# ------------------------------------------------------------------ the systems ---
def compare_glasses(op: Any, surfaces: list[dict]) -> list[dict]:
    """Index of every glass, Zemax's and Optiland's (surface by surface)."""
    real = [row for row in surfaces if row["type"] != "Coordinate Break"]
    rows = []
    for index, row in enumerate(real):
        if row["material"] in ("", "MIRROR", None):
            continue
        values = op.surfaces[index].material_post.n(op.primary_wavelength)
        optiland_index = float(to_np(values).ravel()[0])
        rows.append(
            {
                "surface": row["surface"],
                "glass": row["material"],
                "zemax": row["index"],
                "optiland": optiland_index,
                "difference": optiland_index - row["index"],
            }
        )
    return rows


def compare_geometry(op: Any, rows: list[dict[str, float]], real_surfaces: list[int]) -> float:
    """Worst distance (mm) between a vertex in Zemax and in Optiland, seen from the image."""

    def seen_from_last(points: np.ndarray, rotation: np.ndarray) -> np.ndarray:
        return (points - points[-1]) @ rotation

    by_number = {int(row["surface"]): row for row in rows}
    chosen = [by_number[number] for number in real_surfaces]
    theirs = np.array([[row[f"global_{axis}_mm"] for axis in "xyz"] for row in chosen])
    last = chosen[-1]
    rotation = np.array([[last[f"global_r{i}{j}"] for j in (1, 2, 3)] for i in (1, 2, 3)])
    systems = [surface.geometry.cs for surface in list(op.surfaces)[1:]]
    ours = np.array([[float(to_np(c).ravel()[0]) for c in cs.position_in_gcs] for cs in systems])
    our_rotation = to_np(systems[-1].get_rotation_matrix())
    difference = seen_from_last(theirs, rotation) - seen_from_last(ours, our_rotation)
    return float(np.max(np.linalg.norm(difference, axis=1)))


def spot_through_focus(op: Any, hy: float, focus_mm: np.ndarray) -> np.ndarray:
    """RMS spot radius (mm) about the centroid at each shift of the image along its axis,
    over a uniformly lit pupil.

    As in Zemax's RMS analyses and operands, every ray counts, including those an aperture
    stops (checked on the TWINKLE excitation path, where a 1 mm aperture stops most of the
    beam: counted so, Optiland gives Zemax's values to 1e-12 µm). The rays are carried on in
    straight lines from the image surface.
    """
    trace(op, hy, QUADRATURE["px"], QUADRATURE["py"])
    x, y = local_xy(op, len(op.surfaces) - 1)
    direction = image_directions(op)
    weight = QUADRATURE["weight"]
    values = []
    for shift in focus_mm:
        xs = x + direction[0] / direction[2] * shift
        ys = y + direction[1] / direction[2] * shift
        square = (xs - weight @ xs) ** 2 + (ys - weight @ ys) ** 2
        values.append(np.sqrt(weight @ square))
    return np.array(values)


def compare_focus(op: Any, hy: float, details: Path) -> dict | None:
    """Zemax's RMS spot through focus against Optiland's, and where each is smallest."""
    if not has(details, "rms_spot_vs_focus_curves.csv"):
        return None
    focus, theirs = next(iter(zemax.curves(details / "rms_spot_vs_focus_curves.csv").values()))
    ours = 1000 * spot_through_focus(op, hy, focus)  # Zemax's are in µm
    return {
        "best_focus_zemax_mm": float(focus[np.argmin(theirs)]),
        "best_focus_optiland_mm": float(focus[np.argmin(ours)]),
        "rms_worst_relative_difference": float(np.max(np.abs(ours / theirs - 1))),
        "focus_mm": focus.tolist(),
        "zemax_um": theirs.tolist(),
        "optiland_um": ours.tolist(),
    }


def compare_galvo(design_dir: Path, system: str, source: Path, work: Path) -> dict:
    """The file at every galvo angle, against Zemax's configurations."""
    folder = zemax.reference_folder(design_dir) / system
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    numbers = zemax.read_table(folder / "configurations.csv")
    rays = zemax.rays_by(folder / "rays_at_image.csv", "configuration")
    surface_rows = zemax.read_table(folder / "surfaces.csv")
    real = [r["surface"] for r in description["surfaces"] if r["type"] != "Coordinate Break"][1:]

    rows, glasses = [], []
    for number in sorted(numbers, key=lambda row: (row["galvo_angle_deg"], row["configuration"])):
        angle, configuration = number["galvo_angle_deg"], number["configuration"]
        op = load(source, work, galvo_angle_deg=angle, suffix=f"_{system}_{configuration:.0f}")
        glasses = compare_glasses(op, description["surfaces"])
        traced = rays[configuration]
        row = {
            "configuration": int(configuration),
            "galvo_angle_deg": angle,
            **ray_differences(op, 0.0, traced),
        }
        x, y = local_xy(op, len(op.surfaces) - 1)
        row["chief_zemax_mm"] = [number["chief_x_mm"], number["chief_y_mm"]]
        row["chief_optiland_mm"] = [float(x[0]), float(y[0])]
        radii = {
            int(r["surface"]): r["max_radius_mm"]
            for r in surface_rows
            if r["configuration"] == configuration
        }
        here = [r for r in surface_rows if r["configuration"] == configuration]
        ours = [float(np.max(np.hypot(*local_xy(op, i)))) for i in range(1, len(op.surfaces))]
        row["ray_radius_worst_difference_mm"] = max(
            abs(mine - radii[surface]) for mine, surface in zip(ours, real)
        )
        row["vertex_worst_difference_mm"] = compare_geometry(op, here, real)
        row["rms_wavefront_zemax_waves"] = number["rms_wavefront_centroid_waves"]
        opd = attempt(lambda op=op, traced=traced: same_ray_opd(op, 0.0, traced))
        if isinstance(opd, dict):
            row["wavefront"] = opd
        else:
            row["wavefront"] = {
                "opd_worst_difference_waves": float(np.max(np.abs(opd - traced["opd"]))),
                "rms_waves": rms_wavefront(op, 0.0),
            }
        details = zemax.galvo_folder(design_dir, angle, system)
        focus = compare_focus(op, 0.0, details) if details.exists() else None
        if focus:
            row["through_focus"] = focus
        rows.append(row)
    return {"configurations": rows, "glasses": glasses}


def compare_surfaces(op: Any, design_dir: Path, system: str, field: dict) -> dict:
    """At one field: where each surface is, and how far the rays reach on it."""
    folder = zemax.reference_folder(design_dir) / system
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    real = [r["surface"] for r in description["surfaces"] if r["type"] != "Coordinate Break"][1:]
    here = [r for r in zemax.read_table(folder / "surfaces.csv") if r["field"] == field["field"]]
    radii = {int(r["surface"]): r["max_radius_mm"] for r in here}
    # the rays of the last trace, which is that of this field
    ours = [float(np.nanmax(np.hypot(*local_xy(op, i)))) for i in range(1, len(op.surfaces))]
    image = here[-1]
    return {
        # Zemax counts the image surface's own aperture only when tracing to its number
        "blocked_zemax_image_aperture_counted": int(image["vignetted"]),
        "ray_radius_worst_difference_mm": max(
            abs(mine - radii[surface]) for mine, surface in zip(ours, real)
        ),
        "vertex_worst_difference_mm": compare_geometry(op, here, real),
    }


def has(folder: Path, name: str) -> bool:
    """Whether Zemax was asked for this analysis (in this folder)."""
    return (folder / name).exists()


def compare_fields(design_dir: Path, system: str, source: Path, work: Path) -> tuple[dict, dict]:
    """A system with fields of its own: numbers for the JSON, and the curves for the figures.

    Only what Zemax was asked for is compared. The file is ``system.zmx`` where Zemax saved a
    changed one, else the design's own (``source``).
    """
    folder = zemax.reference_folder(design_dir) / system
    changed = folder / "system.zmx"
    op = load(changed if changed.exists() else source, work, suffix=f"_{system}")
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    run = json.loads((zemax.reference_folder(design_dir) / "run.json").read_text(encoding="utf-8"))
    number_of = run["settings"]["sampling"].get("wavelength", 1)
    values = [w["wavelength"] for w in description["wavelengths_um"]]
    wavelength = values[number_of - 1]
    if abs(wavelength - op.primary_wavelength) > 1e-9:
        raise ValueError(f"Optiland's primary wavelength is not Zemax's {wavelength} µm")
    numbers = zemax.read_table(folder / "fields.csv")
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")
    largest = max(abs(row["field_y_deg"]) for row in numbers)
    first = numbers[0]
    wavefront_asked = has(folder, "rms_wavefront_vs_field.txt")

    result: dict[str, Any] = {
        "wavelength_um": wavelength,
        "glasses": compare_glasses(op, description["surfaces"]),
        "first_order": {
            "effective_focal_length_mm": {
                "zemax": first["effective_focal_length_mm"],
                "optiland": attempt(lambda: float(to_np(op.paraxial.f2()))),
            },
            "f_number": {
                "zemax": first["image_space_f_number"],
                "optiland": attempt(lambda: float(to_np(op.paraxial.FNO()))),
            },
            "exit_pupil_diameter_mm": {
                "zemax": first["exit_pupil_diameter_mm"],
                "optiland": attempt(lambda: float(to_np(op.paraxial.XPD()))),
            },
            "exit_pupil_position_mm": {
                "zemax": first["exit_pupil_position_mm"],
                "optiland": attempt(lambda: float(to_np(op.paraxial.XPL()))),
            },
        },
        "fields": [],
    }
    data: dict[str, Any] = {"rays": rays, "spots": {}, "mtf": {}, "psf": {}}
    for number in numbers:
        hy = number["field_y_deg"] / largest
        traced = rays[number["field"]]
        row = {"field_deg": number["field_y_deg"], **ray_differences(op, hy, traced)}
        # Zemax against itself: its RMS operand, and its own rays weighed by area
        row["zemax_rms_spot_operand_mm"] = number["rms_spot_centroid_mm"]
        row["zemax_rms_spot_own_rays_mm"] = area_weighted_rms(traced)
        data["spots"][number["field_y_deg"]] = local_xy(op, len(op.surfaces) - 1)
        if has(folder, "surfaces.csv"):
            row.update(compare_surfaces(op, design_dir, system, number))
        if wavefront_asked:
            opd = same_ray_opd(op, hy, traced)
            row["opd_worst_difference_waves"] = float(np.max(np.abs(opd - traced["opd"])))
            row["rms_wavefront_zemax_waves"] = number["rms_wavefront_centroid_waves"]
            row["rms_wavefront_optiland_opd_waves"] = rms_wavefront(op, hy)
        details = zemax.field_folder(design_dir, system, number["field_y_deg"])
        row.update(compare_diffraction(op, hy, wavelength, details, data, number["field_y_deg"]))
        result["fields"].append(row)

    scan = zemax.read_table(folder / "field_scan.csv")
    data["scan"] = {key: zemax.column(scan, key) for key in scan[0]}
    result["scan"] = compare_scan(op, data, wavefront_asked)
    result["other_wavelengths"] = compare_wavelengths(op, folder, values, largest, wavefront_asked)
    if has(folder, "field_curvature_distortion_f_tan_curves.csv"):
        result["distortion"] = compare_distortion(op, folder, data)
        result["field_curvature"] = compare_field_curvature(op, folder, data, largest)
    if has(folder, "relative_illumination_curves.csv"):
        result["relative_illumination"] = compare_illumination(folder, result, data)
        data["shares"] = result["relative_illumination"]["share_through"]
    if has(folder, "seidel.txt"):
        result["seidel"] = {
            "zemax": zemax.seidel_totals(folder / "seidel.txt").tolist(),
            "optiland": attempt(lambda: to_np(op.aberrations.seidels()).tolist()),
        }
    return result, data


def compare_wavelengths(
    op: Any, folder: Path, values: list[float], largest: float, wavefront_asked: bool
) -> list[dict]:
    """Rays and RMS against field at each wavelength Zemax scanned (``*_wavelength_N``)."""
    rows = []
    for number, wavelength in enumerate(values, start=1):
        rays_path = folder / f"rays_at_image_wavelength_{number}.csv"
        scan_path = folder / f"field_scan_wavelength_{number}.csv"
        if not (rays_path.exists() and scan_path.exists()):
            continue
        rays = zemax.rays_by(rays_path, "field")
        fields = {
            row["field"]: row["field_y_deg"] for row in zemax.read_table(folder / "fields.csv")
        }
        worst = max(
            ray_differences(op, fields[field] / largest, traced, wavelength)["position_mm"]
            for field, traced in rays.items()
        )
        scan = zemax.read_table(scan_path)
        heights = [row["field_y_deg"] / largest for row in scan]
        row = {
            "wavelength_um": wavelength,
            "ray_position_worst_difference_mm": worst,
            "field_deg": [row["field_y_deg"] for row in scan],
            "rms_spot_mm": {
                "zemax": zemax.column(scan, "rms_spot_centroid_mm").tolist(),
                "optiland_rays": [rms_spot(op, hy, wavelength) for hy in heights],
            },
        }
        if wavefront_asked:
            row["rms_wavefront_waves"] = {
                "zemax": zemax.column(scan, "rms_wavefront_centroid_waves").tolist(),
                "optiland_piston_and_tilt_removed": [
                    rms_wavefront(op, hy, wavelength) for hy in heights
                ],
            }
        rows.append(row)
    return rows


def compare_illumination(folder: Path, result: dict, data: dict) -> dict:
    """The share of the rays that get through, field by field, and Zemax's relative illumination.

    The shares are of the same rays (hexapolar, so not weighed by area) and test the apertures
    ray by ray, the image surface's own aperture included (see ``compare_surfaces``). Zemax's
    relative illumination also counts the pupil's shape and the cosine law,
    so it is drawn beside them, not scored.
    """
    curve = zemax.curves(folder / "relative_illumination_curves.csv")
    name = next(iter(curve))
    data["relative_illumination"] = curve[name]
    rows = [
        {
            "field_deg": row["field_deg"],
            "zemax": 1 - row["blocked_zemax_image_aperture_counted"] / row["rays"],
            "optiland": 1 - row["blocked_optiland"] / row["rays"],
        }
        for row in result["fields"]
    ]
    return {"share_through": sorted(rows, key=lambda row: row["field_deg"]), "zemax_curve": name}


def compare_diffraction(
    op: Any, hy: float, wavelength: float, details: Path, data: dict, field_deg: float
) -> dict:
    """Zernikes, Strehl ratios, MTF and PSF of one field: those Zemax was asked for."""
    if not has(details, "zernike_standard.txt"):
        return {}
    coefficients = zemax.zernike_coefficients(details / "zernike_standard.txt")
    ours = to_np(
        ZernikeOPD(op, (0, hy), wavelength, zernike_type="noll", num_terms=len(coefficients)).coeffs
    )
    fft_strehl = attempt(
        lambda: float(FFTPSF(op, (0, hy), wavelength, num_rays=128, grid_size=1024).strehl_ratio())
    )
    zemax_mtf = zemax.curves(details / "fft_mtf_curves.csv")
    mtf = FFTMTF(op, fields=[(0, hy)], wavelength=wavelength, num_rays=128, grid_size=1024)
    worst_mtf = {}
    for index, name in enumerate(("Tangential", "Sagittal")):
        frequency = to_np(mtf.freq_tang[0] if index == 0 else mtf.freq_sag[0])
        values = to_np(mtf.mtf[0][index])
        zemax_frequency, zemax_values = zemax_mtf[name]
        worst_mtf[name.lower()] = float(
            np.max(np.abs(np.interp(zemax_frequency, frequency, values) - zemax_values))
        )
        data["mtf"][(field_deg, name)] = (zemax_frequency, zemax_values, frequency, values)

    zemax_psf = zemax.grid(details / "huygens_psf_grid.csv")
    pitch_mm = float(_grid_header(details / "huygens_psf_grid.csv", "dx")) / 1000
    # Zemax's grid has an even number of points with the chief ray on one of them. An odd number
    # puts it on a point in Optiland too, whose points span the whole width, edge to edge.
    size = len(zemax_psf)
    psf = attempt(
        lambda: HuygensPSF(
            op,
            (0, hy),
            wavelength,
            num_rays=128,
            image_size=size + 1,
            pixel_pitch=pitch_mm * size / (size + 1),
        )
    )
    op.trace_generic(0.0, hy, 0.0, 0.0, wavelength)
    transmission = float(to_np(op.surfaces[-1].intensity).ravel()[0])
    row = {
        "glass_transmission_optiland": transmission,
        "strehl_optiland_fft_over_transmission": fft_strehl / transmission
        if isinstance(fft_strehl, float)
        else None,
        "zernike_worst_difference_waves": float(np.max(np.abs(ours - coefficients))),
        "strehl_zemax_huygens": zemax.huygens_strehl(details / "huygens_psf.txt"),
        "strehl_optiland_fft": fft_strehl,
        "mtf_worst_difference": worst_mtf,
    }
    if isinstance(psf, dict):
        row["strehl_optiland_huygens"] = psf
    else:
        row["strehl_optiland_huygens"] = float(psf.strehl_ratio())
        data["psf"][field_deg] = (zemax_psf, to_np(psf.psf) / 100, pitch_mm * 1000)
    return row


def _grid_header(path: Path, key: str) -> str:
    """One header value of a ``*_grid.csv``."""
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith(f"# {key}:"):
                return line.split(":", 1)[1].strip()
    raise KeyError(key)


def compare_scan(op: Any, data: dict, wavefront_asked: bool = True) -> dict:
    """RMS spot and RMS wavefront along the field, with Optiland's own and Zemax's meanings.

    Zemax's scan runs from the axis to the largest field, which may be below it (negative).
    """
    theirs = data["scan"]
    largest = theirs["field_y_deg"][-1]
    heights = np.linspace(0, 1, FIELD_SCAN_POINTS) * np.sign(largest or 1.0)
    spot = [rms_spot(op, hy) for hy in heights]
    own_spot = analysis.RmsSpotSizeVsField(
        op, num_fields=FIELD_SCAN_POINTS, wavelengths=[op.primary_wavelength], num_rings=10
    )
    data["scan_optiland"] = {
        "spot_mm": np.array(spot),
        "own_spot_mm": to_np(own_spot._spot_size).ravel(),
    }
    result: dict[str, Any] = {"field_deg": theirs["field_y_deg"].tolist()}
    if wavefront_asked:
        wavefront = [rms_wavefront(op, hy) for hy in heights]
        own = analysis.RmsWavefrontErrorVsField(
            op, num_fields=FIELD_SCAN_POINTS, wavelengths=[op.primary_wavelength]
        )
        data["scan_optiland"]["wavefront_waves"] = np.array(wavefront)
        data["scan_optiland"]["own_wavefront_waves"] = to_np(own._wavefront_error).ravel()
        result["rms_wavefront_waves"] = {
            "zemax": theirs["rms_wavefront_centroid_waves"].tolist(),
            "optiland_own": data["scan_optiland"]["own_wavefront_waves"].tolist(),
            "optiland_piston_and_tilt_removed": wavefront,
        }
    return result | {
        "rms_spot_mm": {
            "zemax": theirs["rms_spot_centroid_mm"].tolist(),
            "optiland_own": data["scan_optiland"]["own_spot_mm"].tolist(),
            "optiland_rays": spot,
        },
    }


def compare_distortion(op: Any, folder: Path, data: dict) -> dict:
    """Distortion against field (f-tan and f-theta) and grid distortion."""
    result = {}
    for kind, name in (("f-tan", "f_tan"), ("f-theta", "f_theta")):
        curve = zemax.curves(folder / f"field_curvature_distortion_{name}_curves.csv")
        angles, zemax_percent = curve["Distortion"]
        ours = to_np(
            analysis.Distortion(op, num_points=len(angles), distortion_type=kind).data[0]
        ).ravel()
        data[f"distortion_{name}"] = (angles, zemax_percent, ours)
        result[name] = {
            "zemax_at_edge_percent": float(zemax_percent[-1]),
            "optiland_at_edge_percent": float(ours[-1]),
            "worst_difference_percent": float(np.nanmax(np.abs(ours - zemax_percent)[1:])),
        }
    grid = attempt(lambda: analysis.GridDistortion(op, num_points=13))
    zemax_largest = np.max(np.abs(zemax.grid_distortion_percent(folder / "grid_distortion.txt")))
    result["grid"] = {"zemax_largest_percent": float(zemax_largest)}
    if isinstance(grid, dict):  # Optiland failed: the error is the result
        result["grid"]["optiland_error"] = grid["error"]
    else:
        result["grid"] |= {
            "optiland_largest_percent": float(to_np(grid.data["max_distortion"])),
            "optiland_largest_real_x_mm": float(np.max(np.abs(to_np(grid.data["xr"])))),
            "optiland_largest_ideal_x_mm": float(np.max(np.abs(to_np(grid.data["xp"])))),
        }
    return result


def compare_field_curvature(op: Any, folder: Path, data: dict, largest: float) -> dict:
    """Field curvature: Optiland's own analysis, and worked out from its rays in image axes."""
    curve = zemax.curves(folder / "field_curvature_distortion_f_tan_curves.csv")
    angles, zemax_tangential = curve["Tan Shift"]
    _, zemax_sagittal = curve["Sag Shift"]
    own = analysis.FieldCurvature(op, num_points=len(angles)).data[0]
    tangential, sagittal = [], []
    for angle in angles:
        shifts = []
        for px, py, row in ((0.0, 1e-4, 1), (1e-4, 0.0, 0)):
            trace(op, angle / largest, np.array([-px, px]), np.array([-py, py]))
            x, y = local_xy(op, len(op.surfaces) - 1)
            z = local_z(op)
            direction = image_directions(op)
            position = np.stack([x, y])[row]
            slope = direction[row] / direction[2]
            # where the two rays cross, as a distance along the image's axis from the surface
            along = (position[0] - slope[0] * z[0] - position[1] + slope[1] * z[1]) / (
                slope[1] - slope[0]
            )
            shifts.append(along - z.mean())
        tangential.append(shifts[0])
        sagittal.append(shifts[1])
    data["field_curvature"] = {
        "angles": angles,
        "zemax": (zemax_tangential, zemax_sagittal),
        "own": (to_np(own[0]).ravel(), to_np(own[1]).ravel()),
        "rays": (np.array(tangential), np.array(sagittal)),
    }
    sign = np.sign(np.dot(tangential, zemax_tangential)) or 1.0
    return {
        "zemax_at_edge_mm": [float(zemax_tangential[-1]), float(zemax_sagittal[-1])],
        "optiland_own_at_edge_mm": [float(to_np(o).ravel()[-1]) for o in own],
        "optiland_rays_at_edge_mm": [float(tangential[-1]), float(sagittal[-1])],
        "sign_to_zemax": float(sign),
        "rays_worst_difference_mm": [
            float(np.max(np.abs(sign * np.array(tangential) - zemax_tangential))),
            float(np.max(np.abs(sign * np.array(sagittal) - zemax_sagittal))),
        ],
    }


def local_z(op: Any) -> np.ndarray:
    """Height of the rays along the image surface's own axis."""
    surface = op.surfaces[-1]
    cs = surface.geometry.cs
    origin = np.array([to_np(c).ravel()[0] for c in cs.position_in_gcs])
    points = np.stack([to_np(surface.x), to_np(surface.y), to_np(surface.z)], axis=1) - origin
    return (points @ to_np(cs.get_rotation_matrix()))[:, 2]


# --------------------------------------------------------------------- figures ---
def style(axes: Any, xlabel: str, ylabel: str, title: str = "") -> None:
    """Labels, a recessive grid and a legend."""
    axes.set_xlabel(xlabel)
    axes.set_ylabel(ylabel)
    if title:
        axes.set_title(title, fontsize=10)
    axes.grid(color="#e5e5e5", lw=0.8)
    axes.set_axisbelow(True)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    if axes.get_legend_handles_labels()[0]:
        axes.legend(fontsize=8, frameon=False)


def galvo_figure(galvo: dict) -> str:
    """Scan position, its departure from a line, RMS spot and worst ray, against galvo angle."""
    rows = galvo["configurations"]
    angle = np.array([row["galvo_angle_deg"] for row in rows])
    theirs = np.array([row["chief_zemax_mm"] for row in rows])
    ours = np.array([row["chief_optiland_mm"] for row in rows])
    figure, axes = plt.subplots(2, 2, figsize=(10, 7))
    axes[0, 0].plot(angle, ours[:, 1], **OPTILAND_LINE, label="Optiland")
    axes[0, 0].plot(angle, theirs[:, 1], **ZEMAX_MARK, label="Zemax")
    style(axes[0, 0], "Galvo angle (deg)", "Chief ray y (mm)", "Scan position")

    near_axis = np.argsort(np.abs(angle))[:5]
    slope = np.polyfit(angle[near_axis], theirs[near_axis, 1], 1)[0]
    departure = 1000 * (ours[:, 1] - slope * angle)
    axes[0, 1].plot(angle, departure, **OPTILAND_LINE, label="Optiland")
    axes[0, 1].plot(angle, 1000 * (theirs[:, 1] - slope * angle), **ZEMAX_MARK, label="Zemax")
    title = f"Departure from a line ({slope:.4g} mm per degree near the axis)"
    style(axes[0, 1], "Galvo angle (deg)", "y - line (µm)", title)

    keys = ("rms_spot_same_rays_optiland_mm", "rms_spot_same_rays_zemax_mm")
    spots = [1000 * np.array([row[key] for row in rows]) for key in keys]
    axes[1, 0].plot(angle, spots[0], **OPTILAND_LINE, label="Optiland")
    axes[1, 0].plot(angle, spots[1], **ZEMAX_MARK, label="Zemax")
    axes[1, 0].set_ylim(bottom=0)
    style(axes[1, 0], "Galvo angle (deg)", "RMS spot radius (µm)", "RMS spot (same 331 rays)")

    worst = np.array([row["position_mm"] for row in rows])
    axes[1, 1].semilogy(angle, np.maximum(worst, 1e-16), "o", color=OPTILAND_COLOUR, ms=6)
    style(axes[1, 1], "Galvo angle (deg)", "mm", "Worst ray: distance from Zemax's at the image")
    figure.tight_layout()
    return save(figure, "zemax_galvo_scan")


def spots_figure(design_dir: Path, source: Path, work: Path, angles: list[float]) -> str:
    """Spot diagrams at the detailed galvo angles: Zemax above, Optiland below."""
    folder = zemax.reference_folder(design_dir) / "as_authored"
    numbers = {
        row["galvo_angle_deg"]: row["configuration"]
        for row in zemax.read_table(folder / "configurations.csv")
    }
    rays = zemax.rays_by(folder / "rays_at_image.csv", "configuration")
    angles = sorted(angles)
    figure, axes = plt.subplots(2, len(angles), figsize=(2.3 * len(angles), 5), squeeze=False)
    spots = []
    for angle in angles:
        traced = rays[numbers[angle]]
        op = load(source, work, galvo_angle_deg=angle, suffix="_spot")
        trace(op, 0.0, traced["px"], traced["py"])
        spots.append(((traced["X"], traced["Y"]), local_xy(op, len(op.surfaces) - 1)))
    extent = 1150 * max(np.max(np.abs(v - v.mean())) for pair in spots for s in pair for v in s)
    for index, (angle, pair) in enumerate(zip(angles, spots)):
        for row, ((x, y), colour) in enumerate(zip(pair, (ZEMAX_COLOUR, OPTILAND_COLOUR))):
            ax = axes[row, index]
            ax.scatter(1000 * (x - x.mean()), 1000 * (y - y.mean()), s=3, color=colour)
            ax.set_xlim(-extent, extent)
            ax.set_ylim(-extent, extent)
            ax.set_aspect("equal")
            ax.tick_params(labelsize=7)
            rms = 1000 * rms_about_centroid(x, y)
            ax.set_title(f"{angle:+g}°, RMS {rms:.4g} µm", fontsize=8)
    axes[0, 0].set_ylabel("Zemax (µm)")
    axes[1, 0].set_ylabel("Optiland (µm)")
    figure.tight_layout()
    return save(figure, "zemax_galvo_spots")


def field_figure(data: dict, system: str) -> str:
    """Against field: RMS spot, then whichever of RMS wavefront, field curvature, distortion and
    the share of light through there is."""
    scan, ours = data["scan"], data["scan_optiland"]
    angle = scan["field_y_deg"]
    panels = ["spot"]
    panels += ["wavefront"] if "wavefront_waves" in ours else []
    panels += ["curvature", "distortion"] if "field_curvature" in data else []
    panels += ["illumination"] if "relative_illumination" in data else []
    columns = 2 if len(panels) > 1 else 1
    rows = (len(panels) + 1) // 2
    figure, axes = plt.subplots(rows, columns, figsize=(5 * columns, 3.7 * rows), squeeze=False)
    for ax in axes.ravel()[len(panels) :]:
        ax.axis("off")
    for ax, panel in zip(axes.ravel(), panels):
        if panel == "spot":
            ax.plot(angle, 1000 * ours["spot_mm"], **OPTILAND_LINE, label="Optiland")
            ax.plot(angle, 1000 * scan["rms_spot_centroid_mm"], **ZEMAX_MARK, label="Zemax")
            ax.set_ylim(bottom=0)
            style(ax, "Field (deg)", "RMS spot radius (µm)", "RMS spot about the centroid")
        elif panel == "wavefront":
            label = "Optiland OPD, piston and tilt removed"
            ax.plot(angle, ours["wavefront_waves"], **OPTILAND_LINE, label=label)
            label = "Optiland RmsWavefrontErrorVsField"
            own = ours["own_wavefront_waves"]
            ax.plot(angle, own, color=SECOND_COLOUR, lw=2, ls="--", label=label)
            ax.plot(angle, scan["rms_wavefront_centroid_waves"], **ZEMAX_MARK, label="Zemax")
            ax.set_ylim(bottom=0)
            style(ax, "Field (deg)", "RMS wavefront (waves)", "RMS wavefront error")
        elif panel == "curvature":
            curvature_panel(ax, data["field_curvature"])
        elif panel == "distortion":
            for (key, name), dashes in zip(
                (("f_tan", "f-tan"), ("f_theta", "f-theta")), ("-", "--")
            ):
                angles, theirs, mine = data[f"distortion_{key}"]
                label = f"Optiland, {name}"
                ax.plot(angles, mine, color=OPTILAND_COLOUR, lw=2, ls=dashes, label=label)
                mark = {**ZEMAX_MARK, "marker": "o" if key == "f_tan" else "s"}
                ax.plot(angles[::10], theirs[::10], **mark, label=f"Zemax, {name}")
            style(ax, "Field (deg)", "Distortion (%)", "Distortion")
        else:
            illumination_panel(ax, data)
    figure.tight_layout()
    return save(figure, f"zemax_{system}_fields")


def curvature_panel(ax: Any, curvature: dict) -> None:
    """Field curvature: Optiland's from its rays, Optiland's own analysis, and Zemax's."""
    sign = np.sign(np.dot(curvature["rays"][0], curvature["zemax"][0])) or 1.0
    for index, (name, dashes) in enumerate((("tangential", "-"), ("sagittal", "--"))):
        angles = curvature["angles"]
        label = f"Optiland rays, {name}"
        ax.plot(
            angles,
            sign * curvature["rays"][index],
            color=OPTILAND_COLOUR,
            ls=dashes,
            lw=2,
            label=label,
        )
        label = f"Optiland FieldCurvature, {name}"
        ax.plot(angles, curvature["own"][index], color=SECOND_COLOUR, ls=dashes, lw=2, label=label)
        mark = {**ZEMAX_MARK, "marker": "o" if index == 0 else "s"}
        ax.plot(angles[::10], curvature["zemax"][index][::10], **mark, label=f"Zemax, {name}")
    style(ax, "Field (deg)", "Focus shift (mm)", "Field curvature")


def illumination_panel(ax: Any, data: dict) -> None:
    """The share of the same rays that gets through, and Zemax's relative illumination."""
    x, y = data["relative_illumination"]
    ax.plot(x, y, color=ZEMAX_COLOUR, lw=1.2, label="Zemax relative illumination")
    shares = sorted(data["shares"], key=lambda row: row["field_deg"])
    fields = [row["field_deg"] for row in shares]
    ax.plot(
        fields,
        [row["optiland"] for row in shares],
        **OPTILAND_LINE,
        marker="o",
        ms=4,
        label="Optiland: share of rays through",
    )
    ax.plot(
        fields, [row["zemax"] for row in shares], **ZEMAX_MARK, label="Zemax: share of rays through"
    )
    ax.set_ylim(0, 1.05)
    style(ax, "Field (deg)", "Relative", "Light through")


def diffraction_figure(data: dict, system: str) -> str | None:
    """MTF (tangential and sagittal) and PSF cross-sections at the first, middle and last field;
    None if Zemax was asked for neither."""
    fields = sorted(data["psf"]) or sorted({key[0] for key in data["mtf"]})
    if not fields:
        return None
    chosen = [fields[0], fields[len(fields) // 2], fields[-1]]
    figure, axes = plt.subplots(2, 3, figsize=(11.5, 6.6))
    for index, field in enumerate(chosen):
        ax = axes[0, index]
        for name, dashes, marker in (("Tangential", "-", "o"), ("Sagittal", "--", "s")):
            zf, zv, of, ov = data["mtf"][(field, name)]
            inside = of <= zf[-1]
            ax.plot(
                of[inside],
                ov[inside],
                color=OPTILAND_COLOUR,
                ls=dashes,
                lw=2,
                label=f"Optiland, {name.lower()}",
            )
            ax.plot(
                zf[::15],
                zv[::15],
                **{**ZEMAX_MARK, "marker": marker, "ms": 5},
                label=f"Zemax, {name.lower()}",
            )
        style(ax, "Cycles/mm", "MTF", f"{field:g}°: MTF")
        ax = axes[1, index]
        if field in data["psf"]:
            theirs, mine, pitch_um = data["psf"][field]
            middle = len(theirs) // 2
            position = (np.arange(len(mine)) - middle) * pitch_um
            peak = theirs.max(), mine.max()  # Optiland's includes the light the glass absorbs
            ax.plot(position, mine[:, middle] / peak[1], **OPTILAND_LINE, label="Optiland")
            row = np.unravel_index(np.argmax(theirs), theirs.shape)[0]
            marks = (np.arange(len(theirs)) - row) * pitch_um
            column = np.unravel_index(np.argmax(theirs), theirs.shape)[1]
            values = theirs[:, column] / peak[0]
            ax.plot(marks[::3], values[::3], **{**ZEMAX_MARK, "ms": 4}, label="Zemax")
        style(ax, "y (µm)", "Intensity / peak", f"{field:g}°: Huygens PSF through the peak")
    figure.tight_layout()
    return save(figure, f"zemax_{system}_diffraction")


# ----------------------------------------------------------------------- driver ---
def main(design_dir: Path) -> None:
    """Compare everything for one design."""
    warnings.filterwarnings("ignore")
    optiland_output.configure(design_dir)
    source = optiland_output.ZMX_SOURCE
    reference = zemax.reference_folder(design_dir)
    run = json.loads((reference / "run.json").read_text(encoding="utf-8"))
    results: dict[str, Any] = {
        "versions": {"optiland": metadata.version("optiland"), **run["versions"]},
        "zemax_run": run["date"],
        "figs": {},
    }
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        systems = planned_systems(run["settings"])
        if "as_authored" in systems:
            results["as_authored"] = compare_galvo(design_dir, "as_authored", source, work)
            results["figs"]["galvo"] = galvo_figure(results["as_authored"])
            detailed = run["settings"]["as_authored"]["detailed_angles_deg"]
            results["figs"]["galvo_spots"] = spots_figure(design_dir, source, work, detailed)
        if "as_authored_flat_image" in systems:
            results["as_authored_flat_image"] = compare_galvo(
                design_dir,
                "as_authored_flat_image",
                reference / "as_authored_flat_image" / "system.zmx",
                work,
            )
        for system in planned_systems(run["settings"]):
            if system not in FIELD_SYSTEMS:
                continue
            results[system], data = compare_fields(design_dir, system, source, work)
            results["figs"][f"{system}_fields"] = field_figure(data, system)
            figure = diffraction_figure(data, system)
            if figure:
                results["figs"][f"{system}_diffraction"] = figure
    path = optiland_output.OUT / "zemax_comparison.json"
    path.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
