"""Compare RayCrafter, as its user sees it, with our own Zemax run of a design.

Usage::

    uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/twinkle_scan_lens

RayCrafter does all its own calculating (``raycrafter.Bench``) and draws its own plots
(``Bench.plot``, what its window shows); here Zemax's points are only drawn over them. It is the
RayCrafter pinned in ``pyproject.toml`` (a commit of ``dev`` or a release), recorded in the result.

Where the design's image surface is curved, RayCrafter is compared on it as in the file:

* ``field_sweep``: the image curved, as in the file.
* ``as_authored``: the galvo scan as in the file. RayCrafter's import turns each angle of the
  galvo into a beam (raycrafter #168), compared with Zemax's configuration at that angle
  (``compare_authored_galvo``); if it refuses the file, that is recorded instead.

The other comparisons use flat images, to test everything else:

* ``field_sweep_flat_image``: the file Zemax saved, with its own fields.
* ``as_authored_flat_image``: the galvo scan on a flat image, RayCrafter given the straight
  file with a beam at the equivalent angle for each galvo angle (``equivalent_angle_deg``).
  Everything after the galvo is rotationally symmetric, so distances from the axis, spot sizes
  and wavefronts are comparable.

Where RayCrafter is compared on the file as authored (no field sweep or galvo scan) and refuses
it, the refusal is all that is written (``import_refused``), before a Zemax run as well as after.

Where Zemax saved them, ``compare_fields`` also scores RayCrafter's rays at the image ray by ray
(``fields[].rays_by_ray``, and ``other_wavelengths[].rays_by_ray``) and its RMS spot against focus
(``fields[].through_focus``), as the designs made in RayCrafter are (``raycrafter_rays_focus.py``).

Writes ``raycrafter_analysis/zemax_comparison.json`` and ``raycrafter_analysis/figs/*.png``.
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
import warnings
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from raycrafter import Bench

from evaluation_tools.designs import single_file
from evaluation_tools.differences import largest_size, worst_absolute
from evaluation_tools.from_raycrafter import folds
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_raycrafter.geometric_mtf import (
    geometric_mtf_entry,
    instead_of_diffraction,
    is_geometric,
)
from evaluation_tools.from_raycrafter.image_rays import drawn_rays
from evaluation_tools.from_raycrafter.overlays import field_curvature_overlay
from evaluation_tools.from_raycrafter.spot_convergence import (
    ray_fan_at_pupil_points,
    rms_spot_at_pupil_points,
)
from evaluation_tools.from_raycrafter.strehl_evidence import strehl_on_zemax_grid
from evaluation_tools.from_raycrafter.wavefront_map_fit import raycrafter_map_rms_waves
from evaluation_tools.from_raycrafter.wavefront_map_nodes import map_is_too_coarse, node_comparison
from evaluation_tools.from_zemax import collection, same_quantities
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.analyze_raycrafter import SETTINGS_FILE, widen_paraxial_lenses
from evaluation_tools.from_zemax.compare_optiland import area_weighted_rms, hexapolar_weights
from evaluation_tools.from_zemax.exact_mtf_comparison import (
    against_exact,
    exact_curves,
    one_wavelength,
)
from evaluation_tools.from_zemax.extra_fields import read_extra_fields, stopped
from evaluation_tools.from_zemax.huygens_trust import huygens_mtf_untrusted_reason
from evaluation_tools.from_zemax.image_height_angles import (
    chief_ray_angles_deg,
    stopped_at_pupil_points,
)
from evaluation_tools.from_zemax.make_zemax_reference import FIELD_SCAN_POINTS
from evaluation_tools.from_zemax.mtf_at_zemax_frequencies import (
    at_zemax_frequencies,
    carried_on,
)
from evaluation_tools.from_zemax.optiland_fields import fields_set_for_zemax
from evaluation_tools.from_zemax.optiland_fields import settings_of as zemax_settings_of
from evaluation_tools.from_zemax.parallel_light import (
    PARALLEL,
    compare_other_configurations,
    compare_parallel_light,
    leaves_parallel,
)
from evaluation_tools.from_zemax.psf_sections import FieldToDraw, psf_section_results
from evaluation_tools.from_zemax.pupil_share import pupil_share
from evaluation_tools.from_zemax.raycrafter_rays_focus import (
    rays_one_by_one,
    through_focus_of_field,
    zemax_rays_at_image,
)
from evaluation_tools.from_zemax.tilted_plate_axis import add_placed_as_in_zemax
from evaluation_tools.from_zemax.wavefront_sweep import wavefront_at_angles
from evaluation_tools.from_zemax.zemax_settings import planned_systems
from evaluation_tools.grid_distortion_plot import grid_distortion_comparison_figure
from evaluation_tools.image_simulation_figure import FOLDER as IMAGE_SIMULATION_FOLDER
from evaluation_tools.image_simulation_figure import image_simulation_figure
from evaluation_tools.mtf_plot import plot_zemax_mtf
from evaluation_tools.plot_style import RAYCRAFTER_COLOUR, ZEMAX_MARKS
from evaluation_tools.ray_diagram import ray_diagram
from evaluation_tools.raycrafter_label import branch_text
from evaluation_tools.refraction import direction_before, sphere_normals
from evaluation_tools.strehl_plot import strehl_spread_figure
from evaluation_tools.versions import versions
from evaluation_tools.zemax_spread import mtf_two_methods

SYSTEM = "field_sweep_flat_image"
CURVED_SYSTEM = "field_sweep"  # the same with the image curved, as the file has it
GALVO_SYSTEM = "as_authored_flat_image"
AUTHORED_GALVO_SYSTEM = "as_authored"
# The same galvo scan with Zemax's stop moved onto the galvo, where the beam pivots, so that
# Zemax's reference sphere is about the same stop as RayCrafter's (evaluation #269)
STOP_ON_GALVO_SYSTEM = "stop_on_galvo/as_authored_flat_image"
ZEMAX = ZEMAX_MARKS
ZEMAX_SECOND = {**ZEMAX, "marker": "s"}


def field_curvature_sign(description: dict) -> int:
    """Factor that turns Zemax's field curvature shift into RayCrafter's sign.

    RayCrafter measures the focus along the light, Zemax along its own z at the image, which runs
    against the light after an odd number of mirrors (``folds.parity``). So the sign is turned
    only then, not for every system.
    """
    return folds.parity(description)


def equivalent_angle_deg(galvo_deg: float) -> float:
    """Angle to the axis of the beam off a 45 degree mirror turned by ``galvo_deg``.

    The mirror turns about the line in its face that lies in the plane of the fold, so the beam
    leaves along (cos^2 t, sqrt(2) sin t cos t, sin^2 t).
    """
    return math.degrees(math.acos(math.cos(math.radians(galvo_deg)) ** 2))


def system_of(design_dir: Path) -> str:
    """The system RayCrafter is compared on: the field sweep with a flat image, or else the file
    with its own fields."""
    flat = zemax.reference_folder(design_dir) / SYSTEM
    return SYSTEM if flat.exists() else "own_fields"


def curved_system_of(design_dir: Path) -> str | None:
    """The field sweep on the file's curved image, if the design has one (Zemax was then run on
    a flat image too, which is what ``system_of`` gives)."""
    reference = zemax.reference_folder(design_dir)
    both = (reference / CURVED_SYSTEM).exists() and (reference / SYSTEM).exists()
    return CURVED_SYSTEM if both else None


def authored_galvo_results(design_dir: Path) -> dict:
    """The galvo scan of the file as authored, for ``zemax_comparison.json``.

    Returns ``as_authored_import_refused`` (why RayCrafter refuses the file; empty if it
    loads it) and, if it loads, the comparison under ``as_authored``. Anything that goes wrong
    in the comparison is recorded there as ``not_compared``, a Fail row on the page, so that
    one failure does not stop the analysis and leave the old results standing.
    """
    authored = single_file(design_dir, ".zmx").resolve()
    bench = Bench(empty=True)
    try:
        notes = list(bench.load_zmx(authored))
    except ValueError as error:
        return {"as_authored_import_refused": str(error).replace(str(authored), authored.name)}
    try:
        comparison = compare_authored_galvo(bench, design_dir)
    except Exception as error:  # noqa: BLE001 - any failure is shown as a Fail row
        message = str(error).replace(str(authored), authored.name)  # no paths of this machine
        comparison = {"not_compared": f"{type(error).__name__}: {message}"}
    return {
        "as_authored_import_refused": "",
        AUTHORED_GALVO_SYSTEM: {**comparison, "import_notes": notes},
    }


def compared_on_file_as_authored(design_dir: Path) -> bool:
    """Whether RayCrafter is compared on the file as authored, with its own fields.

    That is so unless the design's settings (``zemax_analyses.json``) plan a field sweep or a
    galvo scan, which are made on a file Zemax saved. The settings are read, not the output
    folders, so the answer is the same before a Zemax run as after it (evaluation #198).
    """
    planned = planned_systems(zemax_settings_of(design_dir))
    return not any(system in planned for system in (SYSTEM, GALVO_SYSTEM, AUTHORED_GALVO_SYSTEM))


def import_file_as_authored(design_dir: Path) -> tuple[str, tuple[Bench, list[str]] | None]:
    """Import the file RayCrafter is compared on, if that is the file as authored.

    Returns ``(refusal, imported)``. ``refusal`` is why RayCrafter's import refuses the file
    (empty if it loads it, or if the design is compared on another system). ``imported`` is
    the bench and import notes, for ``open_bench`` to adjust, or None. Only the import's own
    refusal is caught: an error in a later adjustment step is not a refusal.

    A refusal needs no Zemax run, so it is recorded before one as well as after: a Fail row with
    RayCrafter's message, shown first (``CLAUDE.md``, "Failures must be prominent"; evaluation
    #196). The paths of this machine are left out of the message.
    """
    if not compared_on_file_as_authored(design_dir):
        return "", None
    saved = zemax.reference_folder(design_dir) / system_of(design_dir) / "system.zmx"
    authored = single_file(design_dir, ".zmx").resolve()
    try:
        return "", import_system(design_dir)
    except ValueError as error:
        message = (
            str(error)
            .replace(str(saved.resolve()), saved.name)
            .replace(str(authored), authored.name)
        )
        return message, None


def refusal_of_file_as_authored(design_dir: Path) -> str:
    """Why RayCrafter refuses the file it is compared on, where that is the file as authored;
    empty if it loads it, or is compared on another system (``import_file_as_authored``)."""
    return import_file_as_authored(design_dir)[0]


def settings_of(design_dir: Path) -> dict:
    """The design's own adjustments for RayCrafter (``raycrafter.json``), if it has any."""
    path = design_dir / SETTINGS_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def import_system(design_dir: Path, system: str | None = None) -> tuple[Bench, list[str]]:
    """A system (default: ``system_of``) as RayCrafter's import gives it, and its import notes.

    Raises ``ValueError`` if the import refuses the file.
    """
    bench = Bench(empty=True)
    system = system or system_of(design_dir)
    saved = zemax.reference_folder(design_dir) / system / "system.zmx"
    path = saved if saved.exists() else single_file(design_dir, ".zmx")
    settings = zemax_settings_of(design_dir)
    angles_deg = fields_set_for_zemax(settings)
    if angles_deg is None or path == saved:
        return bench, list(bench.load_zmx(path))
    # The Zemax run gave the file these fields (own_fields.set_fields): RayCrafter imports a copy
    # of the file that has them, so that it traces the same beams, each placed by its own import
    # (an imported beam pivots where Zemax puts the pupil, which a beam added on the bench would
    # not: Thorlabs' OAP files, evaluation #196).
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / path.name
        copy.write_text(
            with_fields_y(
                read_zmx_text(path),
                angles_deg,
                settings["own_fields"].get("add_missing_fields", False),
            ),
            encoding="utf-8",
        )
        notes = list(bench.load_zmx(copy))
    notes = [note.replace(str(copy), path.name) for note in notes]
    return bench, notes + [
        "Given: the fields Zemax is given (own_fields.set_fields): "
        + ", ".join(f"{angle:g}" for angle in angles_deg)
        + " deg, written into a copy of the file"
    ]


def read_zmx_text(path: Path) -> str:
    """A ``.zmx`` file's text: UTF-16 where it starts with a byte-order mark (as OpticStudio
    saves it), else UTF-8, else Latin-1."""
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


# A file's field lines: one value per field each, after the keyword
FIELD_LINES = ("XFLN", "YFLN", "FWGN", "VDXN", "VDYN", "VCXN", "VCYN", "VANN")


def with_fields_y(text: str, angles_deg: list[float], add_missing: bool = False) -> str:
    """A ``.zmx`` text with the fields ``make_zemax_reference.set_own_fields`` gives Zemax.

    As there: the Y of each of the file's fields is replaced in place (its X becomes 0, its
    weight is kept), and the count must match, unless ``add_missing`` (``add_missing_fields``)
    and the file has fewer: then the rest are added, X 0 and weight 1.

    Raises
    ------
    ValueError
        If the file's fields are not angles (``FTYP``'s first value 0), have vignetting factors
        (they belong to its own fields), or are another number than ``angles_deg`` where none
        may be added.
    """
    lines = text.splitlines()
    words_of = {line.split()[0]: line.split() for line in lines if line.split()}
    if "FTYP" not in words_of or words_of["FTYP"][1] != "0":
        raise ValueError("the file's fields are not angles")
    in_file = int(words_of["FTYP"][3])
    adding = add_missing and in_file < len(angles_deg)
    if in_file != len(angles_deg) and not adding:
        raise ValueError(f"the file has {in_file} fields and fields_y {len(angles_deg)}")
    added = len(angles_deg) - in_file
    written = []
    for line in lines:
        words = line.split()
        if words and words[0] == "FTYP":
            words[3] = str(len(angles_deg))
            line = " ".join(words)
        elif words and words[0] in FIELD_LINES:
            own = [float(value) for value in words[1 : in_file + 1]]
            if words[0].startswith("V") and any(own):
                raise ValueError(f"the file's fields have vignetting factors ({words[0]})")
            if words[0] == "YFLN":
                values = list(angles_deg)
            elif words[0] == "FWGN":
                values = own + [1.0] * added
            else:
                values = [0.0] * len(angles_deg)
            line = " ".join([words[0], *(repr(float(value)) for value in values)])
        written.append(line)
    return "\n".join(written) + "\n"


def open_bench(
    design_dir: Path,
    system: str | None = None,
    imported: tuple[Bench, list[str]] | None = None,
) -> tuple[Bench, list[str]]:
    """A system (default: ``system_of``) as RayCrafter imports it, with the design's own
    adjustments, and its notes. ``imported`` is the system already imported (``import_system``),
    to avoid importing it again."""
    bench, notes = imported or import_system(design_dir, system)
    settings = settings_of(design_dir)  # adjustments, each with a reason
    widening = settings.get("paraxial_lens_diameter_mm")
    if widening:
        for change in widen_paraxial_lenses(bench, widening["value"]):
            notes.append(f"Adjusted: {change}: {widening['why']}")
    moved = settings.get("image_beyond_zemax_mm")
    if moved:
        notes.append(f"Compared: Zemax's rays carried on {moved['value']:g} mm: {moved['why']}")
    return bench, notes


def beam_angles_deg(folder: Path) -> tuple[np.ndarray, np.ndarray]:
    """Zemax's fields as it gives them (degrees or mm), and each one's beam angle (degrees).

    RayCrafter turns image heights into beam angles. Zemax's are the chief ray's direction in
    object space: Zemax gives it after the first surface, so where that surface is glass the
    refraction into it is undone (a plain sphere only; anything else is refused).
    """
    numbers = zemax.read_table(folder / "fields.csv")
    fields = zemax.field_values(numbers)
    if zemax.field_unit(numbers) == "deg":
        return fields, fields
    surfaces = zemax.read_table(folder / "surfaces.csv")
    first = min(row["surface"] for row in surfaces)
    chief = [
        next(r for r in surfaces if r["surface"] == first and r["field"] == row["field"])
        for row in numbers
    ]
    # Zemax's direction is after the first surface. Where that surface is glass
    # (US005899585_Example01P) the refraction into it is undone, for the angle in object space.
    system = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    index_of = {surface["surface"]: abs(surface["index"]) for surface in system["surfaces"]}
    front = next(surface for surface in system["surfaces"] if surface["surface"] == first)
    plain_sphere = front["type"] == "Standard" and not front.get("conic")
    if index_of[first] != index_of[first - 1] and not plain_sphere:
        raise NotImplementedError(
            f"the refraction at surface {first} ({front['type']}, conic {front.get('conic')}) "
            "cannot be undone for the field angles: only a plain sphere is"
        )
    after = np.array([[r["chief_L"], r["chief_M"], r["chief_N"]] for r in chief], dtype=float)
    normal = sphere_normals(
        [r["chief_X"] for r in chief],
        [r["chief_Y"] for r in chief],
        front["radius_mm"],
    )
    before = direction_before(after, normal, index_of[first] / index_of[first - 1])
    return fields, np.degrees(np.arctan2(before[:, 1], before[:, 2]))


def angle_of_field(
    folder: Path, bench: Bench | None = None, field_index: int = 0
) -> Callable[[np.ndarray], np.ndarray]:
    """What turns Zemax's field axis (degrees, or image heights in mm) into beam angles.

    A paraxial image height goes as the tangent of the angle, so the largest field fixes it. A
    real image height does not (distortion): it is the angle at which RayCrafter's chief ray of
    field ``field_index``, swung as its field sweeps swing it, lands on the height
    (``image_height_angles``), so ``bench`` is needed. The tangent rule put US005899585's 8.0 mm
    at 16.30 deg against 15.63, and compared its scans up to 0.7 deg apart.
    """
    fields, angles = beam_angles_deg(folder)
    if np.array_equal(fields, angles):
        return lambda x: np.asarray(x, dtype=float)
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    if description.get("field_type") == "RealImageHeight":
        if bench is None:
            raise ValueError("a real image height needs RayCrafter's chief ray for its angle")
        largest_deg = float(np.max(np.abs(angles)))
        return lambda x: chief_ray_angles_deg(bench, field_index, x, largest_deg)
    largest = int(np.argmax(np.abs(fields)))
    slope = math.tan(math.radians(angles[largest])) / fields[largest]
    return lambda x: np.degrees(np.arctan(slope * np.asarray(x, dtype=float)))


def nearest_row(wavelengths_nm: Any, wavelength_nm: float) -> int:
    """The row of RayCrafter's curves at this wavelength: it keeps wavelengths to 0.001 nm
    (587.562 for Zemax's 587.5618), so they are matched to within that."""
    distances_nm = np.abs(np.asarray(wavelengths_nm, dtype=float) - wavelength_nm)
    if distances_nm.min() > 1e-3:
        raise ValueError(f"RayCrafter has no curve at {wavelength_nm} nm")
    return int(np.argmin(distances_nm))


def field_index(
    bench: Bench, angle_deg: float, wavelength_nm: float, within_deg: float = 1e-6
) -> int:
    """The bench's field nearest this angle at this wavelength (an import makes one for each
    pair).

    A field in degrees must be RayCrafter's to ``within_deg`` (1e-6 deg). Fields given as image
    heights become angles that need not be Zemax's: 0.008 deg apart at 21.6 mm in
    US005899585_Example01P (raycrafter #204). That is no reason to stop, so they are taken
    ``within_deg`` = 0.1 deg; both angles are kept (``field_angle_deg``) and scored on the page.
    """
    candidates = [
        (abs(field.angle_deg - angle_deg), index)
        for index, field in enumerate(bench.fields)
        if abs(field.wavelength_nm - wavelength_nm) < 1e-3  # an import rounds them
    ]
    if not candidates or min(candidates)[0] > within_deg:
        raise ValueError(f"RayCrafter has no field at {angle_deg} deg and {wavelength_nm} nm")
    return min(candidates)[1]


def worst(ours: np.ndarray, theirs: np.ndarray) -> float:
    """Largest absolute difference; NaN where RayCrafter has no number and Zemax has one."""
    return worst_absolute(ours, theirs)


def compare_mtf(result: Any, theirs: dict) -> dict:
    """Worst difference of an MTF at the frequencies ``result`` has, as far as Zemax's curve goes
    (as ``from_raycrafter/compare_zemax.py`` does), or why there is none.

    They are Zemax's own (``mtf_at_zemax_frequencies``), or for several wavelengths RayCrafter's.
    RayCrafter's curve has some 101 points to its cutoff, which on a strongly aberrated system is
    several cycles/mm apart. Drawing a
    straight line between RayCrafter's points and reading it at Zemax's frequencies would score
    the line, not RayCrafter (0.23 on LSM54-850-in-system, where its own points agree to 0.006).
    """
    if not len(result.frequency):
        return {"none": result.unavailable_reason or "empty, with no reason given"}
    if is_geometric(result):  # never against Zemax's FFT or Huygens MTF (raycrafter #551, WP8)
        return instead_of_diffraction(result)
    differences = {}
    for name in ("tangential", "sagittal"):
        frequency, values = theirs[name.capitalize()]
        inside = result.frequency <= frequency[-1]
        zemax_there = np.interp(result.frequency[inside], frequency, values)
        differences[name] = worst(getattr(result, name)[inside], zemax_there)
    return differences


def chief_ray_comparison(
    summary: Any, indices: list[int], numbers: list[dict], rays: dict, unit: str
) -> dict:
    """The chief ray's height at the image, every field, RayCrafter's against Zemax's.

    A field where both programs block the chief ray (RayCrafter gives none, Zemax's chief ray
    is vignetted) is left out, and named in ``chief_ray_left_out_fields``. A field where only
    one blocks it is a failure: ``chief_ray_one_program_blocks_fields`` names them, and a
    missing RayCrafter height there makes the difference NaN.
    """
    ours = np.array([abs(summary.chief_ray_image_mm[index][1]) for index in indices], dtype=float)
    theirs = np.array([abs(row["chief_y_mm"]) for row in numbers], dtype=float)
    blocked = np.array([zemax_blocks_chief_ray(rays[row["field"]]) for row in numbers])
    ours_missing = np.isnan(ours)
    left_out = ours_missing & blocked
    kept = ~left_out
    fields = [row[f"field_y_{unit}"] for row in numbers]
    return {
        "chief_ray_height_worst_difference_mm": worst_absolute(ours[kept], theirs[kept]),
        "chief_ray_left_out_fields": [f for f, flag in zip(fields, left_out) if flag],
        "chief_ray_one_program_blocks_fields": [
            f for f, flag in zip(fields, ours_missing ^ blocked) if flag
        ],
    }


def zemax_f_number(description: dict, first_field: dict, raycrafter_f_number: float) -> dict:
    """The f-number to compare RayCrafter's with, and which of Zemax's two it is.

    Zemax's "Image Space F/#" comes from the paraxial entrance pupil. Where its ray aiming is
    real, the fields fill the stop, and RayCrafter's beam is the traced one; then Zemax's
    "Working F/#", from rays traced through the stop, is the like-for-like number. That needs the
    stop to be behind the first surface: with the stop at the front, real aiming changes nothing
    and RayCrafter's beam is the paraxial one. With aiming off or paraxial the image-space number
    is used. The same rule for every design (evaluation #74); both of Zemax's numbers are
    recorded.
    """
    image_space = first_field["image_space_f_number"]
    working = first_field.get("working_f_number")
    stop_surface = next(
        (each["surface"] for each in description.get("surfaces", []) if each.get("is_stop")), 1
    )
    fills_stop = str(description.get("ray_aiming", "")).lower() == "real" and stop_surface > 1
    use_working = fills_stop and working is not None
    return {
        "zemax": working if use_working else image_space,
        "zemax_basis": "working" if use_working else "image_space",
        "zemax_image_space": image_space,
        "zemax_working": working,
        "raycrafter": raycrafter_f_number,
    }


def compare_fields(bench: Bench, design_dir: Path, system: str | None = None) -> dict:
    """Every quantity Zemax was asked for, on a system with fields (default: ``system_of``)."""
    system = system or system_of(design_dir)
    folder = zemax.reference_folder(design_dir) / system
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    run = json.loads((zemax.reference_folder(design_dir) / "run.json").read_text(encoding="utf-8"))
    number_of = run["settings"]["sampling"].get("wavelength", 1)
    wavelengths_um = [w["wavelength"] for w in description["wavelengths_um"]]
    primary_nm = 1000 * wavelengths_um[number_of - 1]
    numbers = zemax.read_table(folder / "fields.csv")
    unit = zemax.field_unit(numbers)
    fields, angles = beam_angles_deg(folder)
    within_deg = 1e-6 if unit == "deg" else 0.1  # see field_index
    indices = [field_index(bench, angle, primary_nm, within_deg) for angle in angles]
    to_angle = angle_of_field(folder, bench, indices[0])
    summary = bench.summary()

    result: dict[str, Any] = {
        "system": system,
        "field_unit": unit,
        "field_angle_deg": {
            "zemax": np.asarray(angles, dtype=float).tolist(),
            "raycrafter": [bench.fields[index].angle_deg for index in indices],
        },
        "effective_focal_length_mm": {
            "zemax": numbers[0]["effective_focal_length_mm"],
            "raycrafter": summary.effective_focal_length_mm,
        },
        "f_number": zemax_f_number(description, numbers[0], summary.f_number),
        "fields": [],
    }
    # Why RayCrafter gives no wavefront at all, if it does not: Zemax gives one for every field.
    wavefront_asked = (folder / "rms_wavefront_vs_field.txt").exists()
    first_details = zemax.field_folder(design_dir, system, float(fields[0]), unit)
    zemax_has_wavefront = wavefront_asked or (first_details / "wavefront_map.txt").exists()
    refusal = bench.psf(indices[0]).unavailable_reason if zemax_has_wavefront else ""
    parallel = zemax_has_wavefront and leaves_parallel(bench, indices[0])
    if parallel:  # compared with Zemax's afocal run of the file, not with this one
        refusal = PARALLEL
        result["parallel_light"] = compare_parallel_light(
            bench, indices, [float(field) for field in fields], unit, design_dir
        ) + compare_other_configurations(
            single_file(design_dir, ".zmx"), [float(field) for field in fields], unit, design_dir
        )
    rms_given = (
        bool(refusal)
        and not parallel
        and rms_wavefront_is_given(bench, indices[0], design_dir, system)
    )
    if refusal and not rms_given and not parallel:
        result["wavefront_unavailable"] = refusal
    elif rms_given:
        # RayCrafter gives the RMS wavefront but no PSF or Strehl ratio (an output far from
        # focus, raycrafter #218), and Zemax made no Huygens PSF or Strehl ratio either: nothing
        # is missing but the PSF itself, which is recorded, and the RMS is compared field by field.
        result["psf_declined_rms_given"] = refusal

    scanned = (folder / "field_scan.csv").exists()
    if scanned:
        scan = zemax.read_table(folder / "field_scan.csv")
        largest = float(np.max(np.abs(angles)))
        # Finer where Zemax's equal steps are in image height, as these are then interpolated.
        points = FIELD_SCAN_POINTS if unit == "deg" else 10 * (FIELD_SCAN_POINTS - 1) + 1
        rms = bench.rms_vs_field(indices[0], max_angle_deg=largest, points=points)
        primary_row = nearest_row(rms.wavelengths_nm, primary_nm)
        scan_angles = to_angle(zemax.column(scan, f"field_y_{unit}"))

        def at_zemax_fields(curve: np.ndarray, own_angles: np.ndarray) -> list[float]:
            if unit == "deg":
                return np.asarray(curve).tolist()
            return np.interp(scan_angles, own_angles, curve).tolist()

        result["rms_spot_mm"] = {
            "field_deg": scan_angles.tolist(),
            "zemax": zemax.column(scan, "rms_spot_centroid_mm").tolist(),
            "raycrafter": at_zemax_fields(rms.rms_radius[primary_row], rms.angles_deg),
        }
    wavefront = None
    if wavefront_asked and scanned and not refusal:  # its curve is read from the field scan
        if unit == "deg":
            wavefront = bench.wavefront_vs_field(indices[0], max_angle_deg=largest, points=points)
        else:  # Zemax's own angles, asked for one by one (see wavefront_sweep)
            wavefront = wavefront_at_angles(bench, indices[0], [*scan_angles, *angles])
        wavefront_row = nearest_row(wavefront.wavelengths_nm, primary_nm)
        result["rms_wavefront_waves"] = {
            "zemax": zemax.column(scan, "rms_wavefront_centroid_waves").tolist(),
            "raycrafter": at_zemax_fields(wavefront.rms_waves[wavefront_row], wavefront.angles_deg),
        }
        strehl_path = folder / "strehl_vs_field_curves.csv"
        if strehl_path.exists():  # where the design asked Zemax for it
            strehl = zemax.curves(strehl_path)
            # Where RayCrafter only bounds the Strehl ratio (raycrafter #551), its 0 is not a
            # value: the bound is kept beside it, and the value left out.
            bounds = np.asarray(wavefront.strehl_bound, dtype=float)
            bounds = bounds[wavefront_row] if bounds.ndim == 2 and bounds.size else None
            values = np.asarray(wavefront.strehl[wavefront_row], dtype=float)
            if bounds is not None:
                values = np.where(np.isfinite(bounds), np.nan, values)
            result["strehl"] = {
                "zemax_from_rms_wavefront": next(iter(strehl.values()))[1].tolist(),
                "raycrafter": at_zemax_fields(values, wavefront.angles_deg),
            }
            if bounds is not None and np.isfinite(bounds).any():
                result["strehl"]["raycrafter_bound"] = at_zemax_fields(bounds, wavefront.angles_deg)
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")
    # RayCrafter's spots drawn with Zemax's rings, so that its rays pair with Zemax's one by one
    rings = run["settings"]["sampling"].get("ray_rings")
    spots = bench.spots(rings=rings) if rings else []
    collection_optic = collection.settings(design_dir) is not None
    stopped_at_deg = {
        float(row["field"]): abs(float(angle))
        for row, angle in zip(numbers, angles)
        if (rays[row["field"]]["vignetteCode"] != 0).any()
    }
    clear_fields = zemax_clear_fields(folder)
    clear_at_deg = [
        abs(float(angle))
        for row, angle in zip(numbers, angles)
        if row["field"] in clear_fields and not (rays[row["field"]]["vignetteCode"] != 0).any()
    ]
    extras = read_extra_fields(folder)
    if extras:
        # Zemax's extra detailed fields are detailed fields too: where its apertures stop rays
        # is known at each (raycrafter #176), so the cut of the scans is found at finer steps.
        extra_angles = to_angle([extra["field"] for extra in extras])
        result["extra_fields"] = extra_field_entries(bench, indices[0], extras, extra_angles, unit)
        for extra, angle in zip(extras, extra_angles):
            if stopped(extra["rays"]):
                stopped_at_deg[f"extra {extra['number']}"] = abs(float(angle))
    result.update(chief_ray_comparison(summary, indices, numbers, rays, unit))
    result["other_wavelengths"] = []
    for number, value in enumerate(wavelengths_um, start=1):
        path = folder / f"field_scan_wavelength_{number}.csv"
        if not path.exists() or number == number_of:
            continue
        theirs = zemax.read_table(path)
        entry = {
            "wavelength_um": value,
            "rms_spot_mm": {
                "zemax": zemax.column(theirs, "rms_spot_centroid_mm").tolist(),
                "raycrafter": at_zemax_fields(
                    rms.rms_radius[nearest_row(rms.wavelengths_nm, 1000 * value)], rms.angles_deg
                ),
            },
        }
        if wavefront is not None:
            entry["rms_wavefront_waves"] = {
                "zemax": zemax.column(theirs, "rms_wavefront_centroid_waves").tolist(),
                "raycrafter": at_zemax_fields(
                    wavefront.rms_waves[nearest_row(wavefront.wavelengths_nm, 1000 * value)],
                    wavefront.angles_deg,
                ),
            }
        rays_path = folder / f"rays_at_image_wavelength_{number}.csv"
        if spots and rays_path.exists():
            entry["rays_by_ray"] = other_wavelength_rays(
                bench,
                spots,
                rays_path,
                description,
                numbers,
                angles,
                1000 * value,
                (unit, within_deg, rings),
            )
        result["other_wavelengths"].append(entry)
    first_stopped_deg = None
    if scanned:
        first_stopped_deg = first_angle_with_stopped_rays(
            stopped_at_deg, bench, indices[0], largest, points, clear_at_deg
        )
    if first_stopped_deg is not None:
        for scan_result in [result, *result["other_wavelengths"]]:
            for key in ("rms_spot_mm", "rms_wavefront_waves"):
                if key in scan_result:
                    leave_out_stopped(scan_result[key], scan_angles, first_stopped_deg)
        result["first_angle_with_stopped_rays_deg"] = first_stopped_deg
        result["first_angle_with_stopped_rays_found_by"] = first_stopped_deg_found_by(
            stopped_at_deg, first_stopped_deg
        )

    if (folder / "field_curvature_distortion_f_tan_curves.csv").exists():
        f_tan = zemax.curves(folder / "field_curvature_distortion_f_tan_curves.csv")
        f_theta = zemax.curves(folder / "field_curvature_distortion_f_theta_curves.csv")
        distortion = bench.distortion(indices[0])
        curvature = bench.field_curvature(indices[0])
        inside = curvature.angles <= largest

        in_degrees = zemax.axis_in_degrees(folder / "field_curvature_distortion_f_tan_curves.csv")

        def zemax_at(angles_deg: np.ndarray, curve: tuple) -> np.ndarray:
            axis_deg = curve[0] if in_degrees else to_angle(curve[0])
            return np.interp(angles_deg, axis_deg, curve[1])

        sign = field_curvature_sign(description)

        def curvature_difference(shift: np.ndarray, name: str) -> dict:
            ours = sign * shift[inside]
            theirs = zemax_at(curvature.angles[inside], f_tan[name])
            return {
                "worst_difference_mm": worst(ours, theirs),
                "worst_difference_from_axis_mm": worst(ours - ours[0], theirs - theirs[0]),
            }

        result["distortion_worst_difference_percent"] = {
            "f_tan": worst(
                distortion.f_tan_percent, zemax_at(distortion.angles_deg, f_tan["Distortion"])
            ),
            "f_theta": worst(
                distortion.f_theta_percent, zemax_at(distortion.angles_deg, f_theta["Distortion"])
            ),
        }
        result["grid_distortion_largest_percent"] = {
            "zemax": largest_size(zemax.grid_distortion_percent(folder / "grid_distortion.txt")),
            "raycrafter": abs(distortion.max_distortion_percent),
        }
        if curvature.unavailable_reason:
            result["field_curvature_unavailable"] = curvature.unavailable_reason
        else:
            result["field_curvature"] = {
                "tangential": curvature_difference(curvature.tangential_shift, "Tan Shift"),
                "sagittal": curvature_difference(curvature.sagittal_shift, "Sag Shift"),
            }
    if (folder / "relative_illumination_curves.csv").exists():
        result["vignetting"] = compare_vignetting(bench, indices[0], folder, largest)

    beyond_mm = settings_of(design_dir).get("image_beyond_zemax_mm", {}).get("value")
    for index, number, field in zip(indices, numbers, fields):
        details = zemax.field_folder(design_dir, system, float(field), unit)
        entry: dict[str, Any] = {f"field_{unit}": float(field)}
        if float(number["field"]) in stopped_at_deg:
            entry["with_apertures"] = spot_and_wavefront_with_apertures(
                bench, index, details, rays[number["field"]]
            )
        if spots:
            entry["rays_by_ray"] = rays_one_by_one(
                spots[index], rays[number["field"]], description, rings
            ) | {"field": float(field)}
            if collection_optic:  # its footprint on the detector (evaluation #225, WP3d)
                entry["detector_footprint"] = collection.detector_entry(
                    float(field),
                    collection.footprint_size(*drawn_rays(spots[index])[:, :2].T),
                    collection.footprint_size(
                        *zemax_rays_at_image(rays[number["field"]], description)[
                            through(rays[number["field"]]), :2
                        ].T
                    ),
                    "raycrafter",
                )
        if "with_apertures" not in entry:  # Zemax's operand counts the rays that apertures stop
            focus = through_focus_of_field(bench, index, number["field"], folder, description)
            if focus is not None:
                entry["through_focus"] = focus
        fan = bench.ray_fan(index)
        if beyond_mm:
            pupil, theirs_mm = carried_fan(rays[number["field"]], float(field), beyond_mm)
            theirs_um = 1000 * theirs_mm
        else:
            fans = zemax.curves(details / "ray_fan_curves.csv")
            pupil, theirs_um = next(c for n, c in fans.items() if n.startswith("Tangential"))
        ours_mm, theirs_mm = paired_fans(
            bench, index, fan, pupil, theirs_um, carried=bool(beyond_mm)
        )
        # Rays the apertures stop have no error in RayCrafter's fan; they are left out here,
        # and counted, with Zemax's, as rays in one program only.
        entry["ray_fan_worst_difference_mm"] = worst_absolute(ours_mm, theirs_mm, skip_missing=True)
        entry["ray_fan_one_program_percent"] = one_program_percent(
            fan.pupil, fan.tangential_error, pupil, theirs_um
        )
        ours_mtf = bench.mtf(index)
        # RayCrafter's MTF at the frequencies Zemax printed (raycrafter #440); that of all the
        # wavelengths is the same where there is one, and else only at RayCrafter's own.
        single = one_wavelength(bench)
        at_zemax = at_zemax_frequencies(bench, index, ours_mtf)
        if (details / "fft_mtf_curves.csv").exists():
            # How uneven Zemax's own pupil mapping is, which its FFT MTF assumes is linear (#86).
            entry["pupil_mapping_residual"] = zemax.pupil_mapping_residual(rays[number["field"]])
            entry["pupil_density_spread"] = zemax.pupil_density_spread(rays[number["field"]])
            # Zemax's printed table where it is its plotted series, only finer (#263, #275)
            theirs, entry["mtf_zemax_curve"] = zemax.mtf_to_compare(details, "fft")
            at_fft = at_zemax(theirs)
            entry["mtf_worst_difference"] = compare_mtf(at_fft, theirs)
            if len(wavelengths_um) == 1:  # Zemax's MTF is of one wavelength
                entry["all_wavelengths_mtf_worst_difference"] = compare_mtf(
                    at_fft if single else bench.polychromatic_mtf(index), theirs
                )
            if (details / "huygens_mtf_curves.csv").exists() and not is_geometric(ours_mtf):
                # Zemax's Huygens MTF follows the rays' directions, not a linear mapping (#86).
                huygens, entry["huygens_mtf_zemax_curve"] = zemax.mtf_to_compare(details, "huygens")
                at_huygens = at_zemax(huygens)
                entry["huygens_mtf_worst_difference"] = compare_mtf(at_huygens, huygens)
                entry["zemax_fft_vs_huygens_mtf"] = zemax.fft_huygens_difference(theirs, huygens)
                entry["huygens_mtf_outside_zemax_range"] = zemax.outside_zemax_range(
                    at_fft, theirs, huygens
                )
                # Both Zemax numbers and RayCrafter's where they differ most, for the notes.
                entry["zemax_two_methods_mtf"] = mtf_two_methods(at_fft, theirs, huygens)
                reason = huygens_mtf_untrusted_reason(
                    run["settings"]["sampling"],
                    int(number["field"]),
                    rays[number["field"]],
                )
                if reason:
                    entry["huygens_mtf_untrusted"] = reason
                if len(wavelengths_um) == 1:
                    entry["huygens_all_wavelengths_mtf_worst_difference"] = compare_mtf(
                        at_huygens if single else bench.polychromatic_mtf(index), huygens
                    )
            else:
                huygens = None
            # Against the exact MTF of Zemax's own rays, where it can be trusted (#265)
            if "tangential" in entry["mtf_worst_difference"]:
                entry["exact_mtf_worst_difference"] = against_exact(
                    carried_on(ours_mtf, at_fft), details, theirs, huygens
                )
            if single and "tangential" in entry.get("all_wavelengths_mtf_worst_difference", {}):
                entry["exact_all_wavelengths_mtf_worst_difference"] = against_exact(
                    carried_on(bench.polychromatic_mtf(index), at_fft), details, theirs, huygens
                )
        # RayCrafter's geometric MTF only against Zemax's Geometric MTF (raycrafter #551, WP8).
        geometric = geometric_mtf_entry(
            bench, index, details, run["settings"], is_geometric(ours_mtf)
        )
        if geometric:
            entry["geometric_mtf_worst_difference"] = geometric
        if rms_given:
            against_map = rms_wavefront_against_map(
                bench, index, details / "wavefront_map_grid.csv"
            )
            if against_map:
                entry["rms_wavefront_map_waves"] = against_map
        if (details / "huygens_psf.txt").exists() and not refusal:
            # RayCrafter's PSF on Zemax's pixel grid, as Zemax reads its Strehl ratio (#84).
            entry["strehl"] = strehl_on_zemax_grid(
                bench, index, details, number["exit_pupil_position_mm"]
            )
        result["fields"].append(entry)
    if collection_optic:  # its footprints on the surfaces that matter (evaluation #225, WP3d)
        result["surface_footprints"] = collection.raycrafter_surface_footprints(
            bench,
            design_dir,
            system,
            {row["field"]: index for row, index in zip(numbers, indices)},
        )
    return result


def other_wavelength_rays(
    bench: Bench,
    spots: list,
    path: Path,
    description: dict,
    numbers: list[dict],
    angles: np.ndarray,
    wavelength_nm: float,
    pattern: tuple[str, float, int],
) -> list[dict]:
    """RayCrafter's rays against Zemax's, ray by ray, at each field of another wavelength.

    ``path`` is Zemax's ``rays_at_image_wavelength_N.csv``. Only the fields RayCrafter has at
    this wavelength are compared (a bench built from parts has the other wavelengths on axis
    only); ``pattern`` is the field unit, how near an angle must be (``field_index``) and the
    hexapolar rings. Each entry is ``rays_one_by_one`` with its ``field`` (Zemax's unit).
    """
    unit, within_deg, rings = pattern
    traced = zemax.rays_by(path, "field")
    found = []
    for number, angle in zip(numbers, angles):
        if number["field"] not in traced:
            continue
        try:
            index = field_index(bench, angle, wavelength_nm, within_deg)
        except ValueError:  # RayCrafter has no beam at this field and wavelength
            continue
        found.append(
            rays_one_by_one(spots[index], traced[number["field"]], description, rings)
            | {"field": number[f"field_y_{unit}"]}
        )
    return found


def rms_wavefront_is_given(bench: Bench, index: int, design_dir: Path, system: str) -> bool:
    """Whether RayCrafter gives a finite RMS wavefront where it declines the PSF, and Zemax made
    no Huygens PSF or Strehl ratio to hold that against.

    Then the PSF refusal does not mean "no wavefront": the RMS is compared with Zemax's
    Wavefront Map instead (``rms_wavefront_against_map``). Where Zemax did make a Huygens PSF or
    a Strehl-against-field curve, RayCrafter's refusal is a Fail row as before.
    """
    folder = zemax.reference_folder(design_dir) / system
    zemax_made_psf = (folder / "strehl_vs_field_curves.csv").exists() or any(
        folder.glob("field_*/huygens_psf.txt")
    )
    rms = bench.psf(index).rms_wavefront_waves
    return not zemax_made_psf and rms is not None and math.isfinite(float(rms))


def rms_wavefront_against_map(bench: Bench, index: int, map_path: Path) -> dict:
    """RMS wavefront (waves) of Zemax's Wavefront Map and of RayCrafter's own wavefront map at
    one field, both with the same fit: piston and tilt over the pupil, over the rays that get
    through (raycrafter #243, Rob's decision of 2026-12-04).

    ``raycrafter_reported`` is RayCrafter's own RMS wavefront (its convention, for information).
    Empty where Zemax made no map or none of its rays get through.
    """
    if not map_path.exists() or not zemax.wavefront_map_has_light(map_path):
        return {}
    reported = bench.psf(index).rms_wavefront_waves
    found = {
        "zemax": zemax.wavefront_map_rms_waves(map_path),
        "raycrafter": raycrafter_map_rms_waves(bench, index),
        "raycrafter_reported": math.nan if reported is None else float(reported),
    }
    # Where Zemax's 64 x 64 map steps by about a wave or more between nodes its own RMS is
    # aliased, so RayCrafter is also compared with it node by node (``wavefront_map_nodes``).
    if map_is_too_coarse(zemax.grid(map_path)):
        found["node_by_node"] = node_comparison(bench, index, map_path)
    return found


def extra_field_entries(
    bench: Bench, index: int, extras: list[dict], angles_deg: np.ndarray, unit: str
) -> list[dict]:
    """Zemax's extra detailed fields, each with its angle, the rays its apertures stop, and the
    light RayCrafter's vignetting analysis transmits at that angle (the share of Zemax's hexapolar
    rays that get through is known to within the gap between two rings, ``pupil_share``).

    RayCrafter's rays are also traced at Zemax's own pupil points at that angle
    (``stopped_at_pupil_points``): the rays one program stops and the other lets through are
    then of the very same rays, which says where each begins to stop rays more finely than the
    two programs' different pupil samplings can."""
    entries = []
    for extra, angle in zip(extras, angles_deg):
        rays = extra["rays"]
        kept = rays["vignetteCode"] == 0
        share = pupil_share(rays["px"], rays["py"], kept)
        swung = bench.vignetting(index, max_angle_deg=max(abs(float(angle)), 1e-6), points=2)
        ours_stopped = stopped_at_pupil_points(bench, index, float(angle), rays["px"], rays["py"])
        entries.append(
            {
                "extra_field": extra["number"],
                f"field_{unit}": extra["field"],
                "angle_deg": float(angle),
                "zemax_rays_stopped": stopped(rays),
                "zemax_rays_traced": len(rays["px"]),
                "zemax_share": {"estimate": share.estimate, "low": share.low, "high": share.high},
                "raycrafter_vignetting_share": float(swung.transmitted[-1]),
                "raycrafter_rays_stopped_at_zemax_points": int(ours_stopped.sum()),
                "rays_stopped_in_one_program_only": int((ours_stopped == kept).sum()),
            }
        )
    return entries


def zemax_clear_fields(folder: Path) -> set:
    """Zemax's detailed fields (numbers as in ``fields.csv``) where none of its traced rays is
    stopped, the image surface's aperture included (``surfaces.csv``, last surface: its
    ``vignetted`` counts rays that ``rays_at_image.csv`` shows as through, see
    ``compare_vignetting``). Empty where ``surfaces.csv`` was not made."""
    path = folder / "surfaces.csv"
    if not path.exists():
        return set()
    surfaces = zemax.read_table(path)
    last_surface = max(row["surface"] for row in surfaces)
    return {
        row["field"]
        for row in surfaces
        if row["surface"] == last_surface and int(row["vignetted"]) == 0
    }


def first_angle_with_stopped_rays(
    stopped_at_deg: dict[float, float],
    bench: Bench,
    index: int,
    largest_deg: float,
    points: int,
    clear_at_deg: Sequence[float] = (),
) -> float | None:
    """The smallest angle (deg) at which either program stops rays; None if neither does.

    Zemax's RMS operands count the rays its apertures stop (evaluation #72), so a scan is only
    like for like below that angle. Zemax's own rays are listed at its detailed fields only
    (``stopped_at_deg``), which can lie well beyond the angle where vignetting starts
    (US005899585: 28.5 deg against about 18 to 20 deg, where the scan's spot was 47.5 % off).
    RayCrafter's vignetting analysis of the same apertures is therefore also used, on the scan's
    own grid: the first angle where it transmits less than all the light launched. But not up to
    a detailed field where Zemax's rays all get through (``clear_at_deg``, below its first
    stopped one; ``zemax_clear_fields``): there Zemax's operand counts no stopped ray, and a scan
    cut by RayCrafter's stops alone would hide that RayCrafter stops light Zemax does not
    (blackbox/Cousa, whose stop is Zemax's pupil while RayCrafter's beam is as wide across its
    own direction).
    """
    candidates = list(stopped_at_deg.values())
    zemax_first_deg = min(candidates, default=math.inf)
    clear_up_to_deg = max((a for a in clear_at_deg if a < zemax_first_deg), default=-math.inf)
    swept = bench.vignetting(index, max_angle_deg=largest_deg, points=points)
    transmitted = np.asarray(swept.transmitted, dtype=float)
    angles_deg = np.asarray(swept.angles_deg, dtype=float)
    beyond_clear = np.abs(angles_deg) > clear_up_to_deg + 1e-9
    clipped = np.flatnonzero((transmitted < 1 - 1e-6) & beyond_clear)
    if clipped.size:
        candidates.append(float(angles_deg[clipped[0]]))
    return min(candidates) if candidates else None


def first_stopped_deg_found_by(stopped_at_deg: dict[float, float], first_deg: float) -> str:
    """Which program's rays set ``first_angle_with_stopped_rays_deg``: Zemax's own rays at a
    detailed field, or RayCrafter's vignetting analysis (the smaller angle)."""
    zemax_first = min(stopped_at_deg.values()) if stopped_at_deg else math.inf
    return "zemax" if math.isclose(zemax_first, first_deg) else "raycrafter"


def leave_out_stopped(scan: dict, scan_angles: np.ndarray, first_stopped_deg: float) -> None:
    """Take Zemax's scan values out (NaN) from the first field where its apertures stop rays.

    Zemax's RMS operands count the stopped rays as well (evaluation #72), so beyond that field
    they are not the light RayCrafter counts. The operand's own numbers are kept, as
    ``zemax_operand_counts_stopped_rays``, and the page shows them. The fields themselves are
    compared with Zemax's Spot Diagram and Wavefront Map (``spot_and_wavefront_with_apertures``).
    """
    scan["zemax_operand_counts_stopped_rays"] = list(scan["zemax"])
    beyond = np.abs(scan_angles) >= first_stopped_deg - 1e-9
    scan["zemax"] = [math.nan if cut else value for value, cut in zip(scan["zemax"], beyond)]


def spot_and_wavefront_with_apertures(
    bench: Bench, index: int, details: Path, traced: dict[str, np.ndarray]
) -> dict:
    """RMS spot and RMS wavefront at a field where Zemax's apertures stop rays.

    Both count only the light that gets through, as RayCrafter does. The spot is compared with
    Zemax's own rays that get through (``rays_at_image.csv``), which RayCrafter's rays are
    launched at the pupil points of (raycrafter #231), not with Zemax's Spot Diagram: that one is
    cut by the image surface's opening by a rule we cannot reproduce, and its operand is not.
    The Spot Diagram's RMS is kept beside, as ``zemax_spot_diagram_mm``. The wavefront is
    compared with Zemax's Wavefront Map (``wavefront_map_grid.csv``). Where Zemax made none, the
    name of the missing file is listed in ``zemax_missing`` and that quantity is left out; a field
    where Zemax's rays are all stopped has ``no_light_in_zemax``.
    """
    spot_path, map_path = details / "spot.txt", details / "wavefront_map_grid.csv"
    found: dict[str, Any] = {"zemax_missing": []}
    kept = through(traced)
    if kept.any():
        at_points = rms_spot_at_pupil_points(
            bench,
            index,
            traced["px"],
            traced["py"],
            hexapolar_weights(traced["px"], traced["py"]),
            kept,
        )
        found["rms_spot_mm"] = {
            "zemax": area_weighted_rms(traced, kept),
            "raycrafter": at_points["rms_mm"] if at_points["rms_mm"] is not None else math.nan,
            "points_through_in_one_program_only": at_points["disagree"],
            "raycrafter_spot_diagram": float(bench.spots()[index].rms_radius),
        }
        if spot_path.exists():
            found["zemax_spot_diagram_mm"] = zemax.spot_rms_mm(spot_path)
    else:
        found["no_light_in_zemax"] = True
    if map_path.exists() and not zemax.wavefront_map_has_light(map_path):
        found["no_light_in_zemax"] = True
    elif map_path.exists():
        found["rms_wavefront_waves"] = rms_wavefront_against_map(bench, index, map_path)
    else:
        found["zemax_missing"].append("wavefront_map_grid.csv")
    return found


def carried_fan(
    rays: dict[str, np.ndarray], field: float, beyond_mm: float
) -> tuple[np.ndarray, np.ndarray]:
    """Zemax's ray fan (mm) carried straight on through air to an image ``beyond_mm`` further.

    On the axis only: the rays Zemax traced along x then give the fan in any direction, with
    the slopes that carry them on.
    """
    if field != 0:
        raise NotImplementedError("a moved image can only be compared on the axis")
    along_x = (np.abs(rays["py"]) < 1e-12) & (np.abs(rays["px"]) > 0)
    position = rays["X"][along_x] + beyond_mm * rays["L"][along_x] / rays["N"][along_x]
    pupil = rays["px"][along_x]
    order = np.argsort(pupil)
    return pupil[order], position[order]


def paired_fans(
    bench: Bench, index: int, fan: Any, pupil: np.ndarray, error_um: np.ndarray, carried: bool
) -> tuple[np.ndarray, np.ndarray]:
    """Both tangential ray fans (mm) at the same pupil points: Zemax's own.

    RayCrafter's rays are traced at the pupil points of Zemax's fan (``ray_fan_at_pupil_points``),
    so every point is of the same ray in both programs and nothing is interpolated (evaluation
    #111: interpolating a vignetted fan gave 0.16 um where the same rays agree to 0.0002 um).
    Points where Zemax left the error blank (a stopped ray) are dropped.

    Interpolation (``shared_pupil_fan``) remains in two places where the rays cannot be traced at
    Zemax's points: a fan carried on to a moved image (``carried``), whose points are those of
    rays Zemax traced along x to another image, and a field whose vignetting factors turn the fan
    out of the pupil's y direction.
    """
    if not carried:
        try:
            ours_mm = ray_fan_at_pupil_points(bench, index, pupil)
        except ValueError:
            pass
        else:
            traced = np.isfinite(np.asarray(error_um, dtype=float))
            return ours_mm[traced], np.asarray(error_um, dtype=float)[traced] / 1000
    return shared_pupil_fan(fan.pupil, fan.tangential_error, pupil, error_um)


def shared_pupil_fan(
    our_pupil: np.ndarray, our_error_mm: np.ndarray, pupil: np.ndarray, error_um: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Both ray fans (mm), paired at RayCrafter's pupil points where Zemax has a ray.

    Where most of RayCrafter's points are also Zemax's, only those shared points are compared:
    interpolating between Zemax's points adds a few nm of its own on a curved fan, more than
    the tolerance for the same rays. Otherwise (a vignetted fan, which Zemax samples only over
    its open part, at points of its own: US08964096-2 at 16 deg) Zemax's fan is interpolated at
    RayCrafter's points where it has rays on both sides (``zemax_covers``). Points where only
    one program has a ray are counted apart, by ``one_program_percent``.
    """
    our_pupil, pupil = np.asarray(our_pupil, dtype=float), np.asarray(pupil, dtype=float)
    our_error_mm = np.asarray(our_error_mm, dtype=float)
    error_um = np.asarray(error_um, dtype=float)
    traced = np.isfinite(error_um)  # Zemax leaves the error blank where a ray is stopped
    pupil, error_um = pupil[traced], error_um[traced]
    if pupil.size == 0:  # no ray through in Zemax (twinkle_collection at 12 deg): nothing paired
        return np.array([]), np.array([])
    distance = np.abs(np.subtract.outer(our_pupil, pupil))
    nearest = np.argmin(distance, axis=1)
    shared = distance[np.arange(len(nearest)), nearest] < 1e-9
    if shared.sum() * 2 > len(our_pupil):
        return our_error_mm[shared], error_um[nearest[shared]] / 1000
    covered = zemax_covers(our_pupil, pupil)
    if not covered.any():
        raise ValueError("RayCrafter's and Zemax's ray fans cover no common part of the pupil")
    order = np.argsort(pupil)
    theirs_um = np.interp(our_pupil[covered], pupil[order], error_um[order])
    return our_error_mm[covered], theirs_um / 1000


def zemax_covers(our_pupil: np.ndarray, pupil: np.ndarray) -> np.ndarray:
    """Whether Zemax's fan has rays at each of RayCrafter's pupil points: inside its range, and
    not inside a gap between its points wider than 2.5 of its usual step (a vignetted part;
    one missing point, such as the centre of a fan carried on from rays along x, is not)."""
    our_pupil, ordered = np.asarray(our_pupil, dtype=float), np.sort(np.asarray(pupil, float))
    if ordered.size < 2:
        return (
            np.isclose(our_pupil, ordered[0]) if ordered.size else np.zeros(our_pupil.shape, bool)
        )
    widest_step = 2.5 * np.median(np.diff(ordered))
    after = np.clip(np.searchsorted(ordered, our_pupil), 1, ordered.size - 1)
    gap = ordered[after] - ordered[after - 1]
    inside = (our_pupil >= ordered[0] - 1e-9) & (our_pupil <= ordered[-1] + 1e-9)
    return inside & (gap <= widest_step + 1e-12)


def zemax_decides(our_pupil: np.ndarray, pupil: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Where Zemax's tangential fan is open and where it is blocked, at RayCrafter's points.

    Zemax draws a tangential fan point only if the rays at that point and at the one a step
    lower in the pupil both get through (raycrafter #258, verified on 11 fans of
    twinkle_collection and US005899585_Example01P). Its window therefore loses the first open
    point at the low end and keeps the last at the high end. For first and last drawn points
    ``f`` and ``l`` and step ``s``, the true window starts in ``(f - 2 s, f - s]`` and ends in
    ``[l, l + s)``: Zemax's rays at ``f - 2 s`` and ``l + s`` are stopped, or it would have
    drawn ``f - s`` and ``l + s``. So a point ``p`` is open if ``f - s <= p <= l``, blocked if
    ``p <= f - 2 s`` or ``p >= l + s``, and undecided strictly between. Gaps inside the window
    are decided as in ``zemax_covers``. The lowest point of the pupil, which has none below
    it, Zemax draws if its ray gets through (every unvignetted fan starts at -1).

    Returns
    -------
    zemax_open, zemax_blocked : numpy.ndarray of bool
        Both False where undecided.
    """
    our_pupil, ordered = np.asarray(our_pupil, dtype=float), np.sort(np.asarray(pupil, float))
    covered = zemax_covers(our_pupil, ordered)
    if ordered.size < 2:  # no step to measure: no allowance at the edges
        return covered, ~covered
    step = np.median(np.diff(ordered))
    first, last, tol = ordered[0], ordered[-1], 1e-9
    zemax_open = covered | ((our_pupil >= first - step - tol) & (our_pupil < first - tol))
    undecided = ((our_pupil > first - 2 * step + tol) & (our_pupil < first - step - tol)) | (
        (our_pupil > last + tol) & (our_pupil < last + step - tol)
    )
    return zemax_open, ~zemax_open & ~undecided


def one_program_percent(
    our_pupil: np.ndarray, our_error_mm: np.ndarray, pupil: np.ndarray, error_um: np.ndarray
) -> float:
    """Of RayCrafter's fan points, the share (%) where only one program has a ray: RayCrafter
    passes light where Zemax's fan has none, or the reverse. A vignetted fan that differs is a
    real difference, which the paired errors alone would not show.

    Points within one step of the end of Zemax's window are undecided and not counted (see
    ``zemax_decides``). That rule is of the tangential fan, the only one compared here; no
    vignetted sagittal fan exists among the references to show that Zemax's sagittal fan does
    the same, so it is not assumed.
    """
    ours_has = np.isfinite(np.asarray(our_error_mm, dtype=float))
    traced = np.isfinite(np.asarray(error_um, dtype=float))  # blank where Zemax stops a ray
    zemax_open, zemax_blocked = zemax_decides(our_pupil, np.asarray(pupil, dtype=float)[traced])
    one_only = (ours_has & zemax_blocked) | (~ours_has & zemax_open)
    return float(100 * np.mean(one_only))


def compare_vignetting(bench: Bench, index: int, folder: Path, largest: float) -> dict:
    """RayCrafter's share of light through, and relative illumination, with Zemax's.

    Zemax's share is of its own hexapolar rays that get through to the last surface, with the
    range its rings allow (``pupil_share``), the image surface's aperture counted (it is in
    ``surfaces.csv`` but not in ``rays_at_image.csv``, see ``through_image_aperture``). RayCrafter's
    is its vignetting analysis at each of Zemax's angles (not read off its curve, which falls
    from 98 % to 0 over 3 degrees at twinkle_collection: 20 % out where interpolated).
    """
    result = bench.vignetting(index, max_angle_deg=largest, points=FIELD_SCAN_POINTS)
    surfaces = zemax.read_table(folder / "surfaces.csv")
    last_surface = max(row["surface"] for row in surfaces)
    fields = {row["field"]: row["field_y_deg"] for row in zemax.read_table(folder / "fields.csv")}
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")
    curve = next(iter(zemax.curves(folder / "relative_illumination_curves.csv").values()))
    shares: dict[str, dict[str, float | None]] = {}
    before_image_aperture: dict[str, dict[str, float | None]] = {}
    ours: dict[str, float] = {}
    for row in surfaces:
        angle_deg = fields[row["field"]]
        if row["surface"] != last_surface or angle_deg < 0:
            continue
        field_rays = rays[row["field"]]
        # ``surfaces.csv`` counts only the rays whose trace did not fail; the image surface's
        # aperture is found from the difference of the counts, so the rays must be the same.
        if field_rays["px"].size != int(row["rays"]):
            raise ValueError(
                f"field {row['field']}: {field_rays['px'].size} rays in rays_at_image.csv, "
                f"{int(row['rays'])} traced in surfaces.csv; they must be the same rays"
            )
        through = field_rays["vignetteCode"] == 0
        counted = int(row["rays"] - row["vignetted"])
        with_aperture, aperture_radius_mm = through_image_aperture(field_rays, through, counted)
        key = str(angle_deg)
        shares[key] = {
            **pupil_share_dict(field_rays, with_aperture),
            "rays_through": counted,
            "rays_traced": int(row["rays"]),
            "image_aperture_radius_mm": aperture_radius_mm,
        }
        before_image_aperture[key] = pupil_share_dict(field_rays, through)
        swung = bench.vignetting(index, max_angle_deg=max(angle_deg, 1e-6), points=2)
        ours[key] = float(swung.transmitted[-1])
    return {
        "angles_deg": result.angles_deg.tolist(),
        "transmitted": np.asarray(result.transmitted).tolist(),
        "relative_illumination": np.asarray(result.relative_illumination).tolist(),
        "blockers": [blocker.name for blocker in result.blockers],
        "zemax_share_through": shares,
        "zemax_share_before_image_aperture": before_image_aperture,
        "raycrafter_share_at_zemax_angles": ours,
        "zemax_relative_illumination": {"field_deg": curve[0].tolist(), "value": curve[1].tolist()},
    }


def through_image_aperture(
    rays: dict[str, np.ndarray], through: np.ndarray, counted: int
) -> tuple[np.ndarray, float | None]:
    """Which of Zemax's rays get through its last surface, its own aperture included.

    ``rays_at_image.csv`` flags the rays an aperture before the image surface stops, but not
    the image surface's own (twinkle_collection: a 2.5 mm radius, 97 rays at -10 deg), which
    ``surfaces.csv`` counts. ``counted`` is the number of rays through in ``surfaces.csv``. If
    fewer of the rays that ``through`` flags get through than ``counted``, the image surface's
    round aperture, about the axis, stopped the rest: those farthest from the axis.

    Returns the rays through, and the aperture's radius (mm: midway between the last ray
    through and the first stopped), None where the counts agree.
    """
    surplus = int(through.sum()) - counted
    if surplus <= 0:
        return through, None
    if counted == 0:  # every ray stopped there: no radius between two rays to give
        return np.zeros(through.size, dtype=bool), None
    radius_mm = np.hypot(rays["X"], rays["Y"])
    order = np.argsort(np.where(through, radius_mm, np.inf))  # the rays through, nearest first
    kept = np.zeros(through.size, dtype=bool)
    kept[order[:counted]] = True
    last_kept, first_stopped = radius_mm[order[counted - 1]], radius_mm[order[counted]]
    return kept, float((last_kept + first_stopped) / 2)


def pupil_share_dict(rays: dict[str, np.ndarray], through: np.ndarray) -> dict[str, float | None]:
    """The share of the pupil that gets through, as ``pupil_share`` finds it from one field's
    rays: ``estimate``, ``low`` and ``high``."""
    found = pupil_share(rays["px"], rays["py"], through)
    return {"estimate": found.estimate, "low": found.low, "high": found.high}


def galvo_angle_row(
    bench: Bench,
    summary: Any,
    index: int,
    angle: float,
    theirs: dict,
    zemax_blocks_chief_ray: bool = False,
) -> dict:
    """RayCrafter's beam ``index`` beside Zemax's numbers (``theirs``) at galvo ``angle``.

    ``summary`` is ``bench.summary()``, computed once by the caller for every angle.
    """
    chief_x_mm, chief_y_mm = summary.chief_ray_image_mm[index]
    return {
        "galvo_angle_deg": angle,
        "zemax_blocks_chief_ray": zemax_blocks_chief_ray,
        "chief_distance_from_axis_mm": {
            "zemax": math.hypot(theirs["chief_x_mm"], theirs["chief_y_mm"]),
            "raycrafter": math.hypot(chief_x_mm, chief_y_mm),
        },
        "chief_position_mm": {
            "zemax": [theirs["chief_x_mm"], theirs["chief_y_mm"]],
            "raycrafter": [float(chief_x_mm), float(chief_y_mm)],
        },
        "rms_spot_mm": {
            "zemax": theirs["rms_spot_centroid_mm"],
            "raycrafter": summary.rms_spot_radius_um[index] / 1000,
        },
        "rms_wavefront_waves": {
            "zemax": theirs["rms_wavefront_centroid_waves"],
            "raycrafter": float(bench.psf(index).rms_wavefront_waves),
        },
    }


def scan_sides_disagree(ours_mm: np.ndarray, theirs_mm: np.ndarray) -> bool:
    """Whether paired chief rays reach opposite sides of the axis along the scan.

    The scan direction is the image coordinate (x or y) that Zemax's chief rays spread over
    most. Points within 1 µm of the axis on that coordinate are not counted.
    """
    along = int(np.argmax(np.ptp(theirs_mm, axis=0)))
    ours, theirs = ours_mm[:, along], theirs_mm[:, along]
    counted = (np.abs(ours) > 1e-3) & (np.abs(theirs) > 1e-3)
    return bool(np.any(np.sign(ours[counted]) != np.sign(theirs[counted])))


def compare_authored_galvo(bench: Bench, design_dir: Path) -> dict:
    """The galvo scan as authored: each beam RayCrafter's import made of a galvo angle beside
    Zemax's configuration at that angle, on the file's own (curved) image.

    RayCrafter records no galvo angle for its beams. Its import makes one per angle of the
    file's configurations, and as the galvo turns the beam turns the same way, so the beams in
    order of their angle are paired with the galvo angles in order. The pairing is never turned
    round to fit: if a paired beam reaches the other side of the axis from Zemax's at any angle
    (a galvo turned the wrong way, say), the scan is not compared and that is the failure.
    """
    folder = zemax.reference_folder(design_dir) / AUTHORED_GALVO_SYSTEM
    seen: dict[float, dict] = {}
    for row in zemax.read_table(folder / "configurations.csv"):
        seen.setdefault(row["galvo_angle_deg"], row)  # a repeated angle: the first, as Zemax's
    angles = sorted(seen)
    beams = sorted(range(len(bench.fields)), key=lambda index: bench.fields[index].angle_deg)
    if len(beams) != len(angles):
        return {
            "not_compared": f"RayCrafter made {len(beams)} beams of the file's "
            f"{len(angles)} galvo angles, so they cannot be paired"
        }
    summary = bench.summary()
    ours = np.array([summary.chief_ray_image_mm[index] for index in beams], dtype=float)
    theirs = np.array([[seen[a]["chief_x_mm"], seen[a]["chief_y_mm"]] for a in angles])
    if scan_sides_disagree(ours, theirs):
        return {
            "not_compared": "RayCrafter's beams, in order of their angle, reach the other side "
            "of the axis from Zemax's chief rays at the galvo angles in order: the scan is "
            "turned the other way"
        }
    chief_blocked_at = angles_with_blocked_chief_ray(folder / "rays_at_image.csv")
    rows = [
        galvo_angle_row(bench, summary, index, angle, seen[angle], angle in chief_blocked_at)
        for index, angle in zip(beams, angles)
    ]
    stopped_at = angles_with_stopped_rays(folder / "rays_at_image.csv")
    for row, index in zip(rows, beams):
        if row["galvo_angle_deg"] in stopped_at:
            with_apertures(
                row, zemax.galvo_folder(design_dir, row["galvo_angle_deg"]), bench, index
            )
    # Behind a tilted plate the file's parts are not where RayCrafter centres them: also compared
    # with them where Zemax has them (raycrafter #425)
    moved = add_placed_as_in_zemax(bench, rows, beams, folder / "surfaces.csv")
    return {"angles": rows, **moved}


def zemax_blocks_chief_ray(rays: dict) -> bool:
    """Whether Zemax vignetted or failed the chief ray (pupil 0, 0) of one field's rays."""
    chief = (rays["px"] == 0) & (rays["py"] == 0)
    return bool((rays["vignetteCode"][chief] != 0).any())


def chief_ray_blocked(vignette_code: Any, error_code: Any = 0) -> bool:
    """Whether Zemax's trace of a chief ray failed or was vignetted (a code other than 0)."""
    return any(code and not math.isnan(code) for code in (vignette_code, error_code))


def angles_with_blocked_chief_ray(path: Path) -> set[float]:
    """The galvo angles at which Zemax blocks the chief ray (the ray at pupil 0, 0 of
    ``rays_at_image.csv``): vignetted or failed."""
    if not path.exists():
        return set()
    return {
        float(row["galvo_angle_deg"])
        for row in zemax.read_table(path)
        if row["px"] == 0
        and row["py"] == 0
        and chief_ray_blocked(row.get("vignetteCode", 0), row.get("ErrorCode", 0))
    }


def angles_with_stopped_rays(path: Path) -> set[float]:
    """The galvo angles at which Zemax's apertures stop any of its rays (``rays_at_image.csv``).

    Only there do the operands of ``configurations.csv`` count light that does not get through;
    elsewhere they are kept, being of the same quadrature as RayCrafter's numbers (the scan
    lens matches to 1e-8), where a spot diagram's own rays are a coarser sample.
    """
    if not path.exists():
        return set()
    return {
        float(row["galvo_angle_deg"])
        for row in zemax.read_table(path)
        if any(
            row.get(code, 0) and not math.isnan(row[code]) for code in ("vignetteCode", "ErrorCode")
        )
    }


def with_apertures(row: dict, details: Path, bench: Bench, index: int) -> None:
    """Zemax's RMS spot and wavefront at a galvo angle where its apertures stop rays, from that
    angle's own Spot Diagram and Wavefront Map.

    ``configurations.csv`` counts every ray, those the apertures stop as well
    (twinkle_excitation: 270 of 331 at surface 1's 2 mm aperture); ``spot.txt`` and
    ``wavefront_map_grid.csv`` count only the light that gets through, as RayCrafter does
    (evaluation #70). The map's RMS is taken with piston and tilt removed over the pupil, and
    RayCrafter's RMS wavefront is that of its own wavefront map, fitted the same way
    (``wavefront_map_fit``; its reported number is kept as ``raycrafter_reported``). Zemax makes
    them at the detailed angles only; elsewhere its number is left out (NaN), and the row
    compares the detailed angles.
    ``zemax_from_listings`` tells the page so.
    """
    spot, wavefront = details / "spot.txt", details / "wavefront_map_grid.csv"
    row["rms_spot_mm"]["zemax"] = zemax.spot_rms_mm(spot) if spot.exists() else math.nan
    if wavefront.exists():
        row["rms_wavefront_waves"]["zemax"] = zemax.wavefront_map_rms_waves(wavefront)
        row["rms_wavefront_waves"]["raycrafter_reported"] = row["rms_wavefront_waves"]["raycrafter"]
        row["rms_wavefront_waves"]["raycrafter"] = raycrafter_map_rms_waves(bench, index)
    else:
        row["rms_wavefront_waves"]["zemax"] = math.nan
    row["zemax_from_listings"] = True


def compare_galvo(bench: Bench, design_dir: Path) -> dict:
    """The galvo scan, with a beam at the equivalent angle for each galvo angle.

    Each beam is round across itself (``round_across_beam``): Zemax's galvo file defines its
    beam as ENPD from infinity, round before the flat galvo mirror, and RayCrafter's own galvo
    import (``zmx_galvo``) does the same. A beam round on the pupil plane is 1/cos(angle) wider
    in one direction at the equivalent angle, which made the RMS spot up to 0.44 % low (#269).

    Where Zemax was also run with its stop on the galvo (``STOP_ON_GALVO_SYSTEM``), each angle
    also has ``rms_wavefront_stop_on_galvo_waves``: the same RayCrafter number beside Zemax's from
    that run, the like-for-like comparison of the wavefront (``definitions.galvo_wavefront``).
    """
    folder = zemax.reference_folder(design_dir) / GALVO_SYSTEM
    numbers = zemax.read_table(folder / "configurations.csv")
    seen: dict[float, dict] = {row["galvo_angle_deg"]: row for row in numbers}
    moved = zemax.reference_folder(design_dir) / STOP_ON_GALVO_SYSTEM / "configurations.csv"
    stop_on_galvo = (
        {row["galvo_angle_deg"]: row for row in zemax.read_table(moved)} if moved.exists() else {}
    )
    angles = sorted(angle for angle in seen if angle >= 0)
    bench.remove_fields(list(range(1, len(bench.fields))))
    bench.set_field(0, angle_deg=equivalent_angle_deg(angles[0]), round_across_beam=True)
    for angle in angles[1:]:
        bench.add_field(angle_deg=equivalent_angle_deg(angle), round_across_beam=True)
    summary = bench.summary()
    rows = [
        {
            **galvo_angle_row(bench, summary, index, angle, seen[angle]),
            "equivalent_angle_deg": equivalent_angle_deg(angle),
        }
        for index, angle in enumerate(angles)
    ]
    for entry in rows:
        if entry["galvo_angle_deg"] in stop_on_galvo:
            theirs = stop_on_galvo[entry["galvo_angle_deg"]]["rms_wavefront_centroid_waves"]
            entry["rms_wavefront_stop_on_galvo_waves"] = {
                "zemax": theirs,
                "raycrafter": entry["rms_wavefront_waves"]["raycrafter"],
            }
    return {"angles": rows}


# --------------------------------------------------------------------- figures ---
def save(figure: Any, folder: Path, name: str) -> str:
    """Save a figure into ``figs/`` and close it."""
    (folder / "figs").mkdir(parents=True, exist_ok=True)
    figure.savefig(folder / "figs" / f"{name}.png", dpi=130)
    plt.close(figure)
    return f"figs/{name}.png"


def overlay_figures(
    bench: Bench, design_dir: Path, output: Path, system: str | None = None, prefix: str = ""
) -> dict[str, str]:
    """RayCrafter's own plots with Zemax's points over them: those Zemax has numbers for.

    ``system`` is the one compared (default: ``system_of``); ``prefix`` starts each figure's
    name, so that a second system's figures do not replace the first's.
    """
    system = system or system_of(design_dir)
    folder = zemax.reference_folder(design_dir) / system
    scanned = (folder / "field_scan.csv").exists()
    numbers = zemax.read_table(folder / "fields.csv")
    unit = zemax.field_unit(numbers)
    fields, angles = beam_angles_deg(folder)
    curvature_sign = field_curvature_sign(
        json.loads((folder / "system.json").read_text(encoding="utf-8"))
    )
    figures = {}

    def finish(figure: Any, name: str, axes: Any) -> None:
        axes.legend(fontsize=8)
        figures[prefix + name] = save(figure, output, prefix + name)

    first = int(np.argmin([abs(field.angle_deg) for field in bench.fields]))
    to_angle = angle_of_field(folder, bench, first)
    if scanned:
        scan = zemax.read_table(folder / "field_scan.csv")
        angle = to_angle(zemax.column(scan, f"field_y_{unit}"))
        figure = bench.plot("rms_vs_field", first)
        axes = figure.axes[0]
        scale = micrometres_or_millimetres(axes)
        spot = zemax.column(scan, "rms_spot_centroid_mm") * scale
        axes.plot(angle, spot, **ZEMAX, label="Zemax")
        finish(figure, "rms_vs_field", axes)

    has_wavefront = not bench.psf(first).unavailable_reason and not leaves_parallel(bench, first)
    if (folder / "rms_wavefront_vs_field.txt").exists() and has_wavefront and scanned:
        figure = bench.plot("wavefront_vs_field", first)
        for axes in figure.axes:
            if "rms" in axes.get_ylabel().lower() or "wave" in axes.get_ylabel().lower():
                values = zemax.column(scan, "rms_wavefront_centroid_waves")
                axes.plot(angle, values, **ZEMAX, label="Zemax")
            elif (folder / "strehl_vs_field_curves.csv").exists():  # where the design asked
                x, y = next(iter(zemax.curves(folder / "strehl_vs_field_curves.csv").values()))
                axes.plot(x, y, **ZEMAX, label="Zemax (from RMS wavefront)")
            if axes.get_legend_handles_labels()[0]:
                axes.legend(fontsize=8)
        figures[prefix + "wavefront_vs_field"] = save(figure, output, prefix + "wavefront_vs_field")

    if (folder / "field_curvature_distortion_f_tan_curves.csv").exists():
        f_tan = zemax.curves(folder / "field_curvature_distortion_f_tan_curves.csv")
        f_theta = zemax.curves(folder / "field_curvature_distortion_f_theta_curves.csv")
        in_degrees = zemax.axis_in_degrees(folder / "field_curvature_distortion_f_tan_curves.csv")
        figure = bench.plot("distortion", first)
        axes = figure.axes[0]
        for curve, mark, name in ((f_tan, ZEMAX, "f-tan"), (f_theta, ZEMAX_SECOND, "f-theta")):
            x, y = curve["Distortion"]
            x = x if in_degrees else to_angle(x)
            points = (y, x) if "%" in axes.get_xlabel() else (x, y)
            axes.plot(points[0][::10], points[1][::10], **mark, label=f"Zemax, {name}")
        finish(figure, "distortion", axes)

        if not bench.field_curvature(first).unavailable_reason:
            figure = bench.plot("field_curvature", first)
            axes = figure.axes[0]
            for name, mark in (("Tan Shift", ZEMAX), ("Sag Shift", ZEMAX_SECOND)):
                x, y = f_tan[name]
                x = x if in_degrees else to_angle(x)
                points = field_curvature_overlay(axes, x, curvature_sign * y)
                turned = " (sign turned)" if curvature_sign < 0 else ""
                axes.plot(points[0][::10], points[1][::10], **mark, label=f"Zemax, {name}{turned}")
            finish(figure, "field_curvature", axes)

    if (folder / "relative_illumination_curves.csv").exists():
        figure = bench.plot("vignetting", first)
        axes = figure.axes[0]
        x, y = next(iter(zemax.curves(folder / "relative_illumination_curves.csv").values()))
        scale = 100.0 if axes.get_ylim()[1] > 2 else 1.0
        axes.plot(x[::4], y[::4] * scale, **ZEMAX, label="Zemax relative illumination")
        finish(figure, "vignetting", axes)

    grid = grid_distortion_comparison_figure(bench, folder / "grid_distortion.txt", first)
    if grid is not None:
        figures[prefix + "grid_distortion"] = save(grid, output, prefix + "grid_distortion")
    if not prefix:  # Zemax images the file as it is, once, whichever system is compared
        chessboard = image_simulation_figure(
            bench, zemax.reference_folder(design_dir) / IMAGE_SIMULATION_FOLDER, first
        )
        if chessboard is not None:
            figures["image_simulation"] = save(chessboard, output, "image_simulation")

    chosen = sorted({0, len(numbers) // 2, len(numbers) - 1})
    for position, number in enumerate(chosen, start=1):
        details = zemax.field_folder(design_dir, system, float(fields[number]), unit)
        if not (details / "fft_mtf_curves.csv").exists():
            continue
        # The nearest field, as in field_index (image heights give angles a little apart); on a
        # tie the first, which is at the primary wavelength.
        index = min(
            range(len(bench.fields)),
            key=lambda k: (abs(bench.fields[k].angle_deg - angles[number]), k),
        )
        theirs = zemax.curves(details / "fft_mtf_curves.csv")
        huygens = (
            zemax.curves(details / "huygens_mtf_curves.csv")
            if (details / "huygens_mtf_curves.csv").exists()
            else None
        )
        has_colour = one_wavelength(bench) and len(bench.polychromatic_mtf(index).frequency) > 0
        for kind in ("mtf", "colour_mtf") if has_colour else ("mtf",):
            figure = bench.plot(kind, index)
            axes = figure.axes[0]
            limit = axes.get_xlim()
            drawn = bench.mtf(index)
            exact = None if is_geometric(drawn) else exact_curves(details, drawn.frequency)
            plot_zemax_mtf(axes, theirs, huygens, exact_curves=exact)
            axes.set_xlim(limit if limit[1] > 2 else (0, theirs["Tangential"][0][-1]))
            finish(figure, f"{kind}_field_{number + 1}", axes)
    # Where there is little against field to draw, the ray fan says what the rays do.
    if unit == "mm" or not scanned:
        beyond_mm = settings_of(design_dir).get("image_beyond_zemax_mm", {}).get("value")
        if beyond_mm:
            rays = zemax.rays_by(folder / "rays_at_image.csv", "field")[numbers[-1]["field"]]
            pupil, error_mm = carried_fan(rays, float(fields[-1]), beyond_mm)
            label = f"Zemax, carried {beyond_mm:g} mm on"
        else:
            details = zemax.field_folder(design_dir, system, float(fields[-1]), unit)
            fans = zemax.curves(details / "ray_fan_curves.csv")
            pupil, error_um = next(c for name, c in fans.items() if name.startswith("Tangential"))
            error_mm, label = error_um / 1000, "Zemax, tangential"
        figure = bench.plot(
            "ray_fan",
            field_index(
                bench, angles[-1], bench.fields[0].wavelength_nm, 1e-6 if unit == "deg" else 0.1
            ),
        )
        axes = figure.axes[0]
        scale = micrometres_or_millimetres(axes)
        axes.plot(pupil, error_mm * scale, **ZEMAX, label=label)
        finish(figure, "ray_fan", axes)
    return figures


def psf_section_figures(
    bench: Bench, design_dir: Path, output: Path, system: str, prefix: str = ""
) -> tuple[dict[str, str], list[dict]]:
    """RayCrafter's PSF against Zemax's Huygens PSF at the fields Zemax made one for: the figure
    and the numbers behind it (``psf_sections.psf_section_results``)."""
    folder = zemax.reference_folder(design_dir) / system
    numbers = zemax.read_table(folder / "fields.csv")
    unit = zemax.field_unit(numbers)
    fields, angles = beam_angles_deg(folder)
    to_draw = []
    for number in range(len(numbers)):
        details = zemax.field_folder(design_dir, system, float(fields[number]), unit)
        if not (details / "huygens_psf_grid.csv").exists():
            continue
        # The nearest field, as in overlay_figures; on a tie the first (the primary wavelength).
        index = min(
            range(len(bench.fields)),
            key=lambda k: (abs(bench.fields[k].angle_deg - angles[number]), k),
        )
        if leaves_parallel(bench, index):  # its PSF is an angle: not one on the image plane
            continue
        label = f"{fields[number]:g}{'°' if unit == 'deg' else ' mm'}"
        to_draw.append(FieldToDraw(label, index, details))
    figures, psf_numbers = psf_section_results(
        bench,
        to_draw,
        f"{design_dir.name}: RayCrafter's PSF and Zemax's Huygens PSF, a section through the peak",
        output,
        prefix + "psf_section",
    )
    return figures, psf_numbers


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
    axes[0].semilogy(angle, np.maximum(difference, 1e-16), "o", color=RAYCRAFTER_COLOUR)
    axes[0].set_title("Chief ray: |RayCrafter - Zemax|", fontsize=10)
    axes[0].set_ylabel("Distance from the axis (mm)")
    for ax, key, scale, label in (
        (axes[1], "rms_spot_mm", 1000, "RMS spot radius (µm)"),
        (axes[2], "rms_wavefront_waves", 1, "RMS wavefront (waves)"),
    ):
        ours = [scale * row[key]["raycrafter"] for row in rows]
        theirs = [scale * row[key]["zemax"] for row in rows]
        ax.plot(angle, ours, color=RAYCRAFTER_COLOUR, lw=2, label="RayCrafter (equivalent beams)")
        ax.plot(angle, theirs, **ZEMAX, label="Zemax")
        ax.set_ylabel(label)
        ax.set_ylim(bottom=0)
        ax.legend(fontsize=8, frameon=False)
    for ax in axes:
        ax.set_xlabel("Galvo angle (deg)")
        ax.grid(color="#e5e5e5", lw=0.8)
    figure.tight_layout()
    return save(figure, output, "galvo_scan")


def layout_figure(bench: Bench, output: Path) -> str:
    """RayCrafter's ray diagram, fitted to the system: from just before the first part to just
    after the image, as high as the parts and rays there, both axes to one scale.

    RayCrafter's own window is at least 64 mm high, in which a 3 mm lens cannot be seen.
    """
    figure = ray_diagram(bench)
    axes = figure.axes[0]
    front_z_mm = min(element.front_z_mm for element in bench.elements)
    length_mm = float(bench.image_z_mm) - front_z_mm
    left_mm = front_z_mm - 0.1 * length_mm
    right_mm = float(bench.image_z_mm) + 0.05 * length_mm
    # The height of each ray inside the window (a ray starts far to the left of it)
    inside_mm = np.linspace(left_mm, float(bench.image_z_mm), 50)
    # An element without edges (a fold mirror of no given size) has no diameter: its rays count
    diameters_mm = [element.clear_diameter_mm for element in bench.elements]
    heights_mm = [diameter_mm / 2 for diameter_mm in diameters_mm if diameter_mm is not None]
    for line in axes.lines:
        z_mm, y_mm = np.ravel(line.get_xdata()), np.ravel(line.get_ydata())
        if len(z_mm) > 1 and np.all(np.diff(z_mm) > 0):
            y_inside_mm = np.interp(inside_mm, z_mm, y_mm, left=np.nan, right=np.nan)
            if np.any(np.isfinite(y_inside_mm)):
                heights_mm.append(float(np.nanmax(np.abs(y_inside_mm))))
    half_height_mm = 1.25 * max(heights_mm)
    for text in axes.texts:  # the image's label sits near the top of RayCrafter's own window
        z_mm, y_mm = text.get_position()
        if y_mm > half_height_mm:
            text.set_position((z_mm, 0.92 * half_height_mm))
    axes.set_xlim(left_mm, right_mm)
    axes.set_ylim(-half_height_mm, half_height_mm)
    axes.set_aspect("equal")
    width_inches = 12.0
    figure.set_size_inches(
        width_inches, 1.0 + width_inches * 2 * half_height_mm / (right_mm - left_mm)
    )
    return save(figure, output, "layout")


def optiland_refuses(design_dir: Path) -> bool:
    """Whether Optiland's stored comparison is a refusal of the file (``compare_optiland``)."""
    path = design_dir / "optiland_analysis" / "zemax_comparison.json"
    return path.exists() and bool(
        json.loads(path.read_text(encoding="utf-8")).get("import_refused")
    )


def main(design_dir: Path) -> None:
    """Compare everything for one design."""
    warnings.filterwarnings("ignore")
    output = design_dir / "raycrafter_analysis"
    output.mkdir(exist_ok=True)
    results: dict[str, Any] = {
        "versions": versions(),
        "raycrafter_branch": branch_text(versions()),
        "import_notes": [],
        "figs": {},
    }
    refusal, imported = import_file_as_authored(design_dir)
    if refusal:  # nothing else can be compared (evaluation #196)
        results["import_refused"] = refusal
        write_results(results, output)
        return
    # A design Zemax was run on only as authored, at its galvo angles (twinkle_excitation, whose
    # tilted plate rules out a field sweep), has no fields to compare: only the galvo scan. Its
    # file is then opened only by authored_galvo_results, which records a refusal as a Fail row.
    if (zemax.reference_folder(design_dir) / system_of(design_dir)).exists():
        bench, results["import_notes"] = open_bench(design_dir, imported=imported)
        # The page's layout is Optiland's; where Optiland refuses the file, RayCrafter draws it
        # (before the comparison, which may change the bench's fields; evaluation #225).
        layout = {"layout": layout_figure(bench, output)} if optiland_refuses(design_dir) else {}
        results[system_of(design_dir)] = compare_fields(bench, design_dir)
        results["figs"] = layout | overlay_figures(bench, design_dir, output)
        sweep = results[system_of(design_dir)]
        psf_figures, sweep["psf_sections"] = psf_section_figures(
            bench, design_dir, output, system_of(design_dir)
        )
        results["figs"] |= psf_figures
        results["figs"] |= strehl_spread_figure(
            [
                (field[f"field_{sweep['field_unit']}"], field["strehl"])
                for field in sweep["fields"]
                if isinstance(field.get("strehl"), dict)
            ],
            sweep["field_unit"],
            f"{design_dir.name}: Strehl ratio, every Zemax number",
            output,
        )
    curved = curved_system_of(design_dir)
    if curved:
        bench, curved_notes = open_bench(design_dir, curved)
        results[curved] = compare_fields(bench, design_dir, curved)
        results[curved]["import_notes"] = curved_notes
        results["figs"] |= overlay_figures(bench, design_dir, output, curved, prefix="curved_")
        psf_figures, results[curved]["psf_sections"] = psf_section_figures(
            bench, design_dir, output, curved, "curved_"
        )
        results["figs"] |= psf_figures
    if (zemax.reference_folder(design_dir) / AUTHORED_GALVO_SYSTEM).exists():
        results |= authored_galvo_results(design_dir)
        if not results["import_notes"]:
            results["import_notes"] = results.get(AUTHORED_GALVO_SYSTEM, {}).get("import_notes", [])
    if (zemax.reference_folder(design_dir) / GALVO_SYSTEM).exists():
        bench, _ = open_bench(design_dir)
        results[GALVO_SYSTEM] = compare_galvo(bench, design_dir)
        results["figs"]["galvo_scan"] = galvo_figure(results[GALVO_SYSTEM], output)
    same_quantities.add_raycrafter(design_dir, results)  # Optiland's quantities too (#225)
    write_results(results, output)


def write_results(results: dict[str, Any], output: Path) -> None:
    """Write ``zemax_comparison.json`` into ``output``."""
    path = output / "zemax_comparison.json"
    path.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
