"""RayCrafter's tolerance builds against Zemax, stage B (raycrafter #257): what stage A
(``tolerancing_designs``, one y error at a time on straight designs) left open.

``tolerancing_scan_lens_D``
    The first builds of RayCrafter's own Monte Carlo (its seed, its draws): every lens decentred,
    tilted and wedged about both axes, every gap, thickness and focal length off, and the source
    too, all at once. Zemax traces the same builds, so the Monte Carlo is compared build by
    build, not through statistics. And two builds with a gap shimmed, each with the gap at
    RayCrafter's choice and either side of it: is that gap the best on Zemax's own numbers?
``send_light_back_telescope``
    A fold, and a mirror that sends the light back through the same two lenses: one error at a
    time, in x and in y, and two builds with all of them. Do both passes meet the same lens in
    the same place, and does a tilt keep its sense behind an odd number of mirrors?

The files are written by ``build_files.with_build`` from the geometry of the design's own export,
not by RayCrafter. Zemax does with them what it does in stage A (``zemax_tolerancing.py``: chief
rays, then RWCE through focus at RayCrafter's 13 field points). ``compare`` sets beside each:

- each field's RMS wavefront at RayCrafter's refocused plane, and the refocus, as in stage A;
- the chief ray of every field at the image, where Zemax's Quick Focus put it: the sharpest test
  of a sign or a pivot, as an error that hardly changes the RMS moves it by micrometres;
- for a shimmed gap, the mean RMS wavefront that Zemax's best gap would gain.

Zemax's own sensitivity table is in ``tolerancing_sensitivity``. Run from the repository root::

    uv run python -m evaluation_tools.from_raycrafter.tolerancing_builds --write   # files, settings
    uv run python -m evaluation_tools.from_raycrafter.tolerancing_builds           # compare
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.from_raycrafter import tolerancing_designs as stage_a
from evaluation_tools.from_raycrafter.build_files import SOURCE, Part, turned_xy, with_build
from evaluation_tools.from_zemax.zemax_text import split_surfaces

FOLDER = "tolerancing_builds"  # beside the design's file, the settings' key, the output's folder
OUTPUT = f"Zemax_reference_output/{FOLDER}"
ERRORS_FILE = f"{FOLDER}/errors.json"
PREDICTIONS_FILE = f"{FOLDER}/raycrafter_predictions.json"
MARKDOWN_HEADING = "## Tolerancing, stage B: whole builds"

SCAN_LENS_D = "tolerancing_scan_lens_D"
MONTE_CARLO_BUILDS = 40
SHIMMED_GAP = 1  # the gap RayCrafter's analysis picks to shim on scan lens D (behind lens 2)
SHIM_STEP_MM = 0.5  # the files either side of RayCrafter's gap: far enough to see a parabola
# The builds shimmed: one lens's focal length off (what the shim is for), and a whole build (None:
# the first of the Monte Carlo)
SHIMMED_ERRORS: dict[str, dict[int, dict[str, float]] | None] = {
    "focal_length": {0: {"focal_length_percent": 1.0}},
    "whole_build": None,
}

SEND_BACK = "send_light_back_telescope"
# By RayCrafter's element index, the surfaces of each part of the telescope's file, read off it:
# lens 1, lens 2, (the fold), the mirror, (the fold), lens 2 and lens 1 again, lens 3.
SEND_BACK_PARTS = {
    0: Part(((1, 3), (17, 19)), gaps=(3, 16)),
    1: Part(((4, 6), (14, 16)), gaps=(6, 13)),
    3: Part(((10, 10),)),
    7: Part(((20, 22),)),
}
# Larger than the tolerances, so that each moves the RMS or the chief ray far beyond the match
# limits, and small enough that no beam reaches a rim (checked when the files are written).
SEND_BACK_ERRORS: dict[str, dict[int, dict[str, float]]] = {
    "lens1_decentre_x": {0: {"decentre_x_mm": 0.5}},
    "lens1_tilt_y": {0: {"tilt_y_deg": 0.5}},
    "lens1_wedge_x": {0: {"wedge_x_deg": 0.2}},
    "lens1_centre_thickness": {0: {"centre_thickness_mm": 0.3}},
    "lens2_decentre_y": {1: {"decentre_y_mm": 0.3}},
    "lens2_tilt_x": {1: {"tilt_x_deg": 0.5}},
    "lens2_wedge_y": {1: {"wedge_y_deg": 0.2}},
    "lens2_gap": {1: {"gap_mm": 0.3}},
    "lens2_focal_length": {1: {"focal_length_percent": 1.0}},
    "mirror_tilt_x": {3: {"tilt_x_deg": 0.2}},
    "mirror_tilt_y": {3: {"tilt_y_deg": 0.2}},
    "lens3_decentre_x": {7: {"decentre_x_mm": 0.3}},
    "lens3_tilt_x": {7: {"tilt_x_deg": 0.5}},
    "lens3_wedge_y": {7: {"wedge_y_deg": 0.2}},
    "all_together": {
        SOURCE: {"decentre_x_mm": 0.1, "decentre_y_mm": -0.1, "tilt_x_deg": 0.08},
        0: {
            "decentre_x_mm": 0.3,
            "decentre_y_mm": -0.2,
            "tilt_x_deg": 0.3,
            "tilt_y_deg": -0.4,
            "wedge_x_deg": 0.1,
            "wedge_y_deg": 0.05,
            "centre_thickness_mm": 0.2,
            "gap_mm": -0.1,
            "focal_length_percent": 0.5,
        },
        1: {"decentre_x_mm": -0.1, "tilt_x_deg": 0.2, "tilt_y_deg": 0.4, "wedge_y_deg": -0.1},
        3: {"tilt_x_deg": 0.1, "tilt_y_deg": -0.1},
        7: {"decentre_y_mm": 0.2, "tilt_x_deg": -0.2, "tilt_y_deg": 0.3, "wedge_x_deg": 0.1},
    },
    "all_together_2": {
        SOURCE: {"decentre_y_mm": 0.1, "tilt_y_deg": -0.08},
        0: {"decentre_x_mm": -0.2, "tilt_y_deg": 0.3, "wedge_y_deg": -0.1, "gap_mm": 0.1},
        1: {
            "decentre_x_mm": 0.2,
            "decentre_y_mm": 0.1,
            "tilt_x_deg": -0.3,
            "wedge_x_deg": 0.1,
            "centre_thickness_mm": -0.2,
            "gap_mm": -0.1,
            "focal_length_percent": -0.5,
        },
        3: {"tilt_x_deg": -0.1, "tilt_y_deg": -0.05},
        7: {"decentre_x_mm": -0.2, "tilt_y_deg": -0.3, "centre_thickness_mm": 0.2},
    },
}

DESIGNS = (
    # f/13.6 (depth of focus 0.68 mm). A whole build tilts the focal surface, so the worst field's
    # best plane can be some tenths of a mm from that of the mean, where Quick Focus stops.
    stage_a.ToleranceDesign(SCAN_LENS_D, 0.8, 0.04),
    # f/37 at 588 nm (depth of focus 3.3 mm): coarse steps, or the variance hardly changes.
    stage_a.ToleranceDesign(SEND_BACK, 2.0, 0.2),
)
BY_NAME = {design.name: design for design in DESIGNS}


# ----------------------------------------------------------------------------- the builds ---
def own_text(design: stage_a.ToleranceDesign) -> str:
    """The design's own export."""
    return (design.folder / f"{design.name}.zmx").read_text(encoding="utf-8")


def parts_of(design: stage_a.ToleranceDesign, state) -> dict[int, Part]:
    """Each part's surfaces in the design's file, by RayCrafter's element index."""
    if design.name == SEND_BACK:
        return SEND_BACK_PARTS
    return {
        index: Part((surfaces,), gaps=(surfaces[1],))
        for index, surfaces in stage_a.lens_surfaces(own_text(design), state).items()
    }


def _grid(state):
    from raycrafter.core.tolerancing import field_grid

    return field_grid(state, state.tolerances.wavelengths_nm)


def evaluate(state, errors: Mapping[int, Mapping[str, float]], gaps: tuple[int, ...] = ()):
    """RayCrafter's ``evaluate_build`` of plain errors, the image plane refocused; what
    ``evaluate_errors`` and the Monte Carlo call (``evaluate_errors`` takes no source error)."""
    from raycrafter.core.perturbation import ElementErrors
    from raycrafter.core.tolerancing import evaluate_build

    given = {index: ElementErrors(**values) for index, values in errors.items()}
    return evaluate_build(state, _grid(state), given, list(gaps))


def monte_carlo_errors(state, builds: int) -> list[dict[int, dict[str, float]]]:
    """The errors of the first ``builds`` builds of RayCrafter's own Monte Carlo of a design, with
    no gap shimmed: recorded where RayCrafter hands them to its ``evaluate_build``, so that its
    draws are not made again here."""
    from raycrafter.core import tolerance_analyses as analyses

    unshimmed = replace(
        state,
        tolerances=replace(
            state.tolerances, auto_pick_gap=False, compensator_gaps=[], monte_carlo_builds=builds
        ),
    )
    grid = _grid(unshimmed)
    terms = analyses.error_terms(unshimmed, [])
    nominal = analyses.evaluate_build(unshimmed, grid, {})
    recorded: list[dict[int, dict[str, float]]] = []
    kept = analyses._evaluate  # noqa: SLF001

    def record(state, grid, errors, gaps):
        recorded.append(
            {
                index: {name: float(value) for name, value in each.to_dict().items()}
                for index, each in errors.items()
            }
        )
        return nominal  # its numbers are not used here

    analyses._evaluate = record  # noqa: SLF001
    try:
        work = analyses._Work(lambda _fraction, _text: None, 1)  # noqa: SLF001
        analyses._monte_carlo(unshimmed, grid, terms, [], nominal, builds, work)  # noqa: SLF001
    finally:
        analyses._evaluate = kept  # noqa: SLF001
    return recorded


def build_entries(design: stage_a.ToleranceDesign, state) -> list[dict[str, Any]]:
    """One entry for each file: its path, its ``kind`` (the row it goes in) and its errors by
    element index as text (JSON's keys). The design's own file is first."""
    entries: list[dict[str, Any]] = [{"file": f"{design.name}.zmx", "kind": "design", "errors": {}}]

    def add(name: str, kind: str, errors: Mapping[int, Mapping[str, float]], **more: Any) -> None:
        plain = {str(index): dict(values) for index, values in errors.items() if values}
        entries.append({"file": f"{FOLDER}/{name}.zmx", "kind": kind, "errors": plain, **more})

    if design.name == SEND_BACK:
        for name, errors in SEND_BACK_ERRORS.items():
            add(name, "together" if name.startswith("all") else "single", errors)
        return entries

    drawn = monte_carlo_errors(state, MONTE_CARLO_BUILDS)
    for number, errors in enumerate(drawn, start=1):
        add(f"monte_carlo_{number:03d}", "monte_carlo", errors)
    for name, asked in SHIMMED_ERRORS.items():
        errors = {index: dict(values) for index, values in (asked or drawn[0]).items()}
        # The shimmed gap has no error of its own: it is set, not left as it was made
        errors.get(SHIMMED_GAP, {}).pop("gap_mm", None)
        (change_mm,) = evaluate(state, errors, (SHIMMED_GAP,)).gap_changes_mm
        for word, offset_mm in (("less", -SHIM_STEP_MM), ("at", 0.0), ("more", SHIM_STEP_MM)):
            own = {**errors.get(SHIMMED_GAP, {}), "gap_mm": float(change_mm + offset_mm)}
            shim = {"build": name, "gap_change_mm": float(change_mm), "offset_mm": offset_mm}
            add(f"shim_{name}_{word}", "shim", {**errors, SHIMMED_GAP: own}, shim=shim)
    return entries


def errors_of(entry: Mapping[str, Any]) -> dict[int, dict[str, float]]:
    """An entry's errors by element index."""
    return {int(index): values for index, values in entry["errors"].items()}


def file_texts(
    design: stage_a.ToleranceDesign, state, entries: list[dict[str, Any]]
) -> dict[str, str]:
    """The text of each file but the design's own, by its path in the design's folder."""
    text, parts = own_text(design), parts_of(design, state)
    return {entry["file"]: with_build(text, parts, errors_of(entry)) for entry in entries[1:]}


# --------------------------------------------------------------------------- RayCrafter ---
def raycrafter_build(state, entry: Mapping[str, Any]) -> dict[str, Any]:
    """RayCrafter's build of one file, as stage A gives it (``raycrafter_build`` there): each
    grid field's RMS wavefront (waves), the refocus (mm, along the light), and the same refocus
    run on past RayCrafter's stop."""
    errors = errors_of(entry)
    build = evaluate(state, errors)
    with stage_a._refocus_stopped_at(stage_a.FINE_REFOCUS_TOLERANCE_MM):  # noqa: SLF001
        fine = evaluate(state, errors)
    return {
        "file": entry["file"],
        "kind": entry["kind"],
        **({"shim": entry["shim"]} if "shim" in entry else {}),
        "rms_wavefront_waves": [float(value) for value in build.rms_waves],
        "refocus_mm": float(build.refocus_mm),
        "refocus_fine_mm": float(fine.refocus_mm),
        "refocus_fine_converged": bool(fine.refocus_converged),
        "axis_chief_ray_mm": [float(value) / 1e3 for value in build.axis_image_um],
        "vignetted": bool(build.vignetted),
    }


def turned_as_one_body(light, errors: Mapping[str, float]):
    """A beam of a source moved and turned as one body, as Zemax's coordinate break turns it.
    RayCrafter's ``moved_light`` adds the tilt to each field's x and y angles, which differs for a
    field off the axis, in the product of the tilt and the squared field angle."""
    slopes = [math.tan(math.radians(a)) for a in (light.angle_x_deg, light.angle_deg)]
    turn = turned_xy(errors.get("tilt_x_deg", 0.0), errors.get("tilt_y_deg", 0.0))
    x, y, z = turn @ np.array([*slopes, 1.0])
    return replace(
        light,
        offset_x_mm=light.offset_x_mm + errors.get("decentre_x_mm", 0.0),
        offset_mm=light.offset_mm + errors.get("decentre_y_mm", 0.0),
        angle_x_deg=math.degrees(math.atan2(x, z)),
        angle_deg=math.degrees(math.atan2(y, z)),
        pivot_z_mm=None,
    )


def chief_rays_mm(
    state, entry: Mapping[str, Any], moved_mm: float, source_as_one_body: bool = False
) -> np.ndarray:
    """RayCrafter's chief ray at the image (x, y in mm; one row a grid field) of a build, its
    image plane ``moved_mm`` along the light from where the build put it; its source's tilt as
    RayCrafter applies it, or ``source_as_one_body`` (``turned_as_one_body``)."""
    from raycrafter.core.evaluation_plane import evaluated_state
    from raycrafter.core.optic_builder import build_optic
    from raycrafter.core.perturbation import ElementErrors, moved_light, perturbed
    from raycrafter.core.ray_launch import launch_rays, trace_rays

    errors = {index: ElementErrors(**values) for index, values in errors_of(entry).items()}
    build = perturbed(state, errors)
    build = evaluated_state(replace(build, image_z=build.image_z + moved_mm))
    optic = build_optic(build)
    middle = np.zeros(1)
    landed = []
    for light in _grid(state).lights:
        if SOURCE in errors and source_as_one_body:
            light = turned_as_one_body(light, errors_of(entry)[SOURCE])
        elif SOURCE in errors:
            light = moved_light(light, errors[SOURCE])
        rays = trace_rays(optic, launch_rays(build, light, optic, middle, middle))
        landed.append([float(np.ravel(rays.x)[0]), float(np.ravel(rays.y)[0])])
    return np.array(landed)


# -------------------------------------------------------------------------------- Zemax ---
def light_direction(design: stage_a.ToleranceDesign) -> float:
    """+1, or -1 where the light reaches the image against Zemax's z axis, after an odd number
    of mirrors: there a longer thickness is a more negative one."""
    blocks = split_surfaces(own_text(design))[1]
    found = re.search(r"(?m)^\s+DISZ (\S+)", blocks[-2])
    if found is None:
        raise ValueError(f"{design.name}: no thickness in front of the image")
    return math.copysign(1.0, float(found[1]))


def compare(design: stage_a.ToleranceDesign) -> dict[str, Any]:
    """Each file's RayCrafter build beside Zemax's numbers (module docstring); ``not_run`` with
    RayCrafter's own until Zemax has been run with the step."""
    entries = json.loads((design.folder / ERRORS_FILE).read_text(encoding="utf-8"))
    settings = json.loads((design.folder / stage_a.SETTINGS_FILE).read_text(encoding="utf-8"))
    state = stage_a.design_state(design)
    builds = [raycrafter_build(state, entry) for entry in entries]
    output = design.folder / OUTPUT
    if not output.is_dir():
        return {"not_run": f"Zemax has not been run with the {FOLDER} step yet", "files": builds}

    direction = light_direction(design)
    scan_path = output / "wavefront_through_focus.csv"
    scans = stage_a.read_scan(scan_path) if scan_path.exists() else {}
    foci = {row["file"]: row for row in stage_a.csv_rows(output / "quick_focus.csv")}
    chiefs = _chief_rays(output / "chief_rays.csv")
    for entry, build in zip(entries, builds, strict=True):
        curves = scans.get(entry["file"], {})
        numbers = range(1, len(build["rms_wavefront_waves"]) + 1)
        zemax_chief = chiefs.get(entry["file"], {})
        if entry["file"] not in foci or not set(curves) == set(numbers) == set(zemax_chief):
            build["missing"] = "Zemax gave no number for some field of this file"
            continue
        fields = [_along_light(*curves[number], direction) for number in numbers]
        build["zemax_rms_wavefront_waves"] = [
            stage_a.rms_at(moved, rms, build["refocus_mm"]) for moved, rms in fields
        ]
        build["zemax_refocus_mm"] = stage_a.minimax_focus_mm(fields)
        focus = foci[entry["file"]]
        moved_mm = direction * (
            float(focus["thickness_after_mm"]) - float(focus["thickness_before_mm"])
        )
        theirs = np.array([zemax_chief[number] for number in numbers])
        ours = chief_rays_mm(state, entry, moved_mm)
        build["chief_ray_difference_mm"] = float(np.hypot(*(ours - theirs).T).max())
        if str(SOURCE) in entry["errors"]:  # the rest of the build, apart from the source's tilt
            ours = chief_rays_mm(state, entry, moved_mm, source_as_one_body=True)
            build["chief_ray_difference_source_as_one_body_mm"] = float(
                np.hypot(*(ours - theirs).T).max()
            )
        if "shim" in entry:
            build["zemax_least_mean_variance"] = least_mean_variance(fields)
    return {
        "files": builds,
        "moved_since_prediction": moved_since_prediction(design.folder, builds),
        "field_check": stage_a.field_check(
            design.folder, entries[0]["file"], settings[FOLDER]["fields_deg"], OUTPUT
        ),
        "shims": shim_results(builds),
    }


def moved_since_prediction(folder: Path, builds: list[dict[str, Any]]) -> dict[str, float]:
    """How far RayCrafter's numbers are now from those written before the Zemax run: the largest
    change of a field's RMS wavefront (waves) and of a refocus (mm)."""
    predicted = {
        each["file"]: each
        for each in json.loads((folder / PREDICTIONS_FILE).read_text(encoding="utf-8"))
    }
    return {
        key: max(
            float(np.max(np.abs(np.subtract(build[key], predicted[build["file"]][key]))))
            for build in builds
        )
        for key in ("rms_wavefront_waves", "refocus_fine_mm")
    }


def _along_light(
    moved_mm: np.ndarray, rms_waves: np.ndarray, direction: float
) -> tuple[np.ndarray, np.ndarray]:
    """A curve of Zemax's scan with the image's moves counted along the light, in order."""
    order = np.argsort(direction * moved_mm)
    return (direction * moved_mm)[order], rms_waves[order]


def _chief_rays(path: Path) -> dict[str, dict[int, tuple[float, float]]]:
    """Zemax's ``chief_rays.csv``: x and y at the image (mm) by file and field; a field Zemax gave
    no number for is left out."""
    found: dict[str, dict[int, tuple[float, float]]] = {}
    for row in stage_a.csv_rows(path):
        if row["chief_x_mm"] and row["chief_y_mm"]:
            place = (float(row["chief_x_mm"]), float(row["chief_y_mm"]))
            found.setdefault(row["file"], {})[int(row["field"])] = place
    return found


def least_mean_variance(curves: list[tuple[np.ndarray, np.ndarray]]) -> float:
    """The least, over the image's position, of the fields' mean wavefront variance (waves
    squared): what RayCrafter makes smallest when it shims a gap (``tolerancing._set_gap``)."""
    mean = np.mean([np.polyfit(moved, rms**2, 2) for moved, rms in curves], axis=0)
    return float(np.polyval(mean, -mean[1] / (2.0 * mean[0])))


def shim_results(builds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """For each shimmed build, on Zemax's numbers: the gap at which the mean variance is least
    (the parabola through the three files) and the RMS wavefront of the mean variance (waves) at
    RayCrafter's gap and at that one."""
    results = []
    for name in dict.fromkeys(each["shim"]["build"] for each in builds if "shim" in each):
        chosen = [each for each in builds if each.get("shim", {}).get("build") == name]
        if any("zemax_least_mean_variance" not in each for each in chosen):
            results.append({"build": name, "missing": "Zemax gave no number for some file"})
            continue
        offsets = np.array([each["shim"]["offset_mm"] for each in chosen])
        variances = np.array([each["zemax_least_mean_variance"] for each in chosen])
        curve = np.polyfit(offsets, variances, 2)
        best_mm = float(-curve[1] / (2.0 * curve[0])) if curve[0] > 0.0 else math.nan
        gap_change_mm = chosen[0]["shim"]["gap_change_mm"]
        results.append(
            {
                "build": name,
                "gap_change_mm": gap_change_mm,
                "zemax_best_gap_change_mm": gap_change_mm + best_mm,
                "rms_waves": math.sqrt(float(np.polyval(curve, 0.0))),
                "zemax_best_rms_waves": math.sqrt(max(float(np.polyval(curve, best_mm)), 0.0)),
            }
        )
    return results


def compare_builds(design_dir: Path) -> dict[str, Any] | None:
    """``compare`` for a design of ``DESIGNS`` that has its files; None for any other."""
    design = BY_NAME.get(design_dir.name)
    if design is None or not (design_dir / ERRORS_FILE).exists():
        return None
    return compare(design)


# ------------------------------------------------------------------------------- writing ---
def refuse_after_a_run(output: Path) -> None:
    """Stop if Zemax's output is there: the files are what it was given, and a prediction written
    after the run is none."""
    if output.is_dir():
        raise SystemExit(f"{output} is there: its files and predictions stay as they were run")


def write_builds(design: stage_a.ToleranceDesign) -> int:
    """Write a design's files, errors, predictions, settings and the section of its
    ``zemax_analyses.md``; return how many files Zemax is asked for. Not once Zemax has been run
    (``refuse_after_a_run``)."""
    refuse_after_a_run(design.folder / OUTPUT)
    state = stage_a.design_state(design)
    entries = build_entries(design, state)
    predictions = [raycrafter_build(state, entry) for entry in entries]
    cut = [each["file"] for each in predictions if each["vignetted"]]
    if cut:
        raise ValueError(f"a beam reaches a rim in {cut}: Zemax sums other rays there")
    folder = design.folder / FOLDER
    folder.mkdir(exist_ok=True)
    for relative, text in file_texts(design, state, entries).items():
        (design.folder / relative).write_text(text, encoding="utf-8", newline="\n")
    stage_a.write_json(design.folder / ERRORS_FILE, entries)
    stage_a.write_json(design.folder / PREDICTIONS_FILE, predictions)
    add_settings(
        design.folder,
        FOLDER,
        {
            "files": [entry["file"] for entry in entries],
            "fields_deg": stage_a.zemax_fields(state, own_text(design)),
            "scan_reach_mm": design.scan_reach_mm,
            "scan_step_mm": design.scan_step_mm,
            "reason": (
                "raycrafter #257 stage B: whole builds of RayCrafter's tolerance analysis, and "
                "builds met on a return pass, against Zemax's chief rays and RMS wavefront "
                "through focus; see evaluation_tools/from_raycrafter/tolerancing_builds.py"
            ),
        },
    )
    write_section(design.folder, MARKDOWN_HEADING, builds_section(design, entries, predictions))
    return len(entries)


def add_settings(folder: Path, key: str, content: Mapping[str, Any]) -> None:
    """Put one step's settings into a design's ``zemax_analyses.json``."""
    path = folder / stage_a.SETTINGS_FILE
    settings = json.loads(path.read_text(encoding="utf-8"))
    settings[key] = content
    stage_a.write_json(path, settings)


def write_section(folder: Path, heading: str, section: str) -> None:
    """Put a section at the end of ``zemax_analyses.md``, in place of an earlier one."""
    path = folder / "zemax_analyses.md"
    kept = path.read_text(encoding="utf-8").split(heading)[0].rstrip("\n")
    path.write_text(f"{kept}\n\n{section}", encoding="utf-8")


def worst_rms_percentiles(files: list[dict[str, Any]], key: str) -> list[float]:
    """The 10th, 50th and 90th percentiles, over the Monte Carlo builds, of the largest RMS
    wavefront of any field (waves)."""
    worst = [max(each[key]) for each in files if each["kind"] == "monte_carlo"]
    return [float(value) for value in np.percentile(worst, [10, 50, 90])]


def builds_section(
    design: stage_a.ToleranceDesign,
    entries: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> str:
    """The section of ``zemax_analyses.md`` that says what is asked and predicts it."""
    lines = [
        MARKDOWN_HEADING,
        "",
        f"([raycrafter #257]({stage_a.ISSUE}), stage B; `--only {FOLDER}`.) Each file in "
        f"`{FOLDER}/` is this design's export with the errors that `{ERRORS_FILE}` lists for it, "
        "written by `evaluation_tools/from_raycrafter/build_files.py` from the geometry of the "
        "file, not by RayCrafter: each part is one rigid body in space, met on every pass where "
        "it stands. Zemax does with each what it does in stage A: status, Quick Focus, the chief "
        "ray of RayCrafter's 13 field points, and their RMS wavefront (RWCE) with the image "
        f"moved {design.scan_step_mm:g} mm at a time over {design.scan_reach_mm:g} mm either way.",
        "",
        f"**Predictions** (RayCrafter's; all in `{PREDICTIONS_FILE}`), at the refocused plane, "
        "the refocus along the light:",
        "",
        "| File | Refocus (mm) | RMS on axis (waves) | Largest RMS (waves) | "
        "Chief ray on axis, x and y (mm) |",
        "|---|---|---|---|---|",
    ]
    for entry, build in zip(entries, predictions, strict=True):
        rms, (x_mm, y_mm) = build["rms_wavefront_waves"], build["axis_chief_ray_mm"]
        lines.append(
            f"| `{Path(entry['file']).name}` | {build['refocus_fine_mm']:+.5f} | {rms[0]:.5f} | "
            f"{max(rms):.5f} | {x_mm + 0.0:+.5f}, {y_mm + 0.0:+.5f} |"
        )
    lines.append("")
    shims = {each["shim"]["build"]: each["shim"] for each in predictions if "shim" in each}
    if shims:
        low, middle, high = worst_rms_percentiles(predictions, "rms_wavefront_waves")
        changes = ", ".join(f"{k} {v['gap_change_mm']:+.3f} mm" for k, v in shims.items())
        lines += [
            f"Over the {MONTE_CARLO_BUILDS} Monte Carlo builds, the largest RMS of any field has "
            f"10th, 50th and 90th percentiles {low:.4f}, {middle:.4f} and {high:.4f} waves. "
            f"RayCrafter shims the gap behind lens {SHIMMED_GAP + 1} by: {changes}. The files "
            f"`_less` and `_more` have it {SHIM_STEP_MM:g} mm to either side.",
            "",
        ]
    lines += [
        "**Pass** (`pages/tolerancing_builds_section.py`, the site's own tolerances): RMS wavefront of "
        "every field within `RMS_WAVEFRONT` (1e-3 waves); refocus within `BEST_FOCUS` (a hundredth "
        "of the depth of focus); chief rays within `RAY_POSITION` (a hundredth of the Airy "
        "radius). RayCrafter adds the source's tilt to each field's x and y angles and Zemax turns "
        "the source as one body, so where the source is tilted "
        + (
            "**a Partial is predicted** (up to 2.4e-3 mm)"
            if shims
            else "9e-6 mm is predicted, still a match (the fields are only 0.5 deg)"
        )
        + "; with that allowed for, they must agree as the others do"
        + ("; Zemax's best gap gains less than `RMS_WAVEFRONT` over RayCrafter's" if shims else "")
        + ".",
        "",
        "**Checked before the run:** a ray trace of these files in plain numpy "
        "(`tests/test_unit/plain_zmx_trace.py`, neither RayCrafter nor Optiland), put in place of "
        "Zemax's output, matches on every row but the Partial predicted above.",
        "",
        "**Other outcomes:** the design's own file off: a fault of the request, not of a build. "
        "One kind of error off in its chief ray: a sign or a pivot, in `build_files` or in "
        "RayCrafter's `perturbation` (`return_pass_errors` for a lens met twice). Single errors "
        "right and whole builds off: the order in which RayCrafter applies them.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    """Write (``--write``) or compare every design of stage B."""
    for design in DESIGNS:
        if "--write" in sys.argv:
            print(f"{design.name}: {write_builds(design)} files")
        else:
            print(json.dumps({design.name: compare(design)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
