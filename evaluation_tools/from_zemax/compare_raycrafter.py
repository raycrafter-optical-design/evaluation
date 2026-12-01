"""Compare RayCrafter, as its user sees it, with our own Zemax run of a design.

Usage::

    uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/twinkle_scan_lens

RayCrafter does all its own calculating (``raycrafter.Bench``) and draws its own plots
(``Bench.plot``, what its window shows); here Zemax's points are only drawn over them. It is the
commit of RayCrafter's ``dev`` branch pinned in ``pyproject.toml``, recorded in the result.

Both comparisons use flat images, as RayCrafter's image plane is flat:

* ``field_sweep_flat_image``: the file Zemax saved, with its own fields.
* ``as_authored_flat_image``: the galvo scan. RayCrafter's ZMX import refuses a tilted galvo
  (raycrafter #168), so it is given the straight file with a beam at the equivalent angle for
  each galvo angle (``equivalent_angle_deg``). Everything after the galvo is rotationally
  symmetric, so distances from the axis, spot sizes and wavefronts are comparable.

Writes ``raycrafter_analysis/zemax_comparison.json`` and ``raycrafter_analysis/figs/*.png``.
"""

from __future__ import annotations

import json
import math
import sys
import warnings
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from raycrafter import Bench

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.make_zemax_reference import FIELD_SCAN_POINTS
from evaluation_tools.versions import versions

SYSTEM = "field_sweep_flat_image"
GALVO_SYSTEM = "as_authored_flat_image"
ZEMAX = {"color": "#1a1a1a", "ls": "none", "marker": "o", "ms": 6, "mfc": "none", "zorder": 10}
ZEMAX_SECOND = {**ZEMAX, "marker": "s"}


def equivalent_angle_deg(galvo_deg: float) -> float:
    """Angle to the axis of the beam off a 45 degree mirror turned by ``galvo_deg``.

    The mirror turns about the line in its face that lies in the plane of the fold, so the beam
    leaves along (cos^2 t, sqrt(2) sin t cos t, sin^2 t).
    """
    return math.degrees(math.acos(math.cos(math.radians(galvo_deg)) ** 2))


def open_bench(design_dir: Path) -> tuple[Bench, list[str]]:
    """The field sweep with a flat image, as RayCrafter imports it, and its import notes."""
    bench = Bench(empty=True)
    notes = bench.load_zmx(zemax.reference_folder(design_dir) / SYSTEM / "system.zmx")
    return bench, list(notes)


def worst(ours: np.ndarray, theirs: np.ndarray) -> float:
    """Largest absolute difference."""
    return float(np.nanmax(np.abs(np.asarray(ours) - np.asarray(theirs))))


def compare_mtf(result: Any, theirs: dict) -> dict:
    """Worst difference of an MTF up to RayCrafter's highest frequency, or why there is none."""
    if not len(result.frequency):
        return {"none": result.unavailable_reason or "empty, with no reason given"}
    differences = {}
    for name in ("tangential", "sagittal"):
        frequency, values = theirs[name.capitalize()]
        inside = frequency <= result.frequency[-1]
        ours = np.interp(frequency[inside], result.frequency, getattr(result, name))
        differences[name] = worst(ours, values[inside])
    return differences


def compare_fields(bench: Bench, design_dir: Path) -> dict:
    """Every quantity of the field sweep."""
    folder = zemax.reference_folder(design_dir) / SYSTEM
    numbers = zemax.read_table(folder / "fields.csv")
    scan = zemax.read_table(folder / "field_scan.csv")
    largest = numbers[-1]["field_y_deg"]
    summary = bench.summary()
    rms = bench.rms_vs_field(max_angle_deg=largest, points=FIELD_SCAN_POINTS)
    wavefront = bench.wavefront_vs_field(max_angle_deg=largest, points=FIELD_SCAN_POINTS)
    f_tan = zemax.curves(folder / "field_curvature_distortion_f_tan_curves.csv")
    f_theta = zemax.curves(folder / "field_curvature_distortion_f_theta_curves.csv")
    distortion = bench.distortion()
    curvature = bench.field_curvature()
    inside = curvature.angles <= largest

    def curvature_difference(shift: np.ndarray, name: str) -> dict:
        ours = -shift[inside]  # RayCrafter: focus from the image plane; Zemax: the other way
        theirs = np.interp(curvature.angles[inside], *f_tan[name])
        return {
            "worst_difference_mm": worst(ours, theirs),
            "worst_difference_from_axis_mm": worst(ours - ours[0], theirs - theirs[0]),
        }

    result: dict[str, Any] = {
        "effective_focal_length_mm": {
            "zemax": numbers[0]["effective_focal_length_mm"],
            "raycrafter": summary.effective_focal_length_mm,
        },
        "f_number": {
            "zemax": numbers[0]["image_space_f_number"],
            "raycrafter": summary.f_number,
        },
        "chief_ray_height_worst_difference_mm": worst(
            [abs(y) for _, y in summary.chief_ray_image_mm],
            [abs(row["chief_y_mm"]) for row in numbers],
        ),
        "rms_spot_mm": {
            "field_deg": rms.angles_deg.tolist(),
            "zemax": zemax.column(scan, "rms_spot_centroid_mm").tolist(),
            "raycrafter": np.asarray(rms.rms_radius[0]).tolist(),
        },
        "rms_wavefront_waves": {
            "zemax": zemax.column(scan, "rms_wavefront_centroid_waves").tolist(),
            "raycrafter": np.asarray(wavefront.rms_waves[0]).tolist(),
        },
        "strehl": {
            "zemax_from_rms_wavefront": zemax.curves(folder / "strehl_vs_field_curves.csv")[
                "0.9200"
            ][1].tolist(),
            "raycrafter": np.asarray(wavefront.strehl[0]).tolist(),
        },
        "distortion_worst_difference_percent": {
            "f_tan": worst(
                distortion.f_tan_percent, np.interp(distortion.angles_deg, *f_tan["Distortion"])
            ),
            "f_theta": worst(
                distortion.f_theta_percent, np.interp(distortion.angles_deg, *f_theta["Distortion"])
            ),
        },
        "grid_distortion_largest_percent": {
            "zemax": worst(zemax.grid_distortion_percent(folder / "grid_distortion.txt"), 0.0),
            "raycrafter": abs(distortion.max_distortion_percent),
        },
        "field_curvature": {
            "tangential": curvature_difference(curvature.tangential_shift, "Tan Shift"),
            "sagittal": curvature_difference(curvature.sagittal_shift, "Sag Shift"),
        },
        "fields": [],
    }
    for index, number in enumerate(numbers):
        details = zemax.field_folder(design_dir, SYSTEM, number["field_y_deg"])
        theirs = zemax.curves(details / "fft_mtf_curves.csv")
        psf = bench.psf(index)
        fan = bench.ray_fan(index)
        fans = zemax.curves(details / "ray_fan_curves.csv")
        tangential = next(curve for name, curve in fans.items() if name.startswith("Tangential"))
        result["fields"].append(
            {
                "field_deg": number["field_y_deg"],
                "mtf_worst_difference": compare_mtf(bench.mtf(index), theirs),
                "all_wavelengths_mtf_worst_difference": compare_mtf(
                    bench.polychromatic_mtf(index), theirs
                ),
                "strehl": {
                    "zemax_huygens": zemax.huygens_strehl(details / "huygens_psf.txt"),
                    "raycrafter": float(psf.strehl),
                },
                "ray_fan_worst_difference_mm": worst(
                    fan.tangential_error, np.interp(fan.pupil, *tangential) / 1000
                ),
            }
        )
    return result


def compare_galvo(bench: Bench, design_dir: Path) -> dict:
    """The galvo scan, with a beam at the equivalent angle for each galvo angle."""
    folder = zemax.reference_folder(design_dir) / GALVO_SYSTEM
    numbers = zemax.read_table(folder / "configurations.csv")
    seen: dict[float, dict] = {row["galvo_angle_deg"]: row for row in numbers}
    angles = sorted(angle for angle in seen if angle >= 0)
    bench.remove_fields(list(range(1, len(bench.fields))))
    bench.set_field(0, angle_deg=equivalent_angle_deg(angles[0]))
    for angle in angles[1:]:
        bench.add_field(angle_deg=equivalent_angle_deg(angle))
    summary = bench.summary()
    rows = []
    for index, angle in enumerate(angles):
        theirs = seen[angle]
        psf = bench.psf(index)
        rows.append(
            {
                "galvo_angle_deg": angle,
                "equivalent_angle_deg": equivalent_angle_deg(angle),
                "chief_distance_from_axis_mm": {
                    "zemax": math.hypot(theirs["chief_x_mm"], theirs["chief_y_mm"]),
                    "raycrafter": math.hypot(*summary.chief_ray_image_mm[index]),
                },
                "rms_spot_mm": {
                    "zemax": theirs["rms_spot_centroid_mm"],
                    "raycrafter": summary.rms_spot_radius_um[index] / 1000,
                },
                "rms_wavefront_waves": {
                    "zemax": theirs["rms_wavefront_centroid_waves"],
                    "raycrafter": float(psf.rms_wavefront_waves),
                },
            }
        )
    return {"angles": rows}


# --------------------------------------------------------------------- figures ---
def save(figure: Any, folder: Path, name: str) -> str:
    """Save a figure into ``figs/`` and close it."""
    (folder / "figs").mkdir(parents=True, exist_ok=True)
    figure.savefig(folder / "figs" / f"{name}.png", dpi=130)
    plt.close(figure)
    return f"figs/{name}.png"


def overlay_figures(bench: Bench, design_dir: Path, output: Path) -> dict[str, str]:
    """RayCrafter's own plots with Zemax's points over them."""
    folder = zemax.reference_folder(design_dir) / SYSTEM
    scan = zemax.read_table(folder / "field_scan.csv")
    angle = zemax.column(scan, "field_y_deg")
    f_tan = zemax.curves(folder / "field_curvature_distortion_f_tan_curves.csv")
    f_theta = zemax.curves(folder / "field_curvature_distortion_f_theta_curves.csv")
    last = len(bench.fields) - 1
    figures = {}

    def finish(figure: Any, name: str, axes: Any) -> None:
        axes.legend(fontsize=8)
        figures[name] = save(figure, output, name)

    figure = bench.plot("rms_vs_field", 0)
    axes = figure.axes[0]
    scale = micrometres_or_millimetres(axes)
    axes.plot(angle, zemax.column(scan, "rms_spot_centroid_mm") * scale, **ZEMAX, label="Zemax")
    finish(figure, "rms_vs_field", axes)

    figure = bench.plot("wavefront_vs_field", 0)
    for axes in figure.axes:
        if "rms" in axes.get_ylabel().lower() or "wave" in axes.get_ylabel().lower():
            values = zemax.column(scan, "rms_wavefront_centroid_waves")
            axes.plot(angle, values, **ZEMAX, label="Zemax")
        else:
            x, y = zemax.curves(folder / "strehl_vs_field_curves.csv")["0.9200"]
            axes.plot(x, y, **ZEMAX, label="Zemax (from RMS wavefront)")
        axes.legend(fontsize=8)
    figures["wavefront_vs_field"] = save(figure, output, "wavefront_vs_field")

    figure = bench.plot("distortion", 0)
    axes = figure.axes[0]
    for curve, mark, name in ((f_tan, ZEMAX, "f-tan"), (f_theta, ZEMAX_SECOND, "f-theta")):
        x, y = curve["Distortion"]
        points = (y, x) if "%" in axes.get_xlabel() else (x, y)
        axes.plot(points[0][::10], points[1][::10], **mark, label=f"Zemax, {name}")
    finish(figure, "distortion", axes)

    figure = bench.plot("field_curvature", 0)
    axes = figure.axes[0]
    for name, mark in (("Tan Shift", ZEMAX), ("Sag Shift", ZEMAX_SECOND)):
        x, y = f_tan[name]
        points = (-y, x) if "mm" in axes.get_xlabel() else (x, -y)
        axes.plot(points[0][::10], points[1][::10], **mark, label=f"Zemax, {name} (sign turned)")
    finish(figure, "field_curvature", axes)

    for index in (0, last // 2, last):
        field = bench.fields[index].angle_deg
        details = zemax.field_folder(design_dir, SYSTEM, field)
        theirs = zemax.curves(details / "fft_mtf_curves.csv")
        for kind in ("mtf", "colour_mtf"):
            figure = bench.plot(kind, index)
            axes = figure.axes[0]
            limit = axes.get_xlim()
            for name, mark in (("Tangential", ZEMAX), ("Sagittal", ZEMAX_SECOND)):
                x, y = theirs[name]
                axes.plot(x[::15], y[::15], **mark, label=f"Zemax, {name.lower()}")
            axes.set_xlim(limit if limit[1] > 2 else (0, theirs["Tangential"][0][-1]))
            finish(figure, f"{kind}_field_{index + 1}", axes)
    return figures


def micrometres_or_millimetres(axes: Any) -> float:
    """What to multiply a value in mm by, to draw it on these axes."""
    label = axes.get_ylabel()
    return 1000.0 if "µm" in label or "μm" in label or "um" in label else 1.0


def galvo_figure(galvo: dict, output: Path) -> str:
    """The galvo scan: distance from the axis (difference), RMS spot and RMS wavefront."""
    rows = galvo["angles"]
    angle = [row["galvo_angle_deg"] for row in rows]
    figure, axes = plt.subplots(1, 3, figsize=(12.5, 3.8))
    difference = [
        abs(
            row["chief_distance_from_axis_mm"]["raycrafter"]
            - row["chief_distance_from_axis_mm"]["zemax"]
        )
        for row in rows
    ]
    axes[0].semilogy(angle, np.maximum(difference, 1e-16), "o", color="#2a78d6")
    axes[0].set_title("Chief ray: |RayCrafter - Zemax|", fontsize=10)
    axes[0].set_ylabel("Distance from the axis (mm)")
    for ax, key, scale, label in (
        (axes[1], "rms_spot_mm", 1000, "RMS spot radius (µm)"),
        (axes[2], "rms_wavefront_waves", 1, "RMS wavefront (waves)"),
    ):
        ours = [scale * row[key]["raycrafter"] for row in rows]
        theirs = [scale * row[key]["zemax"] for row in rows]
        ax.plot(angle, ours, color="#2a78d6", lw=2, label="RayCrafter (equivalent beams)")
        ax.plot(angle, theirs, **ZEMAX, label="Zemax")
        ax.set_ylabel(label)
        ax.set_ylim(bottom=0)
        ax.legend(fontsize=8, frameon=False)
    for ax in axes:
        ax.set_xlabel("Galvo angle (deg)")
        ax.grid(color="#e5e5e5", lw=0.8)
    figure.tight_layout()
    return save(figure, output, "galvo_scan")


def main(design_dir: Path) -> None:
    """Compare everything for one design."""
    warnings.filterwarnings("ignore")
    output = design_dir / "raycrafter_analysis"
    output.mkdir(exist_ok=True)
    bench, notes = open_bench(design_dir)
    results: dict[str, Any] = {
        "versions": versions(),
        "raycrafter_branch": "dev (not the release on PyPI)",
        "import_notes": notes,
        SYSTEM: compare_fields(bench, design_dir),
        "figs": overlay_figures(bench, design_dir, output),
    }
    bench, _ = open_bench(design_dir)
    results[GALVO_SYSTEM] = compare_galvo(bench, design_dir)
    results["figs"]["galvo_scan"] = galvo_figure(results[GALVO_SYSTEM], output)
    path = output / "zemax_comparison.json"
    path.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
