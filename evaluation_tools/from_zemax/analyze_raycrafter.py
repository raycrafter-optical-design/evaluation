"""Run RayCrafter on a design and write the numbers to compare with Zemax's.

Usage::

    uv run python -m evaluation_tools.from_zemax.analyze_raycrafter designs/from_zemax/SMOD4.5

RayCrafter does all the calculating, through its Python interface (``raycrafter.Bench``):
nothing here works out optics. This module prepares the file (``load_system.prepare_zmx``),
sets up the fields Zemax's plots use, asks RayCrafter for the numbers and writes
``<design>/raycrafter_analysis/raycrafter_results.json``, with the versions used.

How a design must be adjusted for RayCrafter is in ``<design>/raycrafter.json``, each
adjustment with its reason, and is repeated in the results. Only designs with that file (at
present SMOD4.5, whose bespoke page reads ``raycrafter_results.json``) are analysed here; every
other design made in Zemax gets its RayCrafter numbers from ``compare_raycrafter`` alone, and for
those this module says so and writes nothing.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from raycrafter import Bench

from evaluation_tools.designs import single_file
from evaluation_tools.from_zemax.load_system import prepare_zmx
from evaluation_tools.versions import versions

RESULTS_FOLDER = "raycrafter_analysis"
RESULTS_FILE = "raycrafter_results.json"
SETTINGS_FILE = "raycrafter.json"


def widen_paraxial_lenses(bench: Bench, diameter_mm: float) -> list[str]:
    """Give every ideal lens this diameter, and say which were changed.

    A Zemax ``PARAXIAL`` surface with no aperture blocks no rays; RayCrafter blocks rays
    outside the size the file draws it.
    """
    changed = []
    for lens in [each for each in bench.elements if each.is_paraxial]:
        image_z_mm = bench.image_z_mm
        bench.delete_element(lens.index)
        new = bench.add_paraxial_lens(
            lens.focal_length_mm, lens.front_z_mm, diameter_mm=diameter_mm
        )
        bench.set_image_z(image_z_mm)
        if abs(new.front_z_mm - lens.front_z_mm) > 1e-6:
            raise RuntimeError(f"{lens.part_number} could not be put back where it was")
        changed.append(
            f"{lens.part_number} widened from {lens.clear_diameter_mm:g} to {diameter_mm:g} mm"
        )
    return changed


def set_fields(bench: Bench, angles_deg: list[float], wavelengths_nm: list[float]) -> None:
    """Make the bench's fields every angle at every wavelength, wavelength by wavelength, each
    a copy of the first field otherwise. Field 0 is the first angle at the first wavelength."""
    bench.remove_fields(list(range(1, len(bench.fields))))
    bench.select_field(0)
    combinations = [(angle, wavelength) for wavelength in wavelengths_nm for angle in angles_deg]
    bench.set_field(0, angle_deg=combinations[0][0], wavelength_nm=combinations[0][1])
    for angle, wavelength in combinations[1:]:
        bench.add_field(angle_deg=angle, wavelength_nm=wavelength)
    bench.select_field(0)


def footprint_numbers(bench: Bench, element_index: int, angles_deg: list[float]) -> dict:
    """The numbers Zemax prints on its footprint diagrams: the extremes on the back aperture
    over every field, and on the image plane for the first wavelength's fields."""
    back = bench.back_aperture_footprint(element=element_index)
    rim_x = np.concatenate([each.rim_x for each in back.field_footprints])
    rim_y = np.concatenate([each.rim_y for each in back.field_footprints])
    primary = range(len(angles_deg))  # the first wavelength's fields come first
    spots = bench.spots()
    x = np.concatenate([spots[number].drawn_position_x for number in primary])
    y = np.concatenate([spots[number].drawn_position_y for number in primary])
    chief = bench.summary().chief_ray_image_mm
    return {
        "back_aperture_x_max_abs_mm": float(np.nanmax(np.abs(rim_x))),
        "back_aperture_y_min_mm": float(np.nanmin(rim_y)),
        "back_aperture_y_max_mm": float(np.nanmax(rim_y)),
        "image_max_radius_primary_mm": float(np.max(np.hypot(x, y))),
        "image_x_max_abs_primary_mm": float(np.max(np.abs(x))),
        "image_chief_height_mm": {
            str(float(angle)): abs(float(chief[number][1]))
            for number, angle in zip(primary, angles_deg)
        },
    }


def wavefront_numbers(bench: Bench, max_angle_deg: float, points: int) -> dict:
    """RMS wavefront error (waves) and Strehl ratio against field angle, for each wavelength
    (named in µm, as the Zemax values are); None where RayCrafter gives no number."""
    result = bench.wavefront_vs_field(0, max_angle_deg=max_angle_deg, points=points)
    if result.unavailable_reason:
        raise RuntimeError(result.unavailable_reason)

    def by_wavelength(values: np.ndarray) -> dict:
        return {
            f"{wavelength / 1000:g}": [None if np.isnan(v) else float(v) for v in row]
            for wavelength, row in zip(result.wavelengths_nm, values)
        }

    return {
        "deg": [float(angle) for angle in result.angles_deg],
        "rms_waves": by_wavelength(result.rms_waves),
        "strehl": by_wavelength(result.strehl),
        "notes": result.notes,
    }


def analyze(zmx_source: Path, settings: dict) -> dict:
    """Every RayCrafter number for one Zemax file, set up as ``settings`` say."""
    bench = Bench(empty=True)
    with tempfile.TemporaryDirectory() as work_dir:
        prepared = prepare_zmx(zmx_source, Path(work_dir), unfolded=settings["unfold"]["value"])
        import_notes = bench.load_zmx(prepared)

    adjustments = []
    if settings["unfold"]["value"]:
        adjustments.append(f"Fold mirror removed: {settings['unfold']['why']}")
    widening = settings["paraxial_lens_diameter_mm"]
    for change in widen_paraxial_lenses(bench, widening["value"]):
        adjustments.append(f"{change}: {widening['why']}")

    # The file's own wavelengths, its primary one first.
    wavelengths_nm = list(dict.fromkeys(field.wavelength_nm for field in bench.fields))
    angles_deg = settings["zemax_fields_deg"]
    set_fields(bench, angles_deg, wavelengths_nm)
    back_aperture = [lens.index for lens in bench.elements if lens.is_paraxial][-1]
    sweep = settings["wavefront"]
    return {
        "versions": versions(),
        "adjustments": adjustments,
        "import_notes": import_notes,
        "zemax_comparison": footprint_numbers(bench, back_aperture, angles_deg),
        "wavefront": wavefront_numbers(bench, sweep["max_angle_deg"], sweep["points"]),
    }


def main(design_dir: Path) -> None:
    """Analyse the one Zemax file of ``design_dir`` and write the results; if the design has no
    ``raycrafter.json``, say that it needs no analysis here and write nothing."""
    settings_path = design_dir / SETTINGS_FILE
    if not settings_path.exists():
        print(
            f"skipped {design_dir}: no {SETTINGS_FILE}, so nothing to analyse here; its "
            "RayCrafter numbers come from evaluation_tools.from_zemax.compare_raycrafter"
        )
        return
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    results = analyze(single_file(design_dir, ".zmx"), settings)
    folder = design_dir / RESULTS_FOLDER
    folder.mkdir(exist_ok=True)
    (folder / RESULTS_FILE).write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print("wrote", folder / RESULTS_FILE)
    for line in results["adjustments"]:
        print("  adjusted:", line)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
