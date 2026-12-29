"""The designs of ``instrument_designs`` against the numbers predicted before any Zemax run
(raycrafter #605, #606).

``predictions.json`` in each design's folder holds RayCrafter's numbers, written once, before
Zemax's run: the index of every glass, where the chief ray lands and the Strehl ratio in every
configuration, and the Strehl ratio on the axis at the image and a little either side of it.

Two things are compared with them:

- **a plain ray trace of the exported file** (``zmx_plain_trace``), before any Zemax run. It
  follows the file without RayCrafter or Optiland, but takes RayCrafter's glass indices, so it says
  nothing of the glasses. It is not a Zemax result: a rule of Zemax's that is read wrongly in the
  export would be wrong in both;
- **Zemax's run**, once there is one.

**A glass or a fault?** The patent glass E-FKH1 (Twinkle's objective) has a dispersion formula for
0.4 to 0.7 um only, and the light is at 0.92 um. If Zemax extrapolates it otherwise, the focus moves
and every Strehl ratio with it. So Zemax's own indices are put into the plain trace: if that gives
what Zemax gives, the glass explains the whole difference; if not, something else is wrong.

Once Zemax has been run, a few of the numbers, and how far the focus moves with the mirror, are
written to ``raycrafter_analysis/predictions_check.json``, which the design's page shows
(``pages/predictions_section.py``).

Run from the repository root (under a minute a design)::

    uv run python -m evaluation_tools.from_raycrafter.instrument_check [<design> ...]

``--predict`` writes ``predictions.json`` afresh; it refuses once Zemax has been run.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from scipy.optimize import minimize

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.instrument_designs import (
    DESIGNS,
    FROM_RAYCRAFTER,
    PUPIL_OVER_BEAM,
    WAVELENGTH_UM,
)
from evaluation_tools.from_raycrafter.zemax_refusal import refused_by_zemax, zemax_message
from evaluation_tools.from_raycrafter.zmx_plain_trace import (
    ExportedFile,
    in_configuration,
    read_file,
    trace,
)
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_huygens_defocus import defocus_name

OUTPUT = "Zemax_reference_output"
PREDICTIONS = "predictions.json"
CHECKED = "raycrafter_analysis/predictions_check.json"
CHIEF_TOLERANCE_MM = 1e-4  # a tenth of the spot's width
STREHL_TOLERANCE = 0.01  # wider than a Match in the pages' verdict table (``tolerances.STREHL``)
FOCUS_TOLERANCE_MM = 2e-4  # a tenth of the two-photon spot's length or less
INDEX_TOLERANCE = 1e-6  # two programs with the same formula agree far better
SEARCH_UM = 3.0  # each way from the middle of the light
PUPIL_RINGS, PUPIL_SPOKES = 40, 48  # more change no Strehl ratio by 0.001

Row = tuple[str, float, float, bool]


class Light(NamedTuple):
    """The light of one configuration at the image, as plane waves: where each ray lands (mm), its
    direction cosines, its optical path (mm), its amplitude (0 if stopped) and the image's index."""

    points: np.ndarray
    directions: np.ndarray
    path_mm: np.ndarray
    amplitude: np.ndarray
    index: float


def file_of(name: str) -> ExportedFile:
    """The design's exported file."""
    return read_file((FROM_RAYCRAFTER / name / f"{name}.zmx").read_text(encoding="utf-8"))


def light_at_image(
    file: ExportedFile, configuration: int, index_of: Callable[[str], float]
) -> tuple[tuple[float, float], Light]:
    """Where the chief ray lands (mm), and the Gaussian beam, traced through the file."""
    nodes, weights = np.polynomial.legendre.leggauss(PUPIL_RINGS)
    share = np.repeat((nodes + 1.0) / 2.0, PUPIL_SPOKES)  # of the pupil's area
    turn = np.tile(2.0 * math.pi * np.arange(PUPIL_SPOKES) / PUPIL_SPOKES, PUPIL_RINGS)
    height_mm = np.sqrt(share) * file.beam_mm / 2.0
    x_mm = np.concatenate([[0.0], height_mm * np.cos(turn)])
    y_mm = np.concatenate([[0.0], height_mm * np.sin(turn)])
    with np.errstate(invalid="ignore"):
        surfaces = in_configuration(file, configuration)
        rays = trace(surfaces, x_mm, y_mm, index_of=index_of, into_image=False)
    # Zemax's intensity is exp(-2 G rho^2): the amplitude is its square root
    amplitude = np.exp(-(PUPIL_OVER_BEAM**2) * share) * np.repeat(weights, PUPIL_SPOKES)
    kept = rays.through[1:]
    light = Light(
        rays.points[1:][kept],
        rays.directions[1:][kept],
        rays.path_mm[1:][kept] - rays.path_mm[0],
        amplitude[kept],
        rays.index,
    )
    return (float(rays.points[0, 0]), float(rays.points[0, 1])), light


def onwards(file: ExportedFile) -> int:
    """1, or -1 where the light meets the image going towards -z, as behind Twinkle's five mirrors:
    there Zemax's larger thickness in front of the image is nearer the objective, not farther."""
    return 1 if file.surfaces[-2].thickness > 0 else -1


def strehl(light: Light, defocus_mm: float = 0.0) -> float:
    """The highest intensity on the plane this far along z from the image (``onwards``), over that
    with every wave in step."""
    middle = np.average(light.points[:, :2], axis=0, weights=light.amplitude)
    slopes = light.directions[:, :2] / light.directions[:, 2:]
    middle = middle + defocus_mm * np.average(slopes, axis=0, weights=light.amplitude)
    per_mm = 2.0 * math.pi * 1000.0 / WAVELENGTH_UM

    def darkness(offset_um: np.ndarray) -> float:
        at = np.array([*(middle + offset_um / 1000.0), defocus_mm])
        away_mm = np.sum((at - light.points) * light.directions, axis=1)
        phase = per_mm * (light.path_mm + light.index * away_mm)
        return -((abs(np.sum(light.amplitude * np.exp(1j * phase))) / light.amplitude.sum()) ** 2)

    # Coma puts the peak microns from the middle of the light, among lesser ones a fringe apart
    steps_um = np.arange(-SEARCH_UM, SEARCH_UM + 0.1, 0.2)
    starts = [np.array([x, y]) for x in steps_um for y in steps_um]
    start = min(starts, key=darkness)
    # The first step is given: scipy's is a share of the start, next to nothing if that is near 0
    corners = start + np.array([[0.0, 0.0], [0.1, 0.0], [0.0, 0.1]])
    options = {"xatol": 1e-4, "fatol": 1e-6, "initial_simplex": corners}
    return -float(minimize(darkness, start, method="Nelder-Mead", options=options).fun)


def focus_offset_mm(defocus_mm: float, behind: float, at: float, before: float) -> float:
    """How far behind the image the Strehl ratio is highest: the top of the parabola through its
    logarithm (a focus's is nearly one) at ``+defocus_mm``, 0 and ``-defocus_mm``."""
    up, middle, down = (math.log(value) for value in (behind, at, before))
    return 0.5 * defocus_mm * (up - down) / (2.0 * middle - up - down)


# ------------------------------------------------------------------------- the predictions


def media_after(file: ExportedFile) -> list[str]:
    """The media the light goes through, "" for air, one after another. Behind a mirror it is the
    one in front, which the file does not name again."""
    media = [""]
    for surface in file.surfaces[1:-1]:
        if surface.kind != "COORDBRK" and surface.glass != "MIRROR":
            media.append(surface.glass)
    return [medium for medium, _ in itertools.groupby(media)]


def predict(name: str) -> dict[str, Any]:
    """RayCrafter's numbers for a design (module docstring)."""
    from raycrafter import Bench
    from raycrafter.core import cage_cubes, scanners
    from raycrafter.core.optic_builder import build_optic

    from evaluation_tools.versions import versions

    bench = Bench(empty=True)
    bench.load_project(FROM_RAYCRAFTER / name / f"{name}.raycrafter")
    state = bench.state()
    media = media_after(file_of(name))
    surfaces = build_optic(cage_cubes.with_round_openings(state)).surfaces.surfaces[1:-1]
    indices = [float(np.ravel(each.material_post.n(WAVELENGTH_UM))[0]) for each in surfaces]
    indices = [index for index, _ in itertools.groupby([1.0, *indices])]
    if len(media) != len(indices):
        raise ValueError(f"{name}: {len(media)} media in the file, {len(indices)} on the bench")
    glasses = {medium: index for medium, index in zip(media, indices) if medium}

    points = scanners.scan_points(state) or [()]
    chiefs = bench.summary().chief_ray_image_mm
    spots = bench.spots(rings=10)
    configurations = []
    for number, angles in enumerate(points, start=1):
        index = next(
            field.index
            for field in bench.fields
            if len(points) == 1 or np.allclose(field.scan_angles_deg, angles)
        )
        psf = bench.psf(index)
        configurations.append(
            {
                "configuration": number,
                "scan_angles_deg": [float(angle) for angle in angles],
                "chief_x_mm": float(chiefs[index][0]),
                "chief_y_mm": float(chiefs[index][1]),
                "rms_spot_um": 1000.0 * float(spots[index].rms_radius),
                "strehl": float(psf.strehl),
                "rms_wavefront_waves": float(psf.rms_wavefront_waves),
                "light_through": float(psf.fraction_through),
            }
        )
    at_rest = at_rest_configuration(configurations)
    index = at_rest["configuration"] - 1
    image_z_mm = bench.image_z_mm
    behind_mm = image_z_mm - bench.elements[-1].back_z_mm
    away_mm = DESIGNS[name].defocus_mm
    through_focus = {}
    for defocus_mm in (0, away_mm, -away_mm):
        bench.set_image_z(image_z_mm + defocus_mm)
        through_focus[f"{defocus_mm:+g}"] = float(bench.psf(index).strehl)
    return {
        "raycrafter": versions()["raycrafter_commit"],
        "image_behind_objective_mm": behind_mm,
        "glass_indices": dict(sorted(glasses.items())),
        "strehl_by_defocus_mm": through_focus,
        "configurations": configurations,
    }


def at_rest_configuration(configurations: list[dict[str, Any]]) -> dict[str, Any]:
    """The one with every scanner at rest, which the file is saved in."""
    return min(configurations, key=lambda each: sum(map(abs, each["scan_angles_deg"])))


# ---------------------------------------------------------------------------- the checks


def apart(value: float, expected: float) -> float:
    """How far apart two numbers are; infinitely if one is missing, so that it is the worst."""
    distance = abs(value - expected)
    return math.inf if math.isnan(distance) else distance


def compared(what: str, value: float, expected: float, limit: float) -> Row:
    """A number, what was expected, and whether it is within the limit."""
    return what, value, expected, abs(value - expected) <= limit


def number_rows(
    label: str,
    defocus_mm: float,
    chiefs: dict[int, tuple[float, float]],
    strehls: dict[int, float],
    through_focus: dict[str, float],
    predicted: dict[str, Any],
) -> list[Row]:
    """The chief rays and Strehl ratios of every configuration (the worst of them), and the focus,
    against the predictions."""
    each = {entry["configuration"]: entry for entry in predicted["configurations"]}
    rows = []
    for axis, key in enumerate(("chief_x_mm", "chief_y_mm")):
        worst = max(each, key=lambda n: apart(chiefs[n][axis], each[n][key]))
        what = f"{label}, {key[:7].replace('_', ' ')} (mm), worst: configuration {worst}"
        rows.append(compared(what, chiefs[worst][axis], each[worst][key], CHIEF_TOLERANCE_MM))
    worst = max(each, key=lambda n: apart(strehls[n], each[n]["strehl"]))
    what = f"{label}, Strehl, worst: configuration {worst}"
    rows.append(compared(what, strehls[worst], each[worst]["strehl"], STREHL_TOLERANCE))
    return rows + focus_rows(label, defocus_mm, through_focus, predicted)


def focus_rows(
    label: str, defocus_mm: float, through_focus: dict[str, float], predicted: dict[str, Any]
) -> list[Row]:
    """The Strehl ratio at the image and either side of it (+: farther from the objective), and the
    focus that gives."""
    expected = predicted["strehl_by_defocus_mm"]
    rows = [
        compared(f"{label}, Strehl at {key} mm", value, expected[key], STREHL_TOLERANCE)
        for key, value in through_focus.items()
    ]
    keys = (f"{defocus_mm:+g}", "+0", f"{-defocus_mm:+g}")
    focus, wanted = (
        focus_offset_mm(defocus_mm, *(values[key] for key in keys))
        for values in (through_focus, expected)
    )
    rows.append(
        compared(f"{label}, focus behind the image (mm)", focus, wanted, FOCUS_TOLERANCE_MM)
    )
    return rows


def plain_trace_numbers(
    name: str, index_of: Callable[[str], float], predicted: dict[str, Any]
) -> tuple[dict[int, tuple[float, float]], dict[int, float], dict[str, float]]:
    """The chief rays, Strehl ratios and Strehl ratios through focus of the exported file."""
    file = file_of(name)
    lights = {n: light_at_image(file, n, index_of) for n in file.tilts}
    rest = at_rest_configuration(predicted["configurations"])["configuration"]
    away_mm = DESIGNS[name].defocus_mm
    return (
        {n: chief for n, (chief, _) in lights.items()},
        {n: strehl(light) for n, (_, light) in lights.items()},
        {f"{mm:+g}": strehl(lights[rest][1], onwards(file) * mm) for mm in (0, away_mm, -away_mm)},
    )


def zemax_indices(folder: Path, name: str, expected: dict[str, float]) -> dict[str, float]:
    """The index Zemax has for each glass of the file, by the file's name for it: of a glass on
    several surfaces, the one farthest from what is expected."""
    held = {
        row["surface"]: row["index"]
        for row in load_json(folder / "as_exported" / "system.json")["surfaces"]
    }
    indices = dict(expected)
    for number, surface in enumerate(file_of(name).surfaces):
        glass = surface.glass
        if glass and glass != "MIRROR":
            index = abs(float(held[number]))
            indices[glass] = max(index, indices[glass], key=lambda n: apart(n, expected[glass]))
    return indices


def zemax_numbers(
    folder: Path, name: str, predicted: dict[str, Any], variant: str = "planar"
) -> tuple[dict[int, tuple[float, float]], dict[int, float], dict[str, float]]:
    """The same three from a run's output folder: the largest value of each Huygens PSF (a perfect
    lens has 1) is its Strehl ratio."""

    def peak(path: Path) -> float:
        return float(np.fmax.reduce(zemax.grid(path), axis=None))  # NaN only if every pixel is

    psf = "field_+0_deg/huygens_psf_grid.csv"
    each = folder / "as_exported_configurations"
    table = zemax.read_table(each / "configurations.csv")
    strehls = {
        entry["configuration"]: peak(each / f"configuration_{entry['configuration']}" / psf)
        for entry in predicted["configurations"]
    }
    chiefs = {int(row["configuration"]): (row["chief_x_mm"], row["chief_y_mm"]) for row in table}
    away_mm = DESIGNS[name].defocus_mm
    sign = onwards(file_of(name))
    through_focus = {
        f"{mm:+g}": peak(
            folder / "huygens_defocus" / variant / f"{defocus_name(sign * mm)}_grid.csv"
        )
        for mm in (0, away_mm, -away_mm)
    }
    return chiefs, strehls, through_focus


def zemax_rows(folder: Path, name: str, predicted: dict[str, Any]) -> list[Row]:
    """Zemax's glasses and numbers against the predictions; where a glass differs, Zemax's numbers
    also against the plain trace with Zemax's own indices (module docstring)."""
    away_mm = DESIGNS[name].defocus_mm
    expected = predicted["glass_indices"]
    indices = zemax_indices(folder, name, expected)
    rows = [
        compared(f"Zemax, index of {glass}", value, expected[glass], INDEX_TOLERANCE)
        for glass, value in indices.items()
    ]
    differ = not all(passes for *_, passes in rows)
    numbers = zemax_numbers(folder, name, predicted)
    rows += number_rows("Zemax", away_mm, *numbers, predicted)
    auto = zemax_numbers(folder, name, predicted, "auto")[2]
    rows += focus_rows("Zemax, integral on Auto", away_mm, auto, predicted)
    if differ:
        chiefs, strehls, through = plain_trace_numbers(name, indices.__getitem__, predicted)
        with_glasses = {
            "strehl_by_defocus_mm": through,
            "configurations": [
                {"configuration": n, "chief_x_mm": x, "chief_y_mm": y, "strehl": strehls[n]}
                for n, (x, y) in chiefs.items()
            ],
        }
        label = "Zemax against the trace with Zemax's glasses"
        rows += number_rows(label, away_mm, *numbers, with_glasses)
    return rows


def with_its_pair(name: str) -> tuple[str, str] | None:
    """The design with the mirror at rest and the one with it moved, whichever ``name`` is; None
    for an instrument without a moving mirror."""
    at_rest = name.split("_moved_")[0]
    moved = next((other for other in DESIGNS if other.startswith(f"{at_rest}_moved_")), None)
    return (at_rest, moved) if moved else None


def focus_behind_objective_mm(name: str) -> tuple[float, float]:
    """How far behind the objective the light is sharpest: predicted, and in Zemax. Each is where
    the image plane is, and how far from it the Strehl ratio is highest."""
    folder = FROM_RAYCRAFTER / name
    predicted = load_json(folder / PREDICTIONS)
    away_mm = DESIGNS[name].defocus_mm
    keys = (f"{away_mm:+g}", "+0", f"{-away_mm:+g}")
    record = load_json(folder / OUTPUT / "huygens_defocus" / "huygens_defocus_run.json")
    image_mm = record["variants"]["planar"]["image_distance_mm"][defocus_name(0)]
    through_focus = zemax_numbers(folder / OUTPUT, name, predicted)[2]
    expected = predicted["strehl_by_defocus_mm"]
    return (
        predicted["image_behind_objective_mm"]
        + focus_offset_mm(away_mm, *(expected[key] for key in keys)),
        abs(image_mm) + focus_offset_mm(away_mm, *(through_focus[key] for key in keys)),
    )


def checked_numbers(name: str) -> list[dict[str, Any]]:
    """The predictions a reader cares for beside Zemax's numbers: ``what``, ``unit``,
    ``predicted``, ``zemax`` and ``limit`` (None for the shift: each focus has its own). An
    instrument without a moving mirror has its focus from the image plane."""
    folder = FROM_RAYCRAFTER / name
    predicted = load_json(folder / PREDICTIONS)
    away_mm = DESIGNS[name].defocus_mm
    numbers = zemax_numbers(folder / OUTPUT, name, predicted)
    rows = number_rows("", away_mm, *numbers, predicted)
    chief_x, chief_y, worst_strehl, at_rest, *_, focus = rows
    chief = max(chief_x, chief_y, key=lambda row: apart(row[1], row[2]))
    indices = zemax_indices(folder / OUTPUT, name, predicted["glass_indices"])
    glass = max(indices, key=lambda each: apart(indices[each], predicted["glass_indices"][each]))

    def entry(what: str, unit: str, ours: float, theirs: float, limit: float | None) -> dict:
        return {"what": what, "unit": unit, "predicted": ours, "zemax": theirs, "limit": limit}

    entries = []
    pair = with_its_pair(name)
    if pair:
        (rest, rest_zemax), (moved, moved_zemax) = map(focus_behind_objective_mm, pair)
        behind = "Focus behind the objective, mirror"
        limit = FOCUS_TOLERANCE_MM
        entries += [
            entry(f"{behind} at rest", "mm", rest, rest_zemax, limit),
            entry(f"{behind} moved", "mm", moved, moved_zemax, limit),
            entry(
                "So the focus moves deeper by",
                "µm",
                1000.0 * (moved - rest),
                1000.0 * (moved_zemax - rest_zemax),
                None,
            ),
        ]
    else:
        what = "Focus, from the image plane, scanners at rest"
        _, theirs_mm, ours_mm, _ = focus
        limit_um = 1000.0 * FOCUS_TOLERANCE_MM
        entries.append(entry(what, "µm", 1000.0 * ours_mm, 1000.0 * theirs_mm, limit_um))
    return entries + [
        entry("Strehl ratio, scanners at rest", "", at_rest[2], at_rest[1], STREHL_TOLERANCE),
        entry(
            "Strehl ratio, the scan position that differs most",
            "",
            worst_strehl[2],
            worst_strehl[1],
            STREHL_TOLERANCE,
        ),
        entry(
            "Where the light lands, the scan position that differs most",
            "mm",
            chief[2],
            chief[1],
            CHIEF_TOLERANCE_MM,
        ),
        entry(
            "Refractive index, the medium that differs most",
            "",
            predicted["glass_indices"][glass],
            indices[glass],
            INDEX_TOLERANCE,
        ),
    ]


def write_checked(name: str) -> None:
    """Write ``checked_numbers`` for the page."""
    path = FROM_RAYCRAFTER / name / CHECKED
    path.parent.mkdir(exist_ok=True)
    record = {
        "predicted_by_raycrafter": load_json(FROM_RAYCRAFTER / name / PREDICTIONS)["raycrafter"],
        "numbers": checked_numbers(name),
    }
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    """Print every number beside its prediction; 1 if one fails or Zemax has not been run."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("designs", nargs="*", metavar="design", help="all if none is given")
    parser.add_argument("--predict", action="store_true", help="write predictions.json")
    arguments = parser.parse_args()
    failed = waiting = False
    for name in arguments.designs or DESIGNS:
        path = FROM_RAYCRAFTER / name / PREDICTIONS
        folder = FROM_RAYCRAFTER / name / OUTPUT
        has_run = (folder / "run.json").exists()
        if arguments.predict:
            if has_run:
                raise SystemExit(f"{name}: Zemax has been run; the predictions stay as they are.")
            path.write_text(json.dumps(predict(name), indent=1) + "\n", encoding="utf-8")
        print(name)
        predicted = load_json(path)
        numbers = plain_trace_numbers(name, predicted["glass_indices"].__getitem__, predicted)
        rows = number_rows("plain trace", DESIGNS[name].defocus_mm, *numbers, predicted)
        refused = has_run and refused_by_zemax(folder)
        if has_run and not refused:
            rows += zemax_rows(folder, name, predicted)
            write_checked(name)
        for what, value, expected, passes in rows:
            failed |= not passes
            verdict = "PASS" if passes else "FAIL"
            print(f"  {what:75s} {value:10.6f} {expected:10.6f}  {verdict}")
        if refused:
            failed = True
            print(f"  Zemax refuses the file: {zemax_message(folder)}")
        if not has_run:
            waiting = True
            print("  Zemax: not run yet")
    return int(failed or waiting)


if __name__ == "__main__":
    sys.exit(main())
