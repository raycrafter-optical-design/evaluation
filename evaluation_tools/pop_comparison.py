"""Zemax's Physical Optics Propagation (POP) MTF against RayCrafter's and Zemax's other two
(evaluation #160).

Where Zemax's FFT and Huygens MTFs disagree by more than the scale S (SMOD4.5, fold_SMOD45,
asphere_ACL2520U), POP was proposed as the tie-breaker: it carries the wave itself and uses
neither shortcut. This module checks whether the stored POP result can be trusted, works out its
MTF (``pop_mtf.py``), and writes how far RayCrafter and each Zemax method are from it, so that
the page can show it (``pages/zemax_spread.py``). Nothing here changes a verdict or a tolerance.

Usage::

    uv run python -m evaluation_tools.pop_comparison designs/from_zemax/SMOD4.5 ...

RayCrafter's MTF comes from ``raycrafter.Bench.mtf`` as in the comparison scripts; nothing here
works out optics for it. Writes ``<design>/raycrafter_analysis/pop/pop_mtf.json`` and
``pop_mtf_field_<n>.png`` there: a folder of its own, because the comparison scripts clear
``figs/`` when they run.

What is checked, for each POP field:

* **The pupil.** The beam is a round top hat if the power in the image equals the area of a
  circle of the pupil's radius (a square of the same half-width has 4/pi times that area).
* **The pupil's sampling**: pixels across the entrance pupil, from the array width the run logged.
* **The image's sampling**: the Nyquist frequency of the image pixel against the highest
  frequency the traced rays allow (their spread in direction cosine over the wavelength, the
  frequency at which any MTF of that cone ends), and the energy at the window's edge.
* **The cutoff.** An MTF cannot reach past the frequency the rays' cone allows; POP's does where
  its beam is not that cone.
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools import pop_mtf
from evaluation_tools.from_raycrafter.mtf_cutoff import NOTHING
from evaluation_tools.from_zemax import zemax_reference as zemax

AZIMUTHS = ("tangential", "sagittal")
POP_FOLDER = "pop"
RESULT_FOLDER = "pop"
RESULT_FILE = "pop_mtf.json"
# Where the traced rays end an MTF, POP's may exceed it by this much before it is called a
# result of the beam rather than of noise (the same "nothing" as ``mtf_cutoff``, 100 times over).
ABOVE_CUTOFF_NOTHING = 100 * NOTHING
# How far past the cutoff the frequencies looked at start, as a fraction of it: an MTF that is
# really at the cutoff has fallen to nothing within a step or two of it.
CUTOFF_MARGIN = 0.05


def ray_cutoff_per_mm(rays: dict[str, np.ndarray], wavelength_um: float) -> dict[str, float]:
    """The highest frequency any MTF of this beam can have, along y and along x.

    The image of a cone of rays is made of the plane waves in it, whose transverse wavenumbers
    run from the least to the greatest direction cosine; the MTF is the autocorrelation of that
    range, so it ends at its width over the wavelength (``2 NA / wavelength`` for a symmetric
    cone).

    Parameters
    ----------
    rays : dict
        Zemax's rays at the image for one field (``zemax_reference.rays_by``): ``L``, ``M``
        (direction cosines) and ``vignetteCode`` (0 where the ray gets through).
    wavelength_um : float
        The wavelength in the image's medium units (micrometres), as of the run.

    Returns
    -------
    dict
        ``tangential`` (from M, along y) and ``sagittal`` (from L, along x), in cycles/mm.
    """
    through = (rays["vignetteCode"] == 0) & np.isfinite(rays["L"]) & np.isfinite(rays["M"])
    wavelength_mm = wavelength_um * 1e-3
    return {
        "tangential": float(np.ptp(rays["M"][through]) / wavelength_mm),
        "sagittal": float(np.ptp(rays["L"][through]) / wavelength_mm),
    }


def pop_trust(
    path: Path, run_record: dict[str, Any], field: int, cutoff_per_mm: dict[str, float]
) -> dict[str, Any]:
    """Whether one POP field's stored irradiance can give an MTF, and what is wrong if not.

    Parameters
    ----------
    path : pathlib.Path
        ``field_<n>_irradiance.csv.gz`` (or ``.csv``).
    run_record : dict
        ``pop_run.json``: ``sampling``, ``semi_diameter_mm`` and, for each field,
        ``array_width_mm`` (the beam array at the start).
    field : int
        The field number (as in the file name).
    cutoff_per_mm : dict
        ``ray_cutoff_per_mm`` of the same field.

    Returns
    -------
    dict
        The numbers (``power_over_circle``, ``pupil_pixels_across``, ``pixel_um``,
        ``nyquist_per_mm``, ``ray_cutoff_per_mm``, ``pop_mtf_beyond_cutoff``...), ``problems``
        (plain-words reasons the MTF is not to be relied on; empty if there are none) and
        ``problem_kinds`` (``beyond_cutoff``, ``pixel_too_coarse``).
    """
    grid, header = pop_mtf.read_irradiance(path)
    numbers = pop_mtf.grid_numbers(grid, header)
    radius_mm = float(run_record["semi_diameter_mm"])
    circle_mm2 = math.pi * radius_mm**2
    square_mm2 = (2 * radius_mm) ** 2
    start_width_mm = float(run_record["per_field"][str(field)]["array_width_mm"][0])
    pupil_pixels = 2 * radius_mm / (start_width_mm / int(run_record["sampling"]))
    curves = pop_mtf.curves_of(path)
    highest = {}
    for name, azimuth in (("Tangential", "tangential"), ("Sagittal", "sagittal")):
        frequency, values = curves[name]
        beyond = frequency > cutoff_per_mm[azimuth] * (1 + CUTOFF_MARGIN)
        highest[azimuth] = float(values[beyond].max()) if beyond.any() else math.nan
    nyquist = {"tangential": numbers["nyquist_per_mm"][1], "sagittal": numbers["nyquist_per_mm"][0]}
    problems = []
    kinds = []
    if any(value > ABOVE_CUTOFF_NOTHING for value in highest.values() if math.isfinite(value)):
        worst = max(value for value in highest.values() if math.isfinite(value))
        kinds.append("beyond_cutoff")
        problems.append(
            f"its MTF reaches {worst:.3f} beyond the {min(cutoff_per_mm.values()):.0f} cycles/mm "
            "at which the traced rays' cone ends, where no MTF of that cone can be above nothing"
        )
    short = [name for name in AZIMUTHS if nyquist[name] < cutoff_per_mm[name]]
    if short:
        kinds.append("pixel_too_coarse")
        problems.append(
            f"its image pixel ({numbers['pixel_um'][0]:.2f} um) allows only "
            f"{min(nyquist.values()):.0f} cycles/mm, below the {min(cutoff_per_mm.values()):.0f} "
            "the rays' cone reaches, so the PSF is under-sampled and folds back on itself"
        )
    return {
        "sampling": int(run_record["sampling"]),
        "pupil_semi_diameter_mm": radius_mm,
        "pupil_pixels_across": float(pupil_pixels),
        "power_over_circle": numbers["power"] / circle_mm2,
        "power_over_square": numbers["power"] / square_mm2,
        "pixel_um": numbers["pixel_um"],
        "window_um": numbers["window_um"],
        "nyquist_per_mm": nyquist,
        "edge_energy_fraction": numbers["edge_energy_fraction"],
        "ray_cutoff_per_mm": cutoff_per_mm,
        "pop_mtf_beyond_cutoff": highest,
        "problem_kinds": kinds,
        "problems": problems,
    }


def worst_difference(ours: np.ndarray, theirs: np.ndarray) -> float:
    """The largest absolute difference (NaN where nothing is compared)."""
    return float(np.max(np.abs(ours - theirs))) if len(ours) else math.nan


def compare_mtf_curves(
    frequency: np.ndarray,
    raycrafter: dict[str, np.ndarray],
    fft: dict[str, tuple[np.ndarray, np.ndarray]],
    huygens: dict[str, tuple[np.ndarray, np.ndarray]],
    popped: dict[str, tuple[np.ndarray, np.ndarray]],
) -> dict[str, Any]:
    """How far RayCrafter's MTF and each Zemax method's are from POP's, azimuth by azimuth.

    The frequencies are RayCrafter's own, up to the highest of Zemax's FFT curve and of POP's
    (its Nyquist frequency); every curve is read there by straight lines between its points,
    as the other MTF rows do.

    Parameters
    ----------
    frequency : numpy.ndarray
        RayCrafter's frequencies (cycles/mm).
    raycrafter : dict
        ``tangential`` and ``sagittal`` MTF at those frequencies.
    fft, huygens, popped : dict
        ``Tangential`` and ``Sagittal`` as (frequency, modulation), as ``zemax_reference.curves``.

    Returns
    -------
    dict
        For each azimuth: ``frequencies_compared``, ``highest_frequency_per_mm`` and the worst
        differences ``raycrafter_from_pop``, ``zemax_fft_from_pop``, ``zemax_huygens_from_pop``
        (each also from RayCrafter) and ``closest_to_pop`` (which of the three is nearest).
    """
    result: dict[str, Any] = {}
    for azimuth in AZIMUTHS:
        name = azimuth.capitalize()
        limit = min(fft[name][0][-1], huygens[name][0][-1], popped[name][0][-1])
        inside = frequency <= limit
        at = frequency[inside]
        pop_there = np.interp(at, *popped[name])
        entry = {
            "frequencies_compared": int(inside.sum()),
            "highest_frequency_per_mm": float(at[-1]) if len(at) else math.nan,
            "raycrafter_from_pop": worst_difference(raycrafter[azimuth][inside], pop_there),
            "zemax_fft_from_pop": worst_difference(np.interp(at, *fft[name]), pop_there),
            "zemax_huygens_from_pop": worst_difference(np.interp(at, *huygens[name]), pop_there),
            "raycrafter_from_zemax_fft": worst_difference(
                raycrafter[azimuth][inside], np.interp(at, *fft[name])
            ),
            "raycrafter_from_zemax_huygens": worst_difference(
                raycrafter[azimuth][inside], np.interp(at, *huygens[name])
            ),
            "zemax_fft_from_huygens": worst_difference(
                np.interp(at, *fft[name]), np.interp(at, *huygens[name])
            ),
        }
        distances = {
            "RayCrafter": entry["raycrafter_from_pop"],
            "Zemax FFT": entry["zemax_fft_from_pop"],
            "Zemax Huygens": entry["zemax_huygens_from_pop"],
        }
        entry["closest_to_pop"] = min(distances, key=distances.get)
        result[azimuth] = entry
    return result


def values_at_widest_gap(
    at_widest: dict[str, dict[str, float]], popped: dict[str, tuple[np.ndarray, np.ndarray]]
) -> dict[str, dict[str, float]]:
    """Each azimuth's numbers at the frequency where Zemax's own two MTFs differ most, with
    POP's added (NaN beyond its Nyquist frequency). ``at_widest`` is the comparison's
    ``zemax_two_methods``."""
    found = {}
    for azimuth in AZIMUTHS:
        record = at_widest[azimuth]
        frequency, values = popped[azimuth.capitalize()]
        found[azimuth] = record | {
            "pop": float(np.interp(record["frequency_per_mm"], frequency, values, right=np.nan))
        }
    return found


# ------------------------------------------------------------------------------ the run ---
def design_system(design_dir: Path) -> str:
    """The Zemax system the design's MTF rows are of."""
    if design_dir.parent.name == "from_zemax":
        from evaluation_tools.from_zemax.compare_raycrafter import system_of

        return system_of(design_dir)
    from evaluation_tools.from_raycrafter.compare_zemax import SYSTEM

    return SYSTEM


def open_bench(design_dir: Path) -> Any:
    """RayCrafter's bench for the design, as the comparison scripts open it."""
    if design_dir.parent.name == "from_zemax":
        from evaluation_tools.from_zemax.compare_raycrafter import open_bench as open_zemax_bench

        return open_zemax_bench(design_dir)[0]
    from raycrafter import Bench

    from evaluation_tools.from_raycrafter.compare_zemax import (
        RECORD_FILE,
        drop_fields_the_export_merges,
    )

    record = json.loads((design_dir / RECORD_FILE).read_text(encoding="utf-8"))
    bench = Bench(empty=True)
    bench.load_project(design_dir / record["raycrafter"])
    drop_fields_the_export_merges(bench)
    return bench


def raycrafter_field_index(bench: Any, angle_deg: float, wavelength_nm: float) -> int:
    """The bench's field at this angle and wavelength."""
    from evaluation_tools.from_zemax.compare_raycrafter import field_index

    return field_index(bench, angle_deg, wavelength_nm)


def compare_field(
    design_dir: Path, bench: Any, system: str, run_record: dict, field: int
) -> tuple[dict[str, Any], dict[str, Any]]:
    """One POP field of a design.

    Returns
    -------
    tuple
        The field's entry for ``pop_mtf.json`` (trust, differences, the numbers at the widest
        gap), and the curves it was worked out from (for the plot).
    """
    from evaluation_tools.from_zemax.zemax_reference import field_folder
    from evaluation_tools.zemax_spread import mtf_two_methods

    reference = zemax.reference_folder(design_dir)
    folder = reference / system
    numbers = zemax.read_table(folder / "fields.csv")
    row = next(each for each in numbers if int(each["field"]) == field)
    unit = zemax.field_unit(numbers)
    angle = float(row[f"field_y_{unit}"])
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    run = json.loads((reference / "run.json").read_text(encoding="utf-8"))
    wavelength_number = int(run["settings"]["sampling"].get("wavelength", 1))
    wavelength_um = float(description["wavelengths_um"][wavelength_number - 1]["wavelength"])
    details = field_folder(design_dir, system, angle, unit)
    # Zemax's printed table where it is its plotted series, only finer (#263, #275)
    fft = zemax.mtf_to_compare(details, "fft")[0]
    huygens = zemax.mtf_to_compare(details, "huygens")[0]
    path = pop_mtf.irradiance_files(reference / POP_FOLDER)[field]
    popped = pop_mtf.curves_of(path)
    header = pop_mtf.read_irradiance(path)[1]
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")[row["field"]]
    cutoff = ray_cutoff_per_mm(rays, wavelength_um)
    ours = bench.mtf(raycrafter_field_index(bench, angle, 1000 * wavelength_um))
    frequency = np.asarray(ours.frequency)
    raycrafter = {name: np.asarray(getattr(ours, name)) for name in AZIMUTHS}
    result = {
        "pop_field": field,
        "field": f"{angle:g} {unit}",
        "wavelength_um": wavelength_um,
        "pop_wavelength_number": int(header["wavelength_number"]),
        "run_wavelength_number": wavelength_number,
        "trust": pop_trust(path, run_record, field, cutoff),
        "differences": compare_mtf_curves(frequency, raycrafter, fft, huygens, popped),
        "at_widest_gap": values_at_widest_gap(mtf_two_methods(ours, fft, huygens), popped),
    }
    return result, {"ours": ours, "fft": fft, "huygens": huygens, "popped": popped}


def run_record_of(reference: Path) -> dict:
    """``pop_run.json`` of a design."""
    return json.loads((reference / POP_FOLDER / "pop_run.json").read_text(encoding="utf-8"))


def draw(bench: Any, index: int, curves: dict, output: Path, field: int) -> str:
    """The MTF plot of one POP field: RayCrafter's, Zemax's two and POP's. Returns its path
    relative to ``raycrafter_analysis/``."""
    import matplotlib.pyplot as plt

    from evaluation_tools import plot_style  # noqa: F401 - the site's lettering on every figure
    from evaluation_tools.mtf_plot import plot_pop_mtf, plot_zemax_mtf

    figure = bench.plot("mtf", index)
    axes = figure.axes[0]
    plot_zemax_mtf(axes, curves["fft"], curves["huygens"])
    # POP has nothing beyond its Nyquist frequency, so the plot stops just past it where that is
    # under Zemax's table (asphere_ACL2520U)
    nyquist = min(curves["popped"][name][0][-1] for name in ("Tangential", "Sagittal"))
    axes.set_xlim(0, min(curves["fft"]["Tangential"][0][-1], 1.15 * nyquist))
    plot_pop_mtf(axes, curves["popped"])
    axes.legend(fontsize=7)
    name = f"pop_mtf_field_{field}.png"
    (output / RESULT_FOLDER).mkdir(parents=True, exist_ok=True)
    figure.savefig(output / RESULT_FOLDER / name, dpi=130)
    plt.close(figure)
    return f"{RESULT_FOLDER}/{name}"


def compare_design(design_dir: Path) -> Path:
    """Compare every POP field a design has and write ``pop/pop_mtf.json``; return its path."""
    reference = zemax.reference_folder(design_dir)
    record = run_record_of(reference)
    system = design_system(design_dir)
    bench = open_bench(design_dir)
    output = design_dir / "raycrafter_analysis"
    fields = []
    for field in pop_mtf.irradiance_files(reference / POP_FOLDER):
        entry, curves = compare_field(design_dir, bench, system, record, field)
        wavelength_nm = 1000 * entry["wavelength_um"]
        angle = float(entry["field"].split()[0])
        index = raycrafter_field_index(bench, angle, wavelength_nm)
        entry["figure"] = draw(bench, index, curves, output, field)
        fields.append(entry)
    result = {
        "design": design_dir.name,
        "pop_settings": {
            "sampling": record["sampling"],
            "semi_diameter_mm": record["semi_diameter_mm"],
            "beam": "Top Hat, waist set to the pupil semi-diameter",
            # None where OpticStudio chose the start array itself
            "array_width_pupil_diameters": record.get("array_width_pupil_diameters"),
        },
        "fields": fields,
    }
    target = output / RESULT_FOLDER / RESULT_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return target


def main() -> None:
    """Run the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("designs", nargs="+", type=Path, help="design folders")
    options = parser.parse_args()
    warnings.filterwarnings("ignore")
    for design_dir in options.designs:
        print("wrote", compare_design(design_dir.resolve()))


if __name__ == "__main__":
    main()
