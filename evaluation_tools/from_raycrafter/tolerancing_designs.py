"""RayCrafter's tolerance analysis against Zemax, one error at a time (raycrafter #257, stage A).

RayCrafter's tolerance analysis judges each build of a design by ``evaluate_errors``: the design
with the build's errors (``perturbation.perturbed``), its image plane refocused to the plane where
the worst of 13 field points (``tolerancing.field_grid``) is least bad, and each field's RMS
wavefront there. Stage A checks those builds and that refocus against Zemax, error by error,
whatever Zemax's own tolerancer would do. Stage B is ``tolerancing_builds`` (whole builds, and a
return pass) and ``tolerancing_sensitivity`` (Zemax's own table).

For each design of ``DESIGNS`` and each lens, one file per sensitivity term of RayCrafter's
tolerance set, at + and - its tolerance (``tolerance_set_summary``): a decentre in y, a tilt about
x, a wedge about x (round lenses: the turned errors do the same, turned), the gap behind the lens
(not the last: that gap is the refocus), the centre thickness and the focal length. Each is the
design's own export with that one error written into it (``perturbed_designs.with_errors``), by
Zemax's documented conventions, not by RayCrafter. ``tolerancing/errors.json`` records each
file's errors, so that the comparison does not depend on a later tolerance table (#259).

Zemax, on each file (``from_zemax/zemax_tolerancing.py``): its status must be Okay, Quick Focus on
the RMS wavefront puts the image near focus, and the RMS wavefront from the centroid (RWCE) of
each of RayCrafter's 13 field points is read with the image moved in steps either side. The
points are RayCrafter's grid lights, each as Zemax's field angles: a beam's x and y angles (whose
tangents are its slopes, as in Zemax). The diagonals reach past the file's largest field in x
and y angle, so the step adds a field there first; the chief rays it reads show that the points
are RayCrafter's (``field_check``). Every error is symmetric under x -> -x, and so is the set of
points, so Zemax's sign of x (shown only for y so far) cannot change a row.

``compare`` then sets beside RayCrafter's build (``evaluate_errors``, refocus alone):

- each field's RMS wavefront at RayCrafter's refocused plane, Zemax's read off its own curve (a
  parabola through the five steps nearest that plane);
- the refocus: where the largest of Zemax's own curves (each field's variance, a parabola in the
  image's position) is least, against RayCrafter's refocus run on past its 1e-3 mm stop
  (``FINE_REFOCUS_TOLERANCE_MM``). Both are the move of the image from where the file has it.

Run from the repository root::

    uv run python -m evaluation_tools.from_raycrafter.tolerancing_designs --write   # files, settings
    uv run python -m evaluation_tools.from_raycrafter.tolerancing_designs           # compare

``--write`` builds scan lens D (``scan_lens_d_bench``), writes its project and records (then
``export_zmx`` writes its ``.zmx``), and with ``--write`` again once that is done, every design's
files, settings and predictions.
"""

from __future__ import annotations

import contextlib
import csv
import json
import math
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.perturbed_designs import with_errors
from evaluation_tools.from_zemax.zemax_text import split_surfaces

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
FOLDER = "tolerancing"  # beside the design's own file, and the Zemax output's folder
OUTPUT = f"Zemax_reference_output/{FOLDER}"
ERRORS_FILE = f"{FOLDER}/errors.json"
PREDICTIONS_FILE = f"{FOLDER}/raycrafter_predictions.json"
SETTINGS_FILE = "zemax_analyses.json"
ISSUE = "https://github.com/raycrafter-optical-design/raycrafter/issues/257"
MARKDOWN_HEADING = "## Tolerancing builds, one error at a time"
# The terms written: (the tolerance's name in RayCrafter's tolerance set, the build error, the
# file's word for it). A round design's x decentre and y tilt and wedge do what these do, turned.
TERMS = (
    ("decentre_mm", "decentre_y_mm", "decentre_y"),
    ("tilt_deg", "tilt_x_deg", "tilt_x"),
    ("wedge_deg", "wedge_x_deg", "wedge_x"),
    ("gap_mm", "gap_mm", "gap"),
    ("centre_thickness_mm", "centre_thickness_mm", "centre_thickness"),
    ("focal_length_percent", "focal_length_percent", "focal_length"),
)
KIND_WORDS = {word: error for _tolerance, error, word in TERMS}
# How many scan steps on each side of the point read off Zemax's curve (five in all).
NEAREST_STEPS = 5
MINIMAX_POINTS = 4001


@dataclass(frozen=True)
class ToleranceDesign:
    """One design of stage A: its folder, and the steps of Zemax's scan through focus (mm).

    The scan reaches far enough each way of Quick Focus's answer (the least of the file's fields'
    mean RMS wavefront) to hold RayCrafter's refocus and a few steps more, and its steps are fine
    enough that a parabola through five of them is exact to well under 1e-4 waves.
    """

    name: str
    scan_reach_mm: float
    scan_step_mm: float

    @property
    def folder(self) -> Path:
        """The design's folder."""
        return FROM_RAYCRAFTER / self.name


DESIGNS = (
    # f/6.25 at 555 nm (depth of focus 0.087 mm). Its fields' own foci spread over 0.4 mm and
    # RayCrafter's refocus, the worst field's least, is 0.32 mm from the axis's best focus.
    ToleranceDesign("250mm_TL_achro_obj_at_infinity", 0.4, 0.02),
    # f/13.6 at 920 nm (depth of focus 0.68 mm): the fields' foci within 0.3 mm of each other,
    # RayCrafter's refocus within 0.05 mm of the focus of their mean variance.
    ToleranceDesign("tolerancing_scan_lens_D", 0.4, 0.04),
)
BY_NAME = {design.name: design for design in DESIGNS}

# ---------------------------------------------------------------------------- scan lens D ---
# Scan lens D of raycrafter #252, as RayCrafter's tests/scan_lenses.py builds it (the tests are
# not installed, so it is repeated here): (part number, flipped, gap behind in mm).
SCAN_LENS_D = (
    ("ACN254-040-A", False, 0.27),
    ("ACT508-400-C", False, 3.66),
    ("AC300-100-B", True, 3.98),
    ("AC508-150-B", True, 33.36),
    ("LA5215", False, None),
)
SCANNER_GAP_MM = 18.0
BEAM_DIAMETER_MM = 5.5
FIELD_ANGLES_DEG = (0.0, 5.5, 11.0)
WAVELENGTH_NM = 920.0
SCAN_LENS_D_NAME = "tolerancing_scan_lens_D"


def scan_lens_d_bench():
    """Scan lens D: the lenses at their gaps, the source (the scanner) 18 mm in front, 5.5 mm
    beams at 0, 5.5 and 11 degrees and 920 nm, the image at the best focus of the axis
    (RayCrafter's ``tests/scan_lenses.scan_lens_bench``)."""
    from raycrafter import Bench

    bench = Bench(empty=True)
    for number, (part_number, flipped, _gap) in enumerate(SCAN_LENS_D):
        # Far apart at first, so that each goes behind the last; the gaps are set below.
        added = bench.add_lens(part_number, front_z_mm=100.0 + 1000.0 * number)
        if flipped:
            bench.flip_lens(added.index)
    for number, (_part_number, _flipped, gap_mm) in enumerate(SCAN_LENS_D):
        if gap_mm is not None:
            bench.set_gap(number, gap_mm)
    bench.lock_source_gap(False)
    bench.set_source_z(bench.elements[0].front_z_mm - SCANNER_GAP_MM)
    bench.lock_source_gap(True)
    bench.set_field(0, diameter_mm=BEAM_DIAMETER_MM, wavelength_nm=WAVELENGTH_NM)
    for angle_deg in FIELD_ANGLES_DEG[1:]:
        bench.add_field(angle_deg=angle_deg)
    bench.select_field(0)
    bench.autofocus()
    return bench


def write_scan_lens_d() -> None:
    """Scan lens D's folder: its project, ``design.json`` and the standard settings (the
    ``tolerancing`` entry is added by ``write_files``; ``export_zmx`` writes the ``.zmx``)."""
    folder = FROM_RAYCRAFTER / SCAN_LENS_D_NAME
    folder.mkdir(exist_ok=True)
    scan_lens_d_bench().save_project(str(folder / f"{SCAN_LENS_D_NAME}.raycrafter"))
    parts = ", ".join(part for part, _flipped, _gap in SCAN_LENS_D)
    design = {
        "name": SCAN_LENS_D_NAME,
        "group": "singlets_achromats",
        "title": "Scan lens D of the tolerance analysis",
        "summary": (
            f"Five Thorlabs lenses ({parts}), the scanner 18 mm in front of the first, a 5.5 mm "
            "beam at 0, 5.5 and 11 degrees and 920 nm: the redesigned 75 mm scan lens on which "
            "RayCrafter's tolerance analysis was first tried (raycrafter #252)."
        ),
        "tests": (
            "RayCrafter's tolerance analysis, one build error at a time, against Zemax "
            "(raycrafter #257, stage A): each lens decentred, tilted, wedged, its gap, centre "
            "thickness and focal length off by its tolerance, each build's RMS wavefront per "
            "field and its refocus."
        ),
        "raycrafter_issues": [257, 252],
        "raycrafter_project": f"{SCAN_LENS_D_NAME}.raycrafter",
        "zmx": f"{SCAN_LENS_D_NAME}.zmx",
        "wavelengths_um": [WAVELENGTH_NM / 1000],
    }
    settings = {
        "zmx": f"{SCAN_LENS_D_NAME}.zmx",
        "as_exported": {
            "field_type": "Angle",
            "fields_y": list(FIELD_ANGLES_DEG),
            "afocal_image_space": False,
            "wavelengths_um": [WAVELENGTH_NM / 1000],
            "aperture_type": "EntrancePupilDiameter",
            "aperture_value": BEAM_DIAMETER_MM,
        },
        "sampling": {
            "ray_rings": 10,
            "fft_pupil": "S_256x256",
            "wavefront_map": "S_64x64",
            "huygens_pupil": "S_128x128",
            "huygens_image": "S_128x128",
            # 1 um pixels: the Airy radius is 15 um (f/13.6 at 920 nm)
            "huygens_image_delta_um": 1.0,
            # The cutoff, 1 / (lambda N), is 80 per mm
            "mtf_max_per_mm": 80.0,
            "focus_range_mm": 2.0,
        },
    }
    for name, content in (("design.json", design), (SETTINGS_FILE, settings)):
        text = json.dumps(content, indent=1, ensure_ascii=False) + "\n"
        (folder / name).write_text(text, encoding="utf-8")


# ----------------------------------------------------------------------------- the files ---
def design_state(design: ToleranceDesign):
    """RayCrafter's design, from its project."""
    from raycrafter import Bench

    bench = Bench(empty=True)
    bench.load_project(design.folder / f"{design.name}.raycrafter")
    return bench.state()


def lens_surfaces(text: str, state) -> dict[int, tuple[int, int]]:
    """By RayCrafter's element index, the first and last surface of each lens in the file: the
    surface whose comment is the lens's name, and those after it as long as the one before is
    glass. Checked against the number of surfaces RayCrafter gives the lens."""
    from raycrafter.core.state import PlacedLens

    _header, blocks, _tail = split_surfaces(text)
    found, start = {}, 0
    for index, element in enumerate(state.elements):
        if not isinstance(element, PlacedLens):
            continue
        comment = re.compile(rf"(?m)^\s+COMM {re.escape(element.name)}\s*$")
        first = next(n for n in range(start, len(blocks)) if comment.search(blocks[n]))
        last = first
        while re.search(r"(?m)^\s+GLAS ", blocks[last]):
            last += 1
        if last - first + 1 != len(element.surfaces_in_use()):
            raise ValueError(f"{element.name}: surfaces {first} to {last} are not the lens")
        found[index], start = (first, last), last + 1
    return found


def error_entries(state) -> list[dict[str, Any]]:
    """One entry for each file: the design's own, then each lens's terms at + and - its
    tolerance (``TERMS``; a tolerance of 0, such as the last lens's gap, is left out)."""
    from raycrafter.core.tolerances import tolerance_set_summary

    entries: list[dict[str, Any]] = [{"file": None, "element": None, "lens": "", "errors": {}}]
    for lens in tolerance_set_summary(state)["lenses"]:
        for tolerance_name, error, word in TERMS:
            size = float(lens[tolerance_name])
            if not size > 0.0:
                continue
            for sign, sign_word in ((1.0, "plus"), (-1.0, "minus")):
                entries.append(
                    {
                        "file": f"{FOLDER}/lens{lens['element'] + 1}_{word}_{sign_word}.zmx",
                        "element": lens["element"],
                        "lens": lens["name"],
                        "errors": {error: sign * size},
                    }
                )
    return entries


def zemax_fields(state, text: str) -> list[list[float]]:
    """RayCrafter's grid of fields (``tolerancing.field_grid``), each as Zemax's field angles in
    degrees (x, y): the beam's angles in x and y (``BeamField.angle_x_deg``, ``angle_deg``, whose
    tangents are its slopes, as Zemax's field angles are). Checked: the file's largest field is
    the grid's largest angle to the axis. The diagonal points reach a little past it in x and y
    angle (1.0062 of it at 11 degrees): the Zemax step adds a field there
    (``zemax_tolerancing``)."""
    from raycrafter.core.state import BeamField
    from raycrafter.core.tolerancing import field_grid

    grid = field_grid(state, state.tolerances.wavelengths_nm)
    header = split_surfaces(text)[0]
    values = {
        key: [float(word) for word in line.split()[1:]]
        for line in header.splitlines()
        for key in ("XFLN", "YFLN")
        if line.startswith(key + " ")
    }
    largest_deg = max(math.hypot(x, y) for x, y in zip(values["XFLN"], values["YFLN"]))
    if abs(largest_deg - grid.max_angle_deg) > 1e-9:
        raise ValueError(
            f"the file's largest field is {largest_deg}, the grid's {grid.max_angle_deg}"
        )
    if not all(isinstance(light, BeamField) for light in grid.lights):
        raise ValueError("only beams are written as Zemax's field angles here")
    return [[light.angle_x_deg + 0.0, light.angle_deg + 0.0] for light in grid.lights]


def off_axis_deg(x_deg: float, y_deg: float) -> float:
    """The angle to the axis (degrees) of a beam with Zemax's field angles x and y (degrees),
    whose tangents are its slopes."""
    return math.degrees(
        math.atan(math.hypot(math.tan(math.radians(x_deg)), math.tan(math.radians(y_deg))))
    )


def file_texts(design: ToleranceDesign, state) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Each file's entry (the design's own first, then ``error_entries``) and the text of each
    file to write, by its path in the design's folder."""
    zmx = f"{design.name}.zmx"
    text = (design.folder / zmx).read_text(encoding="utf-8")
    surfaces = lens_surfaces(text, state)
    entries = error_entries(state)
    entries[0]["file"] = zmx
    texts = {}
    for entry in entries[1:]:
        first, last = surfaces[entry["element"]]
        texts[entry["file"]] = with_errors(text, first, last, entry["errors"])
    return entries, texts


def write_files(design: ToleranceDesign) -> list[str]:
    """Write the design's files, ``errors.json``, RayCrafter's predictions and the
    ``tolerancing`` settings; return the files (the design's own first)."""
    state = design_state(design)
    text = (design.folder / f"{design.name}.zmx").read_text(encoding="utf-8")
    entries, texts = file_texts(design, state)
    (design.folder / FOLDER).mkdir(exist_ok=True)
    for relative, written in texts.items():
        (design.folder / relative).write_text(written, encoding="utf-8", newline="\n")
    write_json(design.folder / ERRORS_FILE, entries)
    write_json(design.folder / PREDICTIONS_FILE, [raycrafter_build(state, e) for e in entries])
    settings_path = design.folder / SETTINGS_FILE
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    settings[FOLDER] = {
        "files": [entry["file"] for entry in entries],
        "fields_deg": zemax_fields(state, text),
        "scan_reach_mm": design.scan_reach_mm,
        "scan_step_mm": design.scan_step_mm,
        "reason": (
            "raycrafter #257 stage A: RayCrafter's tolerance builds, one error at a time, and "
            "their refocus, against Zemax's RMS wavefront through focus at RayCrafter's 13 field "
            "points; see evaluation_tools/from_raycrafter/tolerancing_designs.py"
        ),
    }
    write_json(settings_path, settings)
    return settings[FOLDER]["files"]


def write_json(path: Path, content: Any) -> None:
    """Write a design's JSON file as every one of the tolerancing steps does."""
    path.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- RayCrafter ---
# RayCrafter stops refocusing a build once a step would move its plane by less than
# ``tolerancing.REFOCUS_TOLERANCE_MM`` (1e-3 mm; since 28 Dec 2026 less where that would cost a
# field 0.001 of Strehl ratio), so its refocus is within about that of the plane its own criterion
# picks. That is above the refocus row's match limit where the depth of
# focus is short (0.87 um on the achromat, a hundredth of 87 um), so a row could be Partial by
# the stop alone. The refocus compared is therefore RayCrafter's own refocus run on to
# ``FINE_REFOCUS_TOLERANCE_MM``: the same criterion and steps, stopped later. Its RMS rows are the
# build as RayCrafter gives it, each set beside Zemax's at the same plane.
FINE_REFOCUS_TOLERANCE_MM = 1e-5


@contextlib.contextmanager
def _refocus_stopped_at(tolerance_mm: float) -> Iterator[None]:
    """RayCrafter's tolerancing refocus stopped at ``tolerance_mm`` for the duration."""
    from raycrafter.core import tolerancing

    if not hasattr(tolerancing, "REFOCUS_TOLERANCE_MM"):
        raise AttributeError("RayCrafter's tolerancing has no REFOCUS_TOLERANCE_MM to tighten")
    kept = tolerancing.REFOCUS_TOLERANCE_MM
    tolerancing.REFOCUS_TOLERANCE_MM = tolerance_mm
    try:
        yield
    finally:
        tolerancing.REFOCUS_TOLERANCE_MM = kept


def raycrafter_build(state, entry: dict[str, Any]) -> dict[str, Any]:
    """RayCrafter's build of one file (``evaluate_errors``, the image plane refocused alone):
    each grid field's RMS wavefront (waves) and the refocus (mm, from where the build put it),
    and the same refocus run on to ``FINE_REFOCUS_TOLERANCE_MM`` (``refocus_fine_mm``)."""
    from raycrafter.core.perturbation import ElementErrors
    from raycrafter.core.tolerance_analyses import evaluate_errors

    errors = (
        {} if entry["element"] is None else {entry["element"]: ElementErrors(**entry["errors"])}
    )
    build = evaluate_errors(state, errors, compensator_gaps=[])["build"]
    with _refocus_stopped_at(FINE_REFOCUS_TOLERANCE_MM):
        fine = evaluate_errors(state, errors, compensator_gaps=[])["build"]
    return {
        "file": entry["file"],
        "rms_wavefront_waves": [field["rms_wavefront_waves"] for field in build["fields"]],
        "refocus_mm": build["refocus_mm"],
        "refocus_converged": build.get("refocus_converged", True),
        "refocus_fine_mm": fine["refocus_mm"],
        "refocus_fine_converged": fine.get("refocus_converged", True),
    }


# -------------------------------------------------------------------------------- Zemax ---
def read_scan(path: Path) -> dict[str, dict[int, tuple[np.ndarray, np.ndarray]]]:
    """Zemax's ``wavefront_through_focus.csv``: by file and field number, the image's moves (mm,
    from where the file has it) and the RMS wavefront there (waves), in order of the move."""
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    curves: dict[str, dict[int, list[tuple[float, float]]]] = {}
    for row in rows:
        points = curves.setdefault(row["file"], {}).setdefault(int(row["field"]), [])
        points.append((float(row["moved_mm"]), float(row["rms_wavefront_centroid_waves"])))
    return {
        name: {field: tuple(map(np.array, zip(*sorted(p)))) for field, p in fields.items()}
        for name, fields in curves.items()
    }


def rms_at(moved_mm: np.ndarray, rms_waves: np.ndarray, at_mm: float) -> float:
    """Zemax's RMS wavefront at one position of the image: the variance's parabola through the
    ``NEAREST_STEPS`` steps nearest it. NaN outside the scan."""
    if not moved_mm.min() <= at_mm <= moved_mm.max():
        return float("nan")
    nearest = np.argsort(np.abs(moved_mm - at_mm))[:NEAREST_STEPS]
    curve = np.polyfit(moved_mm[nearest], rms_waves[nearest] ** 2, 2)
    return float(math.sqrt(max(float(np.polyval(curve, at_mm)), 0.0)))


def minimax_focus_mm(curves: list[tuple[np.ndarray, np.ndarray]]) -> float:
    """Where the largest of the fields' RMS wavefronts is least, on Zemax's curves (as
    RayCrafter's refocus is defined, ``tolerancing._best_common_focus``). First on each field's
    variance fitted by a parabola over the whole scan; then, about that, on parabolas through the
    ``NEAREST_STEPS`` steps nearest it, which a curve that is not quite a parabola cannot move.
    NaN if it is within two steps of an end of the scan (it may lie beyond)."""
    low = max(float(moved.min()) for moved, _rms in curves)
    high = min(float(moved.max()) for moved, _rms in curves)
    step = min(float(np.min(np.diff(moved))) for moved, _rms in curves)
    shifts = np.linspace(low, high, MINIMAX_POINTS)
    fits = [np.polyfit(moved, rms**2, 2) for moved, rms in curves]
    coarse = float(shifts[int(np.argmin(np.max([np.polyval(f, shifts) for f in fits], axis=0)))])
    if not low + 2 * step <= coarse <= high - 2 * step:
        return float("nan")
    local = []
    for moved, rms in curves:
        nearest = np.argsort(np.abs(moved - coarse))[:NEAREST_STEPS]
        local.append(np.polyfit(moved[nearest], rms[nearest] ** 2, 2))
    shifts = np.linspace(coarse - 2 * step, coarse + 2 * step, MINIMAX_POINTS)
    return float(shifts[int(np.argmin(np.max([np.polyval(f, shifts) for f in local], axis=0)))])


def kind_of(entry: dict[str, Any]) -> str:
    """The kind of error of a file: "design" for the design's own, else the build error."""
    return next(iter(entry["errors"]), "design")


def field_check(
    folder: Path, design_file: str, fields_deg: list[list[float]], output: str = OUTPUT
) -> dict[str, Any]:
    """Whether Zemax's field points are RayCrafter's, from the chief rays of the design's own
    file (``chief_rays.csv``, ``quick_focus.csv``). The design is round, so every point at the
    largest angle to the axis (the edges of x and y and the diagonals) has its chief ray at the
    same height on the image as the file's own largest field had before the step added a field:
    a diagonal at another angle (a different convention of field angle), or every point moved
    (the normalisation), shows as a difference.

    Returns
    -------
    dict
        ``largest_relative_difference`` and ``points`` (how many were checked), or ``missing``.
    """
    rows = csv_rows(folder / output / "chief_rays.csv")
    foci = [
        row for row in csv_rows(folder / output / "quick_focus.csv") if row["file"] == design_file
    ]
    chiefs = {int(row["field"]): row for row in rows if row["file"] == design_file}
    if not foci or len(chiefs) != len(fields_deg):
        return {"missing": f"Zemax gave no chief rays of {design_file}"}
    try:
        reference_mm = math.hypot(
            float(foci[0]["largest_own_field_chief_x_mm"]),
            float(foci[0]["largest_own_field_chief_y_mm"]),
        )
        largest_deg = max(off_axis_deg(*point) for point in fields_deg)
        heights_mm = [
            math.hypot(float(chiefs[number]["chief_x_mm"]), float(chiefs[number]["chief_y_mm"]))
            for number, point in enumerate(fields_deg, start=1)
            if abs(off_axis_deg(*point) - largest_deg) < 1e-9
        ]
    except (KeyError, ValueError):
        return {"missing": f"Zemax gave no number for some chief ray of {design_file}"}
    if not reference_mm > 0.0 or not all(math.isfinite(height) for height in heights_mm):
        return {"missing": f"Zemax's chief rays of {design_file} are not usable"}
    return {
        "largest_relative_difference": max(abs(h - reference_mm) for h in heights_mm)
        / reference_mm,
        "points": len(heights_mm),
    }


def csv_rows(path: Path) -> list[dict[str, str]]:
    """The rows of a table Zemax's step wrote; none where there is no such file."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def compare(design: ToleranceDesign) -> dict[str, Any]:
    """Each file's RayCrafter build beside Zemax's curves (module docstring); ``not_run`` with
    RayCrafter's predictions until Zemax has been run with the step."""
    entries = json.loads((design.folder / ERRORS_FILE).read_text(encoding="utf-8"))
    scan_path = design.folder / OUTPUT / "wavefront_through_focus.csv"
    state = design_state(design)
    builds = [raycrafter_build(state, entry) for entry in entries]
    if not scan_path.exists():
        return {
            "not_run": "Zemax has not been run with the tolerancing step yet",
            "files": [{**b, "kind": kind_of(e)} for b, e in zip(builds, entries, strict=True)],
        }
    settings = json.loads((design.folder / SETTINGS_FILE).read_text(encoding="utf-8"))
    scans = read_scan(scan_path)
    results = []
    for entry, build in zip(entries, builds, strict=True):
        curves = scans.get(entry["file"], {})
        fields = [curves.get(number) for number in range(1, len(build["rms_wavefront_waves"]) + 1)]
        result = {**build, "kind": kind_of(entry), "errors": entry["errors"]}
        if not all(fields):
            result["missing"] = "Zemax gave no curve for some field of this file"
            results.append(result)
            continue
        result["zemax_rms_wavefront_waves"] = [
            rms_at(moved, rms, build["refocus_mm"]) for moved, rms in fields
        ]
        result["zemax_refocus_mm"] = minimax_focus_mm(fields)
        results.append(result)
    return {
        "files": results,
        "field_check": field_check(
            design.folder, entries[0]["file"], settings[FOLDER]["fields_deg"]
        ),
    }


def compare_tolerancing(design_dir: Path) -> dict[str, Any] | None:
    """``compare`` for a design of ``DESIGNS`` that has its files; None for any other."""
    design = BY_NAME.get(design_dir.name)
    if design is None or not (design_dir / ERRORS_FILE).exists():
        return None
    return compare(design)


# ----------------------------------------------------------------------------- markdown ---
def markdown_section(design: ToleranceDesign) -> str:
    """The section of ``zemax_analyses.md`` that says what is asked and predicts it."""
    predictions = json.loads((design.folder / PREDICTIONS_FILE).read_text(encoding="utf-8"))
    entries = json.loads((design.folder / ERRORS_FILE).read_text(encoding="utf-8"))
    lines = [
        MARKDOWN_HEADING,
        "",
        f"([raycrafter #257]({ISSUE}), stage A; `tolerancing`, added to a run with "
        "`--only tolerancing` or with the first run.) Each file in `tolerancing/` is this "
        "design's export with one build error of RayCrafter's tolerance set written in, at + "
        "and - its tolerance (`tolerancing/errors.json`; written by "
        "`evaluation_tools/from_raycrafter/tolerancing_designs.py` from Zemax's conventions, "
        "not by RayCrafter). On each, Zemax checks the status is Okay, runs Quick Focus on the "
        "RMS wavefront, adds a field at the farthest diagonal (RayCrafter's diagonals are at the "
        "largest angle to the axis, so a little past the largest field in x and y angle), reads "
        "the chief rays, and reads the RMS "
        "wavefront from the centroid (RWCE) at RayCrafter's 13 field points (`fields_deg` in the "
        "settings) with the image moved "
        f"{design.scan_step_mm:g} mm at a time over {design.scan_reach_mm:g} mm either way.",
        "",
        "**Predictions** (RayCrafter's `evaluate_errors`, refocus alone; all 13 fields in "
        "`tolerancing/raycrafter_predictions.json`): the refocus, the RMS wavefront on the "
        "axis and the largest over the fields, at the refocused plane.",
        "",
        "| File | Error | Refocus (mm) | RMS on axis (waves) | Largest RMS (waves) |",
        "|---|---|---|---|---|",
    ]
    for entry, build in zip(entries, predictions, strict=True):
        error = ", ".join(f"{name} {value:+g}" for name, value in entry["errors"].items())
        rms = build["rms_wavefront_waves"]
        lines.append(
            f"| `{entry['file']}` | {entry['lens'] + ': ' if entry['lens'] else ''}"
            f"{error or 'none (the design)'} | {build['refocus_mm']:+.5f} | {rms[0]:.5f} | "
            f"{max(rms):.5f} |"
        )
    lines += [
        "",
        "**Pass** (`pages/tolerancing_section.py`, the site's own tolerances): each field's RMS "
        "wavefront, Zemax's read off its curve at RayCrafter's refocused plane, a Match on "
        "`RMS_WAVEFRONT` (within 1e-3 waves); the refocus, where the largest of Zemax's curves "
        "is least, a Match on `BEST_FOCUS` (within the larger of 1e-4 mm and a hundredth of the "
        "depth of focus: 0.87 um on the achromat). RayCrafter stops refocusing within 1e-3 mm, "
        "so the refocus compared is its own run on to 1e-5 mm (`refocus_fine_mm` in the "
        "predictions). A dry run with RayCrafter's own RMS wavefront through focus in place of "
        "Zemax's (each build's image moved and traced again, about where Quick Focus would put "
        "it) matches on every row: within 4e-7 waves, and the refocus within 1.2e-4 mm (7e-4 mm "
        "with RayCrafter's refocus as it stops). On the design's own file, every point at the "
        "largest angle to the axis must have its chief ray as high on the image as the file's "
        "largest field (to 1e-6 of it), or the rows are one Fail: the points are not RayCrafter's.",
        "",
        "**Other outcomes:** the design's own file off, but its builds' changes from it right: "
        "the standard set's wavefront, not the builds. One kind of error off on every lens: "
        "that error is written differently in the two (its convention in "
        "`perturbed_designs.with_errors`, or RayCrafter's `perturbation`). The RMS right but "
        "the refocus off: the refocus criterion (RayCrafter's minimax of the 13 fields), not "
        "the builds. A file Zemax calls not Okay is a failed step: a fault in the request.",
        "",
    ]
    return "\n".join(lines)


def write_markdown(design: ToleranceDesign) -> None:
    """Put ``markdown_section`` at the end of the design's ``zemax_analyses.md``, in place of
    an earlier one."""
    path = design.folder / "zemax_analyses.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    kept = text.split(MARKDOWN_HEADING)[0].rstrip("\n")
    path.write_text((kept + "\n\n" if kept else "") + markdown_section(design), encoding="utf-8")


def main() -> int:
    """Write (``--write``) or compare every design of ``DESIGNS``."""
    if "--write" in sys.argv:
        if not (FROM_RAYCRAFTER / SCAN_LENS_D_NAME / f"{SCAN_LENS_D_NAME}.raycrafter").exists():
            write_scan_lens_d()
            print("wrote scan lens D: now run export_zmx", SCAN_LENS_D_NAME, "and --write again")
            return 0
        for design in DESIGNS:
            files = write_files(design)
            write_markdown(design)
            print(f"{design.name}: {len(files)} files")
        return 0
    for design in DESIGNS:
        print(json.dumps({design.name: compare(design)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
