"""The Strehl ratio and RMS wavefront at every scan position of an instrument with a Gaussian beam,
beside Zemax's, and what makes them differ (raycrafter #601, #606).

The verdict table scores both only with the scanners at rest. Zemax's run has them in every
configuration. Three things are set beside each other there: Zemax's numbers, RayCrafter's, and those
of ``zmx_plain_trace``, which follows the exported file and is neither program's.

- **Strehl ratio.** Zemax gives the highest pixel of its Huygens PSF; the peak lies between two. So
  RayCrafter's is read on Zemax's pixels too (``strehl_on_grid``).
- **RMS wavefront.** Zemax measures it from the sphere of its exit pupil, a fraction of a millimetre
  from the image here, and counts the rays that openings stop (evaluation #72). The plain trace is
  given both, and Zemax's weight for each ray, the beam's amplitude.
- **Zernike terms at rest** (``zernike_numbers``, the Diesel2p). Zemax's 37 terms leave part of its
  wavefront out, so they cannot be read exactly inside RayCrafter's smaller circle; its Wavefront Map
  can (``zemax_beam.zernike_inside_circle``).

Run from the repository root (under a minute a design)::

    uv run python -m evaluation_tools.from_raycrafter.scan_positions_check [<design> ...]

It writes ``raycrafter_analysis/scan_positions_check.json``, which the page reads
(``pages/predictions_section.py``), and for the Diesel2p the numbers predicted before its run
(``PREDICTED``) beside Zemax's, ``predictions_check.json``.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT, load_json
from evaluation_tools.from_raycrafter.spot_convergence import pupil_quadrature
from evaluation_tools.from_raycrafter.zmx_plain_trace import (
    ExportedFile,
    TracedRays,
    in_configuration,
    read_file,
    trace,
)
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_beam import (
    zernike_inside_circle,
    zernike_on_smaller_circle,
)

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
OUTPUT = "Zemax_reference_output"
CHECKED = "raycrafter_analysis/scan_positions_check.json"
PREDICTIONS_CHECKED = "raycrafter_analysis/predictions_check.json"
FAR_MM = 1e5  # a sphere this far away is a plane
DIESEL2P = "diesel2p"
DESIGNS = (DIESEL2P, "twinkle")
AT_REST = {DIESEL2P: 5, "twinkle": 13}  # the configuration

# What RayCrafter gave before the Diesel2p's run with a Gaussian beam (its ``zemax_analyses.md``): in
# each configuration the RMS wavefront (waves) and the Strehl ratio on Zemax's pixels, and the MTF at rest.
PREDICTED = {
    1: (0.537, 0.086),
    2: (0.0430, 0.915),
    3: (0.536, 0.088),
    4: (0.0385, 0.930),
    5: (0.0437, 0.928),
    6: (0.0384, 0.916),
    7: (0.537, 0.086),
    8: (0.0430, 0.910),
    9: (0.535, 0.089),
}
PREDICTED_MTF = {100.0: 0.945, 200.0: 0.817, 400.0: 0.486, 600.0: 0.208, 800.0: 0.057}
STREHL_LIMIT = 0.01
MTF_LIMIT = 0.005  # a match on the site
# Zernike terms that do not change around the axis, by their place in Zemax's list (Z1, Z4, Z11, Z22,
# Z37), and the grid of rays that gives Zemax's
ROUND_TERMS = np.array([0, 3, 10, 21, 36])
ZEMAX_GRID = 128


class Beam(NamedTuple):
    """The light of a design's file: its entrance pupil's radius, its wavelength (mm) and Zemax's
    Gaussian factor G, the amplitude being ``exp(-G r^2)`` at r of the radius."""

    radius_mm: float
    wavelength_mm: float
    factor: float


def beam_of(folder: Path) -> Beam:
    """The light Zemax held (``system.json`` and ``fields.csv``)."""
    system = load_json(folder / OUTPUT / "as_exported" / "system.json")
    first = zemax.read_table(folder / OUTPUT / "as_exported" / "fields.csv")[0]
    wavelength_um = load_json(folder / "design.json")["wavelengths_um"][0]
    return Beam(
        first["entrance_pupil_diameter_mm"] / 2.0,
        wavelength_um / 1000.0,
        float(system["apodization_factor"]),
    )


def index_reader(folder: Path) -> dict[str, Any]:
    """``trace``'s argument for the glasses' indices: RayCrafter's, where the design has them written
    down (``predictions.json``), or none, for ``trace``'s own (the Diesel2p's glasses)."""
    path = folder / "predictions.json"
    return {"index_of": load_json(path)["glass_indices"].__getitem__} if path.exists() else {}


def waves_on_sphere(rays: TracedRays, radius_mm: float, wavelength_mm: float) -> np.ndarray:
    """Each ray's phase (waves, 0 for the first, the chief ray) on the sphere about the chief ray's
    point that is ``radius_mm`` from it. Not a number for a ray that does not meet it."""
    from_chief = rays.points - rays.points[0]
    along = np.sum(from_chief * rays.directions, axis=1)
    with np.errstate(invalid="ignore"):
        to_sphere = -along + np.sqrt(along**2 - np.sum(from_chief**2, axis=1) + radius_mm**2)
    phase_mm = rays.path_mm + rays.index * to_sphere
    return (phase_mm - phase_mm[0]) / wavelength_mm


def rms_without_tilt(waves: np.ndarray, x: np.ndarray, y: np.ndarray, weight: np.ndarray) -> float:
    """The weighted RMS of a wavefront, its mean and tilt taken away; rays of no weight are left out."""
    counted = (weight > 0) & np.isfinite(waves)
    share = np.sqrt(weight[counted] / weight[counted].sum())
    terms = np.column_stack([np.ones(counted.sum()), x[counted], y[counted]]) * share[:, None]
    values = waves[counted] * share
    left = values - terms @ np.linalg.lstsq(terms, values, rcond=None)[0]
    return float(np.sqrt(np.sum(left**2)))


def traced_wavefronts(
    file: ExportedFile, configuration: int, beam: Beam, pupil_mm: float, indices: dict[str, Any]
) -> dict[str, float]:
    """The plain trace's RMS wavefront (waves) in a configuration: from a plane and from the sphere of
    Zemax's exit pupil, of the rays that get through; from that sphere of every ray; and the share of
    the pupil's points that get through."""
    x, y, area = (np.concatenate([[0.0], each]) for each in pupil_quadrature())
    with np.errstate(invalid="ignore"):
        rays = trace(
            in_configuration(file, configuration), beam.radius_mm * x, beam.radius_mm * y, **indices
        )
    weight = area * np.exp(-beam.factor * (x**2 + y**2))
    far = waves_on_sphere(rays, FAR_MM, beam.wavelength_mm)
    near = waves_on_sphere(rays, abs(pupil_mm), beam.wavelength_mm)
    return {
        "from_a_plane": rms_without_tilt(far, x, y, weight * rays.through),
        "from_zemaxs_exit_pupil": rms_without_tilt(near, x, y, weight * rays.through),
        "and_counting_stopped_rays": rms_without_tilt(near, x, y, weight),
        "share_through": float(area @ rays.through),
    }


def position_numbers(name: str) -> list[dict[str, Any]]:
    """Every configuration's Strehl ratio and RMS wavefront (module docstring). Zemax's RMS wavefront
    is None where its operand gives 0: a ray it needs cannot be traced (evaluation #294)."""
    folder = FROM_RAYCRAFTER / name
    each = folder / OUTPUT / "as_exported_configurations"
    file = read_file((folder / f"{name}.zmx").read_text(encoding="utf-8"))
    beam, indices = beam_of(folder), index_reader(folder)
    bench = Bench(empty=True)
    bench.load_project(folder / f"{name}.raycrafter")
    pixel_um = load_json(folder / OUTPUT / "run.json")["settings"]["sampling"][
        "huygens_image_delta_um"
    ]
    angles = {
        entry["configuration"]: entry["scan_angles_deg"]
        for entry in load_json(folder / "raycrafter_analysis" / "zemax_comparison.json")[
            "scan_configurations"
        ]
    }
    found = []
    for row in zemax.read_table(each / "configurations.csv"):
        number = int(row["configuration"])
        field = next(
            field.index
            for field in bench.fields
            if np.allclose(field.scan_angles_deg, angles[number])
        )
        psf = bench.psf(field, pixel_um=pixel_um)
        grid = zemax.grid(each / f"configuration_{number}" / "field_+0_deg/huygens_psf_grid.csv")
        found.append(
            {
                "configuration": number,
                "scan_angles_deg": angles[number],
                "strehl": {
                    "zemax": float(np.nanmax(grid)),
                    "raycrafter": float(psf.strehl),
                    "raycrafter_on_zemaxs_pixels": float(psf.strehl_on_grid),
                },
                "rms_wavefront_waves": {
                    "zemax": row["rms_wavefront_centroid_waves"] or None,
                    "raycrafter": float(psf.rms_wavefront_waves),
                    "traced": traced_wavefronts(
                        file, number, beam, row["exit_pupil_position_mm"], indices
                    ),
                },
            }
        )
    return found


# ------------------------------------------------------------------ the Zernike terms at rest


def round_terms_fit(waves: np.ndarray, radius: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The terms Z1, Z4, Z11, Z22 and Z37 fitted to a wavefront that is the same all round, and what
    they leave of it at each point. Such a term is ``sqrt(2k+1)`` times the Legendre polynomial of
    order k in ``2 r^2 - 1``."""
    columns = [
        math.sqrt(2 * order + 1)
        * np.polynomial.Legendre.basis(order)(2.0 * np.asarray(radius) ** 2 - 1.0)
        for order in range(len(ROUND_TERMS))
    ]
    terms = np.column_stack(columns)
    fitted = np.linalg.lstsq(terms, waves, rcond=None)[0]
    return fitted, waves - terms @ fitted


def zernike_numbers(name: str) -> dict[str, Any]:
    """At rest, on the axis: Zemax's round Zernike terms and those of the plain trace fitted as Zemax
    fits them; how far the 37 terms are from the wavefront, by Zemax's own word; and RayCrafter's
    terms against the plain trace's fitted inside RayCrafter's circle, and against Zemax's printed
    terms and its Wavefront Map read inside it."""
    folder = FROM_RAYCRAFTER / name
    beam, indices = beam_of(folder), index_reader(folder)
    details = folder / OUTPUT / "as_exported" / "field_+0_deg" / "zernike_standard.txt"
    theirs = zemax.zernike_coefficients(details)
    text = details.read_text(encoding="utf-8")
    left_out = [
        float(re.search(rf"{which} fit error\s*:\s*([\d.]+)", text).group(1))
        for which in ("RMS", "Maximum")
    ]
    pupil_mm = abs(
        zemax.read_table(folder / OUTPUT / "as_exported" / "fields.csv")[0][
            "exit_pupil_position_mm"
        ]
    )
    surfaces = in_configuration(
        read_file((folder / f"{name}.zmx").read_text(encoding="utf-8")), AT_REST[name]
    )

    def traced_terms(radius_mm: float) -> np.ndarray:
        """The terms of the wavefront inside a circle, with Zemax's sign."""
        steps = np.arange(-ZEMAX_GRID // 2, ZEMAX_GRID // 2) / (ZEMAX_GRID // 2 - 1)
        across, up = (each.ravel() for each in np.meshgrid(steps, steps))
        inside = np.hypot(across, up) <= 1.0
        x, y = np.append(0.0, across[inside]), np.append(0.0, up[inside])
        rays = trace(surfaces, radius_mm * x, radius_mm * y, **indices)
        waves = -waves_on_sphere(rays, pupil_mm, beam.wavelength_mm)
        return round_terms_fit(waves[1:], np.hypot(x, y)[1:])[0]

    share = 1.0 / math.sqrt(beam.factor)  # of the pupil's radius, where the beam is at 1/e^2
    ours = np.asarray(
        load_json(folder / "raycrafter_analysis" / "zemax_comparison.json")["zernike"][0][
            "raycrafter_waves"
        ]
    )
    both = ROUND_TERMS[ROUND_TERMS < len(ours)]
    whole, small = traced_terms(beam.radius_mm), traced_terms(share * beam.radius_mm)
    read_inside = zernike_on_smaller_circle(theirs, share)
    of_map, _ = zernike_inside_circle(details, share)
    return {
        "zemax": theirs[ROUND_TERMS].tolist(),
        "traced_as_zemax": whole.tolist(),
        "traced_as_zemax_worst_difference": float(np.abs(whole - theirs[ROUND_TERMS]).max()),
        "zemax_rms_left_out_by_its_terms": left_out[0],
        "zemax_most_left_out_by_its_terms": left_out[1],
        "raycrafter": ours[both].tolist(),
        "traced_inside_raycrafters_circle": small[: len(both)].tolist(),
        "raycrafter_worst_difference_from_traced": float(
            np.abs(small[: len(both)] - ours[both])[1:].max()  # not piston
        ),
        "raycrafter_worst_difference_from_zemaxs_terms_read_inside": float(
            np.abs(read_inside[both] - ours[both])[1:].max()
        ),
        "raycrafter_worst_difference_from_zemaxs_map_fitted_inside": float(
            np.abs(of_map[both] - ours[both])[1:].max()
        ),
    }


# ---------------------------------------------------- the Diesel2p's predictions, for the page


def diesel2p_predictions(positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The Diesel2p's predictions beside Zemax's numbers, as ``predictions_section`` shows them."""
    strehl = {each["configuration"]: each["strehl"]["zemax"] for each in positions}
    waves = {each["configuration"]: each["rms_wavefront_waves"]["zemax"] for each in positions}
    details = FROM_RAYCRAFTER / DIESEL2P / OUTPUT / "as_exported/field_+0_deg"
    curve = zemax.mtf_to_compare(details, "huygens")[0]["Tangential"]
    mtf = {each: float(np.interp(each, *curve)) for each in PREDICTED_MTF}
    corners = [number for number, (_, value) in PREDICTED.items() if value < 0.5]
    sides = [each for each in PREDICTED if each not in corners and each != AT_REST[DIESEL2P]]

    def entry(what: str, ours: float, theirs: float, limit: float | None, unit: str = "") -> dict:
        return {"what": what, "unit": unit, "predicted": ours, "zemax": theirs, "limit": limit}

    def strehl_entry(what: str, number: int, limit: float | None = STREHL_LIMIT) -> dict:
        return entry(what, PREDICTED[number][1], strehl[number], limit)

    side = max(sides, key=lambda each: abs(PREDICTED[each][1] - strehl[each]))
    corner = max(corners, key=lambda each: abs(PREDICTED[each][1] - strehl[each]))
    worst = max(PREDICTED_MTF, key=lambda each: abs(PREDICTED_MTF[each] - mtf[each]))
    side_waves = max(sides, key=lambda each: abs(PREDICTED[each][0] - waves[each]))
    return [
        entry(
            f"MTF, galvos at rest, at {worst:g} cycles/mm (where it differs most)",
            PREDICTED_MTF[worst],
            mtf[worst],
            MTF_LIMIT,
        ),
        strehl_entry("Strehl ratio, galvos at rest", AT_REST[DIESEL2P]),
        strehl_entry("Strehl ratio, the side position that differs most", side),
        strehl_entry("Strehl ratio, the corner that differs most", corner, None)
        | {"limit_note": "none was set"},
        entry(
            "RMS wavefront, the side position that differs most",
            PREDICTED[side_waves][0],
            waves[side_waves],
            None,
            "waves",
        )
        | {"limit_note": "none: a difference was expected"},
    ]


def main() -> None:
    """Write each design's numbers."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("designs", nargs="*", metavar="design", help="both if none is given")
    for name in parser.parse_args().designs or DESIGNS:
        record: dict[str, Any] = {
            "_what": "evaluation_tools/from_raycrafter/scan_positions_check.py",
            "at_rest": AT_REST[name],
            "positions": position_numbers(name),
        }
        if name == DIESEL2P:
            record["zernike_at_rest"] = zernike_numbers(name)
            shown = {
                "predicted_by_raycrafter": "77055fa0627814aeb0c62c86f1bf3ceeb521e385",
                "numbers": diesel2p_predictions(record["positions"]),
            }
            path = FROM_RAYCRAFTER / name / PREDICTIONS_CHECKED
            path.write_text(json.dumps(shown, indent=1) + "\n", encoding="utf-8")
        text = json.dumps(record, indent=1)
        (FROM_RAYCRAFTER / name / CHECKED).write_text(text + "\n", encoding="utf-8")
        print(name, text)


if __name__ == "__main__":
    main()
