"""What make_zemax_reference.py does for a design: its settings, and the analyses they ask for.

No Zemax here, and only the standard library, so it can be read and tested anywhere.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

from evaluation_tools.from_raycrafter.export_record import record_problems
from evaluation_tools.from_zemax.zemax_archive import has_spliced_box, is_black_box

REPO_ROOT = Path(__file__).resolve().parents[2]
# Black-box lenses (``blackbox``) are vendor files in Zemax, reproduced by a fitted surrogate.
DESIGNS = [REPO_ROOT / "designs" / kind for kind in ("from_zemax", "from_raycrafter", "blackbox")]
BLACK_BOX_DESIGNS = REPO_ROOT / "designs" / "blackbox"
OUTPUT_FOLDER = "Zemax_reference_output"
SETTINGS_FILE = "zemax_analyses.json"
FLOAT_BY_STOP = "as_exported_float_by_stop_size"
SET_APODIZATION = "as_exported_set_apodization"
QUICK_FOCUS = "as_exported_quick_focus"
PARAXIAL_OPD_MODE_0 = "as_exported_paraxial_opd_mode_0"
# Every configuration of an exported file in turn: a scanning mirror part way along the path is
# one configuration per scan position (``zemax_configurations.py``, raycrafter #387).
EACH_CONFIGURATION = "as_exported_configurations"
# Every configuration of a file made in Zemax in turn, the system read back in each (a zoom's
# positions; raycrafter #524): ``zemax_configurations.read_back_each_configuration``.
EACH_OWN_CONFIGURATION = "own_fields_configurations"
# The same, for a file whose light leaves parallel in them: with "Afocal Image Space" ticked, and
# every analysis window of each beam (raycrafter #596).
EACH_AFOCAL_CONFIGURATION = "own_fields_afocal_configurations"
# Evaluating at a plane inside the design (raycrafter #245): the image moved there, and the whole
# system with the analyses taken at a dummy surface (``zemax_evaluation_plane.py``).
EVALUATION_PLANE = "as_exported_evaluation_plane"
EVALUATION_PLANE_WHOLE = "as_exported_evaluation_plane_whole_design"
# Zemax's Physical Optics Propagation of the pupil to the image, the tie-breaker where Zemax's own
# two MTF methods disagree (``zemax_pop.py``, evaluation #160). Opt-in: ``"pop"`` in the settings.
POP = "pop"
# Zemax's images of a chessboard, beside RayCrafter's image simulation (``zemax_image_simulation``,
# evaluation #176). Opt-in like POP, and added to a run that exists in the same way (``--only``).
IMAGE_SIMULATION = "image_simulation"
# Zemax's spider checked with rays (``zemax_spider.py``, raycrafter #393): opt-in and added like POP.
SPIDER = "spider"
# Each wavelength's focus (``zemax_chromatic.py``, raycrafter #420): opt-in and added like POP.
CHROMATIC = "chromatic"
# Zemax's optimiser started from RayCrafter's design (``zemax_optimise.py``, raycrafter #420):
# opt-in and added like POP.
OPTIMISE = "optimise"
# Other exports of one design, traced to see which Zemax gets right (``zemax_probe.py``,
# raycrafter #367): opt-in and added like POP.
PROBE = "probe"
# Copies of a design with one lens out of place (``zemax_perturbed.py``, raycrafter #402)
PERTURBED = "perturbed"
# POP through a cylinder's line focus at several planes (``zemax_light_sheet.py``, raycrafter
# #439): opt-in and added like POP.
LIGHT_SHEET = "light_sheet"
# Zemax's Huygens MTF and a finer FFT MTF of chosen fields far from focus
# (``zemax_mtf_reference.py``, raycrafter #440): opt-in and added like POP.
MTF_REFERENCE = "mtf_reference"
# Each section's focal lengths at each wavelength, for cylindrical lenses (``zemax_sections.py``,
# raycrafter #365): opt-in and added like POP.
SECTIONS = "sections"
# The design as it is, with a finite object distance and each ray-aiming setting in turn
# (``zemax_variants.do_finite_object``, raycrafter #572): opt-in and added like POP.
FINITE_OBJECT = "finite_object"
# The galvo scan with the stop moved onto the galvo mirror (``zemax_variants.move_stop``,
# evaluation #269): opt-in and added like POP.
STOP_ON_GALVO = "stop_on_galvo"
# Copies of a design with one build error each, traced through focus at RayCrafter's field points
# (``zemax_tolerancing.py``, raycrafter #257): opt-in and added like POP.
TOLERANCING = "tolerancing"
# The same step for whole builds, and builds of a design that sends the light back, and Zemax's own
# sensitivity table (``zemax_tolerancer.py``), raycrafter #257 stage B: opt-in and added like POP.
TOLERANCING_BUILDS = "tolerancing_builds"
ZEMAX_TOLERANCER = "zemax_tolerancer"
# A curved image replaced by its tangent plane at a field's chief ray (``zemax_tangent_plane.py``,
# evaluation #264): opt-in and added like POP.
TANGENT_PLANE_IMAGE = "tangent_plane_image"
# Zemax's Relative Illumination of a design already run (``zemax_relative_illumination.py``,
# evaluation #194): opt-in and added like POP.
RELATIVE_ILLUMINATION = "relative_illumination"
# Fields beyond a black box's own file, which ``sample_blackbox.py`` traces
# (``zemax_wide_fields.py``): read by the sampling only, so asking for them needs no run.
WIDE_FIELDS = "wide_fields"
# The black boxes of a file that holds several, which are probed and sampled one at a time
# (``blackbox/box_groups.py``, raycrafter #628): read by the probe and the sampling only.
BOX_GROUPS = "box_groups"
# The black boxes of a file that are one lens, which are probed and sampled as one
# (``blackbox/boxes_as_one.py``, the Avocado): read by the probe and the sampling only.
BOXES_AS_ONE = "boxes_as_one"
SAMPLING_ONLY = (WIDE_FIELDS, BOX_GROUPS, BOXES_AS_ONE)
# Huygens PSFs with the image out of focus, the integral or the stop changed
# (``zemax_huygens_defocus.py``, raycrafter #558): opt-in and added like POP.
HUYGENS_DEFOCUS = "huygens_defocus"
# The central ray's polarisation, with a Jones Matrix surface or coated mirrors
# (``zemax_polarisation.py``, raycrafter #623): opt-in and added like POP.
POLARISATION = "polarisation"
# Steps that ``--only`` adds to a design already run, and that do not make it pending.
ADDED_STEPS = (
    POP,
    IMAGE_SIMULATION,
    SPIDER,
    CHROMATIC,
    OPTIMISE,
    PROBE,
    SECTIONS,
    PERTURBED,
    LIGHT_SHEET,
    MTF_REFERENCE,
    FINITE_OBJECT,
    STOP_ON_GALVO,
    TOLERANCING,
    TOLERANCING_BUILDS,
    ZEMAX_TOLERANCER,
    TANGENT_PLANE_IMAGE,
    RELATIVE_ILLUMINATION,
    HUYGENS_DEFOCUS,
    POLARISATION,
)
# Zemax's setting of the Huygens integral (System Explorer, Advanced): the name in a design's
# ``sampling.huygens_integral``, and the member of ZOSAPI's ``HuygensIntegralSettings`` it sets.
HUYGENS_INTEGRAL_MEMBERS = {"Auto": "Auto", "ForcePlanar": "Planar", "ForceSpherical": "Spherical"}
# A light guide's ray set traced through the exported file, in place of the field analyses (a
# fibre end has none that mean anything): ``zemax_light_guide.py``, raycrafter #330.
LIGHT_GUIDE_RAYS = "light_guide_rays"
LIGHT_GUIDE_RAYS_KEYS = ("file", "sha256", "rays", "detector_diameter_mm")
RAY_AIMING = "own_fields_ray_aiming_"  # followed by the setting: off, paraxial or real
RAY_AIMING_SETTINGS = ("off", "paraxial", "real")  # Zemax's RayAimingMethod, in lower case
PRIMARY = 1  # wavelength number, unless the settings name another; see ``wavelength_number``
FIELD_UNITS = {
    "Angle": "deg",
    "ObjectHeight": "mm",
    "ParaxialImageHeight": "mm",
    "RealImageHeight": "mm",
}  # by Zemax's name of the field type


def hexapolar_pupil(rings: int) -> tuple[list[float], list[float]]:
    """Pupil points: the centre, then ``6 r`` points on ring ``r``, the first at +x.

    Returns
    -------
    tuple of list of float
        Normalised ``px`` and ``py``. Never beyond the pupil's edge, whatever the rounding.
    """
    px, py = [0.0], [0.0]
    for ring in range(1, rings + 1):
        radius = ring / rings
        for step in range(6 * ring):
            angle = 2.0 * math.pi * step / (6 * ring)
            px.append(max(-1.0, min(1.0, radius * math.cos(angle))))
            py.append(max(-1.0, min(1.0, radius * math.sin(angle))))
    return px, py


def angle_label(angle_deg: float) -> str:
    """An angle as it goes in folder names: ``+4``, ``-8``, ``+0``, ``+2p75``."""
    angle_deg = angle_deg + 0.0 if angle_deg else 0.0  # no "-0"
    return f"{angle_deg:+g}".replace(".", "p")


def chosen_configurations(angles_deg: list[float], wanted_deg: list[float]) -> list[int]:
    """The number (from 1) of the first configuration at each wanted angle.

    Raises
    ------
    ValueError
        If no configuration has one of the angles.
    """
    chosen = []
    for wanted in wanted_deg:
        matches = [i for i, angle in enumerate(angles_deg, 1) if abs(angle - wanted) < 1e-9]
        if not matches:
            raise ValueError(f"no configuration at {wanted:g} deg; the file has {angles_deg}")
        chosen.append(matches[0])
    return chosen


def without_folder(text: str) -> str:
    """Zemax's text with the folder taken out of every path of the PC (``prescription.txt`` names
    several), leaving the file names."""
    return re.sub(r"(?m)\b[A-Za-z]:\\[^\r\n]*\\([^\\\r\n]+)", r"\1", text)


def find_design(name: str) -> Path:
    """The folder of a design of either kind."""
    matches = [parent / name for parent in DESIGNS if (parent / name).is_dir()]
    if len(matches) != 1:
        raise SystemExit(f"{len(matches)} designs are called {name!r}.")
    return matches[0]


def load_settings(design_dir: Path) -> dict[str, Any]:
    """Read and check a design's ``zemax_analyses.json``."""
    path = design_dir / SETTINGS_FILE
    if not path.exists():
        raise SystemExit(f"{path} is missing: it says which analyses to do.")
    settings = json.loads(path.read_text(encoding="utf-8"))
    # A vendor's lens file is inside its archive (``zar``) or a loose download (``zbb``), neither
    # in git: it is checked only before a run (``zemax_archive.vendor_file_problem``).
    if not is_black_box(settings) and not (design_dir / settings["zmx"]).exists():
        raise SystemExit(f"{design_dir / settings['zmx']} is missing.")
    problems = record_problems(design_dir) if "as_exported" in settings else []
    if LIGHT_GUIDE_RAYS in settings:
        if "as_exported" not in settings:
            problems.append("light_guide_rays: only a design made in RayCrafter has them")
        problem = light_guide_rays_problem(design_dir, settings[LIGHT_GUIDE_RAYS])
        problems += [problem] if problem else []
    if problems:
        raise SystemExit(f"{design_dir.name}: " + "; ".join(problems) + ". Nothing was analysed.")
    return settings


def light_guide_rays_problem(design_dir: Path, entry: dict[str, Any]) -> str | None:
    """Why a ``light_guide_rays`` entry of the settings cannot be used, or None if it can: it
    names its keys, its file is there, and the file is the one the entry records."""
    missing = [key for key in LIGHT_GUIDE_RAYS_KEYS if key not in entry]
    if missing:
        return f"light_guide_rays has no {', '.join(missing)}"
    path = design_dir / entry["file"]
    if not path.is_file():
        return f"{path} is missing: it is the ray set to trace"
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != entry["sha256"]:
        return (
            f"{entry['file']} is not the ray set that zemax_analyses.json records "
            f"(SHA-256 {found[:12]}..., recorded {entry['sha256'][:12]}...)"
        )
    return None


def settings_changed(current: dict[str, Any], used: dict[str, Any], prefix: str = "") -> list[str]:
    """The paths (``sampling.ray_rings``) where two settings dictionaries differ."""
    paths = []
    for key in sorted(set(current) | set(used)):
        here, there = current.get(key), used.get(key)
        if isinstance(here, dict) and isinstance(there, dict):
            paths += settings_changed(here, there, f"{prefix}{key}.")
        elif isinstance(here, list) and isinstance(there, list):
            added = [item for item in here if item not in there]
            removed = [item for item in there if item not in here]
            if added or removed or here != there:
                paths.append(f"{prefix}{key}: added {added}, removed {removed}")
        elif here != there:
            paths.append(f"{prefix}{key}: {there!r} -> {here!r}")
    return paths


def pending_reason(design_dir: Path) -> str | None:
    """Why a design is waiting for Zemax, or None if its run was made with its present settings.

    A design is pending if it has settings and no ``run.json``, or if the settings that made its
    ``run.json`` (recorded there) differ from those in ``zemax_analyses.json``: asking for more
    (finer rings, another analysis) is done by editing the settings, and the next run replaces
    the old output. A ``run.json`` that records no settings is taken as current.
    """
    settings_path = design_dir / SETTINGS_FILE
    if not settings_path.exists():
        return None
    run_path = design_dir / OUTPUT_FOLDER / "run.json"
    if not run_path.exists():
        return "no run yet"
    used = json.loads(run_path.read_text(encoding="utf-8")).get("settings")
    if used is None:
        return None
    # POP and the image simulation are added to a run that exists by ``make_zemax_reference.py
    # --only pop`` (or ``image_simulation``), which writes only their folder: asking for one does
    # not make the run pending.
    # (POP below stands for each of ADDED_STEPS.)
    current = {
        key: value
        for key, value in json.loads(settings_path.read_text(encoding="utf-8")).items()
        if key not in (*ADDED_STEPS, *SAMPLING_ONLY)
    }
    earlier = {
        key: value for key, value in used.items() if key not in (*ADDED_STEPS, *SAMPLING_ONLY)
    }
    # An analysis added to ``skip`` asks Zemax for nothing new: the run already holds more than
    # the settings now want (cylinder_pcx's Wavefront Map, whose sampling Zemax called too low).
    # Only a skip that loses names makes a run pending.
    now_skipped = current.get("sampling", {}).get("skip", [])
    then_skipped = earlier.get("sampling", {}).get("skip", [])
    if set(then_skipped) < set(now_skipped):
        earlier = {**earlier, "sampling": {**earlier.get("sampling", {}), "skip": now_skipped}}
    changed = settings_changed(current, earlier)
    return "settings changed since the run: " + "; ".join(changed) if changed else None


def set_old_run_aside(design_dir: Path) -> Path | None:
    """Move an existing ``Zemax_reference_output/`` to ``superseded/<date>_settings_changed/``
    (``<date>`` is the old run's own; ``_2``, ``_3`` ... if that name is taken), as
    ``export_zmx.py`` does for an old export. Nothing is deleted or copied: the whole folder is
    renamed, so the new run is written to a folder that does not yet exist.

    Returns
    -------
    pathlib.Path or None
        The folder the old run is in now; None if the design has no run.
    """
    old = design_dir / OUTPUT_FOLDER
    run_path = old / "run.json"
    if not run_path.exists():
        return None
    date = json.loads(run_path.read_text(encoding="utf-8")).get("date", "undated")
    superseded = design_dir / "superseded"
    name, number = f"{date}_settings_changed", 1
    while (superseded / name).exists():
        number += 1
        name = f"{date}_settings_changed_{number}"
    destination = superseded / name
    destination.mkdir(parents=True)
    old.rename(destination / OUTPUT_FOLDER)
    return destination


def set_old_step_aside(design_dir: Path, step: str) -> Path | None:
    """Move an added step's earlier output, ``Zemax_reference_output/<step>/``, to
    ``superseded/<date>_<step>_settings_changed/Zemax_reference_output/<step>/``, before
    ``make_zemax_reference.py --only <step>`` writes a new one (evaluation #193): ground truth is
    only added to, as for a whole run (``set_old_run_aside``). ``<date>`` is the old output's own
    (the ``date`` in its ``<step>_run.json``, else the design's ``run.json``, which it came with);
    ``_2``, ``_3`` ... if that name is taken. The folder is renamed: nothing is deleted or copied.

    Returns
    -------
    pathlib.Path or None
        The ``superseded/`` folder the old output is in now; None if the step has no output.
    """
    old = design_dir / OUTPUT_FOLDER / step
    if not old.is_dir() or not any(old.iterdir()):
        return None
    date = "undated"
    for record in (old / f"{step}_run.json", design_dir / OUTPUT_FOLDER / "run.json"):
        if record.exists():
            date = json.loads(record.read_text(encoding="utf-8")).get("date", date)
            if date != "undated":
                break
    superseded = design_dir / "superseded"
    name, number = f"{date}_{step}_settings_changed", 1
    while (superseded / name).exists():
        number += 1
        name = f"{date}_{step}_settings_changed_{number}"
    destination = superseded / name
    (destination / OUTPUT_FOLDER).mkdir(parents=True)
    old.rename(destination / OUTPUT_FOLDER / step)
    return destination


def pending_designs(parents: list[Path] = DESIGNS) -> list[str]:
    """The designs that say what Zemax is to do (``zemax_analyses.json``) and have no run, or
    whose run was made with other settings (``pending_reason``)."""
    return sorted(
        path.parent.name
        for parent in parents
        for path in parent.glob(f"*/{SETTINGS_FILE}")
        if pending_reason(path.parent) is not None
    )


# Designs made in RayCrafter whose layout Zemax is asked for: folded, or with a cube that turns
# the light. ``layouts.json`` also holds the outline Zemax has for each mirror. (The other
# positions of a remote focusing design's mirror look the same.)
FOLDED_DESIGNS = (
    "fold_*",
    "cube_turns_*",
    "cube_return_*",
    "remote_focusing",
    "remote_focusing_rupprecht_2x",
    "remote_focusing_same_objective",
    "remote_focusing_matched_pair",
    "twinkle",
)


def designs_without_layouts(parents: list[Path] = DESIGNS) -> list[str]:
    """The folded designs made in RayCrafter (``FOLDED_DESIGNS``) and the black-box lenses (``designs/
    blackbox/``) that have no ``Zemax_layouts/layouts.json``, or one that says no picture could
    be saved: ``save_zemax_layouts.py`` is the
    Zemax step for them, apart from the reference run."""
    folded = {path for parent in parents for name in FOLDED_DESIGNS for path in parent.glob(name)}
    boxes = {path for parent in parents if parent.name == "blackbox" for path in parent.glob("*")}
    return sorted(
        path.name
        for path in folded | boxes
        if path.is_dir()
        and (path in folded or (path / "design.json").exists())
        and not has_layout_picture(path / "Zemax_layouts" / "layouts.json")
    )


def has_layout_picture(record: Path) -> bool:
    """Whether ``layouts.json`` exists and does not say that no picture was saved."""
    if not record.exists():
        return False
    return json.loads(record.read_text(encoding="utf-8")).get("views_saved") != []


def planned_systems(settings: dict[str, Any]) -> list[str]:
    """The names of the systems the settings ask for, in the order they are done."""
    names = []
    if "as_authored" in settings:
        names.append("as_authored")
        if settings["as_authored"].get("also_flat_image"):
            names.append("as_authored_flat_image")
    if "field_sweep" in settings:
        names.append("field_sweep")
        if settings["field_sweep"].get("also_flat_image"):
            names.append("field_sweep_flat_image")
    for name in ("own_fields", "as_exported"):
        if name in settings:
            names.append(name)
    if settings.get("own_fields", {}).get("also_each_configuration"):
        names.append(EACH_OWN_CONFIGURATION)
    if settings.get("own_fields", {}).get("also_afocal"):
        names.append("own_fields_afocal")
        if settings["own_fields"].get("also_each_configuration"):
            names.append(EACH_AFOCAL_CONFIGURATION)
    for setting in settings.get("own_fields", {}).get("also_ray_aiming", []):
        if setting not in RAY_AIMING_SETTINGS:
            raise SystemExit(f"also_ray_aiming: {setting!r} is not one of {RAY_AIMING_SETTINGS}.")
        names.append(RAY_AIMING + setting)
    for key, name in (
        ("also_float_by_stop_size", FLOAT_BY_STOP),
        ("also_set_apodization", SET_APODIZATION),
        ("also_quick_focus", QUICK_FOCUS),
        ("also_paraxial_opd_mode_0", PARAXIAL_OPD_MODE_0),
        ("also_each_configuration", EACH_CONFIGURATION),
    ):
        if settings.get("as_exported", {}).get(key):
            names.append(name)
    for name in ADDED_STEPS:
        if name in settings:
            names.append(name)
    plane = settings.get("evaluation_plane")
    if plane:
        if "as_exported" not in settings:
            raise SystemExit("evaluation_plane: only a design made in RayCrafter has one.")
        names += [
            name
            for key, name in (
                ("truncated", EVALUATION_PLANE),
                ("whole_design", EVALUATION_PLANE_WHOLE),
            )
            if plane.get(key)
        ]
    return names


def huygens_integral_member(sampling: dict[str, Any]) -> str | None:
    """The member of ZOSAPI's ``HuygensIntegralSettings`` that ``sampling.huygens_integral`` asks
    for, or None where it is absent (the file's own setting, ``Auto``, is then left untouched).

    ``Auto`` lets Zemax choose between its planar and spherical Huygens integrals; ``ForcePlanar``
    and ``ForceSpherical`` fix it (evaluation #288). Zemax's own names are ``Planar`` and
    ``Spherical`` (ZOSPy 2.2.0's stubs); the settings use the names of the issue.

    Raises
    ------
    SystemExit
        If the value is not one of ``HUYGENS_INTEGRAL_MEMBERS``.
    """
    if "huygens_integral" not in sampling:
        return None
    asked = sampling["huygens_integral"]
    if asked not in HUYGENS_INTEGRAL_MEMBERS:
        raise SystemExit(
            f"huygens_integral: {asked!r} is not one of {tuple(HUYGENS_INTEGRAL_MEMBERS)}."
        )
    return HUYGENS_INTEGRAL_MEMBERS[asked]


def status_problem(status: Any) -> str | None:
    """Why Zemax's own status of the system (``update_status``) says it cannot be traced, or None
    if it says it can.

    OpticStudio returns an empty text (or "Okay") for a valid system, and a message otherwise: an
    invalid system traces no rays, which looks like a failure of the tool being tested. A step
    that changes a system reads this after the change and stops with the message.
    """
    text = "" if status is None else str(status).strip()
    return None if text.lower() in ("", "okay") else text


def finite_object_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``finite_object`` settings, checked: ``distance_mm`` (the object surface's
    thickness) and ``ray_aiming`` (a list of ``RAY_AIMING_SETTINGS``, one system for each).

    Raises
    ------
    SystemExit
        If the distance is not a positive number or a ray-aiming setting is unknown.
    """
    plan = settings[FINITE_OBJECT]
    distance = plan.get("distance_mm")
    if not isinstance(distance, (int, float)) or isinstance(distance, bool) or distance <= 0:
        raise SystemExit("finite_object: 'distance_mm' must be a positive number.")
    aiming = plan.get("ray_aiming")
    if not aiming or not isinstance(aiming, list) or set(aiming) - set(RAY_AIMING_SETTINGS):
        raise SystemExit(f"finite_object: 'ray_aiming' must list some of {RAY_AIMING_SETTINGS}.")
    if "own_fields" not in settings:
        raise SystemExit("finite_object: the design has no own_fields (the file's own fields).")
    return {"distance_mm": float(distance), "ray_aiming": list(aiming)}


def finite_object_system_name(plan: dict[str, Any], setting: str) -> str:
    """The folder (inside ``finite_object/``) of one ray-aiming setting of the plan."""
    return f"{FINITE_OBJECT}/object_{plan['distance_mm']:g}mm_aiming_{setting}"


def stop_on_galvo_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``stop_on_galvo`` settings, checked: ``stop_surface``, the surface (the
    galvo mirror) that becomes the system's stop.

    Raises
    ------
    SystemExit
        If the surface is not a positive integer, or the design has no ``as_authored`` scan.
    """
    plan = settings[STOP_ON_GALVO]
    surface = plan.get("stop_surface")
    if not isinstance(surface, int) or isinstance(surface, bool) or surface < 1:
        raise SystemExit("stop_on_galvo: 'stop_surface' must be a surface number (1 or more).")
    if "as_authored" not in settings:
        raise SystemExit("stop_on_galvo: only a design with an as_authored galvo scan has one.")
    return {"stop_surface": surface}


def relative_illumination_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``relative_illumination`` settings, checked: ``ray_densities`` (rays across the
    pupil, one analysis for each) and ``field_density`` (steps from the axis to the largest field).

    Raises
    ------
    SystemExit
        If either is not made of whole numbers of 1 or more.
    """
    plan = settings[RELATIVE_ILLUMINATION]
    densities, fields = plan.get("ray_densities"), plan.get("field_density")

    def counts(value: Any) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value >= 1

    if not (isinstance(densities, list) and densities and all(counts(each) for each in densities)):
        raise SystemExit("relative_illumination: 'ray_densities' must list whole numbers.")
    if not counts(fields):
        raise SystemExit("relative_illumination: 'field_density' must be a whole number.")
    return {"ray_densities": list(densities), "field_density": fields}


def huygens_defocus_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``huygens_defocus`` settings, checked (``zemax_huygens_defocus.py`` says what
    each is).

    Raises
    ------
    SystemExit
        If a value is missing, or a variant asks for something that is not known.
    """
    plan = settings[HUYGENS_DEFOCUS]
    needed = ("field", "defocus_mm", "variants", "huygens_pupil", "huygens_image")
    missing = [key for key in (*needed, "huygens_image_delta_um") if not plan.get(key)]
    if missing:
        raise SystemExit(f"huygens_defocus: {', '.join(missing)} missing.")
    for name, variant in plan["variants"].items():
        unknown = set(variant) - {"huygens_integral", "stop_surface"}
        if unknown:
            raise SystemExit(f"huygens_defocus: {name} asks for {sorted(unknown)}, not known.")
        huygens_integral_member(variant)
        surface = variant.get("stop_surface", 1)
        if not isinstance(surface, int) or isinstance(surface, bool) or surface < 1:
            raise SystemExit(f"huygens_defocus: {name}'s stop_surface must be a surface number.")
    return plan


def wavelength_number(sampling: dict[str, Any]) -> int:
    """The wavelength analysed; the run stops if it is not the file's primary one."""
    return sampling.get("wavelength", PRIMARY)


def for_field(value: Any, field: int) -> Any:
    """A setting that may be one value, or a list with one for each field (numbered from 1)."""
    return value[field - 1] if isinstance(value, list) else value


def without_skipped(analyses: list[tuple], sampling: dict[str, Any]) -> list[tuple]:
    """The analyses but for those the settings name under ``skip``."""
    return [each for each in analyses if each[0] not in sampling.get("skip", [])]


def beam_analyses(sampling: dict[str, Any], field: int) -> list[tuple[str, str, dict[str, Any]]]:
    """The analyses done for one beam: (file name, Zemax's name, settings)."""
    one = {"Field": field, "Wavelength": wavelength_number(sampling)}
    pupil = {"SampleSize": sampling["fft_pupil"]}
    analyses = [
        (
            "spot",
            "StandardSpot",
            {**one, "Pattern": "Hexapolar", "ReferTo": "Centroid", "RayDensity": 12},
        ),
        ("ray_fan", "RayFan", {**one, "NumberOfRays": 50}),
        ("opd_fan", "OpticalPathFan", {**one, "NumberOfRays": 50}),
        ("wavefront_map", "WavefrontMap", {**one, "Sampling": sampling["wavefront_map"]}),
        (
            "zernike_standard",
            "ZernikeStandardCoefficients",
            {
                **one,
                "SampleSize": sampling.get("zernike_pupil", sampling["fft_pupil"]),
                "MaximumNumberOfTerms": 37,
            },
        ),
        ("fft_mtf", "FftMtf", {**one, **pupil, "MaximumFrequency": sampling["mtf_max_per_mm"]}),
        (
            "huygens_psf",
            "HuygensPsf",
            {
                **one,
                "PupilSampleSize": sampling["huygens_pupil"],
                "ImageSampleSize": sampling["huygens_image"],
                "ImageDelta": for_field(sampling["huygens_image_delta_um"], field),
            },
        ),
    ]
    if sampling.get("fft_psf"):
        analyses.append(fft_psf_analysis(sampling, one))
    if sampling.get("huygens_mtf"):
        analyses.append(huygens_mtf_analysis(sampling, one, field))
    if sampling.get("geometric_mtf"):
        analyses.append(geometric_mtf_analysis(sampling, one))
    if sampling.get("encircled_energy"):
        # Zemax's Diffraction Encircled Energy (from its FFT PSF, at its default reference), for
        # a pupil with a hole in it (an obstruction, raycrafter #374), whose light the MTF alone
        # does not show moving into the rings.
        analyses.append(
            ("diffraction_encircled_energy", "DiffractionEncircledEnergy", {**one, **pupil})
        )
    if sampling.get("focus_at_each_beam"):
        analyses += focus_analyses(sampling)
    if sampling.get("mtf_diffraction_limit"):
        limit = {**one, **pupil, "MaximumFrequency": sampling["mtf_max_per_mm"]}
        analyses.append(("fft_mtf_with_limit", "FftMtf", {**limit, "ShowDiffractionLimit": True}))
    return without_skipped(analyses, sampling)


def geometric_mtf_analysis(
    sampling: dict[str, Any], one: dict[str, Any]
) -> tuple[str, str, dict[str, Any]]:
    """Zemax's Geometric MTF of one beam: (file name, Zemax's name, settings).

    A ray-count transform: the method RayCrafter's diffraction MTF is nearest where the spot is
    many Airy radii (evaluation #86, raycrafter #176), and RayCrafter's own geometric MTF (raycrafter
    #551, #560). ``geometric_mtf`` is ``true`` (Zemax's own settings, to the design's
    ``mtf_max_per_mm``) or a dictionary that sets them: ``max_per_mm`` (else the design's),
    ``sample_size`` (the pupil's rays, e.g. ``"S_128x128"``) and
    ``multiply_by_diffraction_limit`` (Zemax's "Multiply by diffraction limit", which RayCrafter's
    geometric MTF always applies). ``SampleSize`` and ``MultiplyByDiffractionLimit`` are the ZOS-API
    names believed right (not yet run in Zemax, 2026-12-23); a name the analysis lacks stops that
    analysis with an error (``zemax_windows.set_setting``), so none is skipped unseen.
    """
    plan = sampling["geometric_mtf"]
    plan = plan if isinstance(plan, dict) else {}
    values = {**one, "MaximumFrequency": plan.get("max_per_mm", sampling["mtf_max_per_mm"])}
    if "sample_size" in plan:
        values["SampleSize"] = plan["sample_size"]
    if "multiply_by_diffraction_limit" in plan:
        values["MultiplyByDiffractionLimit"] = bool(plan["multiply_by_diffraction_limit"])
    return ("geometric_mtf", "GeometricMtf", values)


def huygens_mtf_grid(sampling: dict[str, Any], field: int) -> tuple[str, str, float]:
    """The pupil sampling, image sampling and image pixel (um) of a field's Huygens MTF.

    The sampling defaults to the Huygens PSF's (``huygens_pupil``, ``huygens_image``);
    ``huygens_mtf_pupil`` and ``huygens_mtf_image`` set the MTF's own, so that a larger image
    for the MTF leaves the PSF (and the Strehl ratio read from it) as it was. The pixel is that
    of Nyquist at ``mtf_max_per_mm`` unless ``huygens_mtf_image_delta_um`` says otherwise (a
    number or one for each field).
    """
    nyquist_delta_um = 1000.0 / (2.0 * sampling["mtf_max_per_mm"])
    return (
        sampling.get("huygens_mtf_pupil", sampling["huygens_pupil"]),
        sampling.get("huygens_mtf_image", sampling["huygens_image"]),
        for_field(sampling.get("huygens_mtf_image_delta_um", nyquist_delta_um), field),
    )


def huygens_mtf_window_um(sampling: dict[str, Any], field: int) -> tuple[float, float]:
    """The image window (um) a field's Huygens MTF is made on, and its frequency step
    (cycles/mm): the MTF is the transform of the PSF on that window, so it has a value every
    ``1 / window`` and sees nothing of light beyond the window."""
    _, image, delta_um = huygens_mtf_grid(sampling, field)
    pixels = int(image.removeprefix("S_").split("x")[0])
    window_um = pixels * delta_um
    return window_um, 1000.0 / window_um


def huygens_mtf_analysis(
    sampling: dict[str, Any], one: dict[str, Any], field: int
) -> tuple[str, str, dict[str, Any]]:
    """Zemax's Huygens MTF, which makes no assumption that the pupil index is linear in the
    direction cosine (evaluation #86), as ``huygens_mtf.txt`` and ``huygens_mtf_curves.csv``.

    It is asked for where Zemax's FFT MTF is itself an approximation: a design whose own rays
    depart from a plane in (px, py) by over 0.005 (``zemax_reference.pupil_mapping_residual``).
    Its grid is ``huygens_mtf_grid``.
    """
    pupil, image, delta = huygens_mtf_grid(sampling, field)
    return (
        "huygens_mtf",
        "HuygensMtf",
        {
            **one,
            "PupilSampleSize": pupil,
            "ImageSampleSize": image,
            "ImageDelta": delta,
            "MaximumFrequency": sampling["mtf_max_per_mm"],
        },
    )


def fft_psf_analysis(
    sampling: dict[str, Any], one: dict[str, Any]
) -> tuple[str, str, dict[str, Any]]:
    """Zemax's FFT PSF, built from the wavefront map. Its text prints no Strehl ratio and says the
    values are not normalised; ``zemax_reference.fft_psf_peak`` reads the grid's largest value.

    ``sampling.fft_psf`` is true (pupil and image samplings are ``fft_pupil``) or a dictionary
    with ``pupil`` and ``image`` samplings (Zemax's ``S_256x256`` names); the image sampling must
    not be smaller than the pupil's. The image delta is left to Zemax.
    """
    asked = sampling["fft_psf"] if isinstance(sampling["fft_psf"], dict) else {}
    pupil = asked.get("pupil", sampling["fft_pupil"])
    image = asked.get("image", pupil)
    # The FFT PSF's samplings are Zemax's PsfSampling (PsfS_256x256), not SampleSizes (S_256x256).
    return (
        "fft_psf",
        "FftPsf",
        {**one, "SampleSize": psf_sampling(pupil), "OutputSize": psf_sampling(image)},
    )


def psf_sampling(name: str) -> str:
    """Zemax's PsfSampling name for a SampleSizes name: ``S_256x256`` -> ``PsfS_256x256``."""
    return name if name.startswith("PsfS_") else "Psf" + name


RMS_METHODS = ("GaussQuad", "RectArray")  # members of ZOSAPI's RMS ``Method`` (ZOSPy 2.2.0 stubs)


def rms_settings(sampling: dict[str, Any]) -> dict[str, Any]:
    """How every RMS is worked out: about the centroid, by Gaussian quadrature unless
    ``sampling.rms_method`` says ``RectArray``.

    Gaussian quadrature traces the whole pupil, stopped rays included, so one ray Zemax cannot
    trace makes the operand 0 and aborts RMSField (evaluation #294, objective_olympus_*); the
    rectangular array is Zemax's recommended method for a vignetted pupil.

    Raises
    ------
    SystemExit
        If ``rms_method`` is not one of ``RMS_METHODS``.
    """
    method = sampling.get("rms_method", "GaussQuad")
    if method not in RMS_METHODS:
        raise SystemExit(f"rms_method: {method!r} is not one of {RMS_METHODS}.")
    return {
        "Wavelength": wavelength_number(sampling),
        "RayDensity": "RayDens_12",
        "Method": method,
        "ReferTo": "Centroid",
    }


def focus_analyses(sampling: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    """RMS spot and RMS wavefront through focus, for the beams of the system as it is."""
    focus = {
        **rms_settings(sampling),
        "FocusDensity": "FocusDens_50",
        "MinimumFocus": -sampling["focus_range_mm"],
        "MaximumFocus": sampling["focus_range_mm"],
    }
    return [
        ("rms_spot_vs_focus", "RMSFocus", {**focus, "Data": "SpotRadius"}),
        ("rms_wavefront_vs_focus", "RMSFocus", {**focus, "Data": "Wavefront"}),
    ]


def field_analyses(sampling: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    """The analyses that scan the fields: (file name, Zemax's name, settings)."""
    wave = {"Wavelength": wavelength_number(sampling)}
    sweep = {
        **rms_settings(sampling),
        "FieldDensity": "FieldDens_20",
        "Orientation": "Plus_Y",
    }
    analyses = [
        (
            "field_curvature_distortion_f_tan",
            "FieldCurvatureAndDistortion",
            {**wave, "Distortion": "F_TanTheta"},
        ),
        (
            "field_curvature_distortion_f_theta",
            "FieldCurvatureAndDistortion",
            {**wave, "Distortion": "F_Theta"},
        ),
        ("grid_distortion", "GridDistortion", {**wave}),
        ("rms_spot_vs_field", "RMSField", {**sweep, "Data": "SpotRadius"}),
        ("rms_wavefront_vs_field", "RMSField", {**sweep, "Data": "Wavefront"}),
        ("strehl_vs_field", "RMSField", {**sweep, "Data": "StrehlRation"}),  # Zemax's spelling
        focus_analyses(sampling)[0],
        ("seidel", "SeidelCoefficients", {**wave}),
    ]
    if "relative_illumination" in sampling:
        values = {**wave, **sampling["relative_illumination"]}
        analyses.append(("relative_illumination", "RelativeIllumination", values))
    return without_skipped(analyses, sampling)


def print_light_guide_plan(entry: dict[str, Any]) -> None:
    """Say what a light guide's step does (``--list``)."""
    print("    the file as it is: system.json, prescription, saved_by_zemax.zmx; no field analyses")
    print(
        f"    light_guide_rays: {entry['rays']} rays of {entry['file']} (SHA-256 "
        f"{entry['sha256'][:12]}...) traced by a direct batch ray trace (CreateDirectUnpol) from "
        "surface 0 to the image surface, in chunks, ray aiming off; a ray with an error is traced "
        "to each surface to find where. Written as light_guide_rays_traced.npz and "
        "light_guide_rays_run.json, to be counted on a "
        f"{entry['detector_diameter_mm']:g} mm detector by the comparison"
    )


def print_evaluation_plane_plan(name: str, settings: dict[str, Any]) -> None:
    """Say what the evaluation plane's two systems do (``--list``)."""
    plane = settings["evaluation_plane"]
    where = (
        f"a dummy surface {plane['distance_mm']:.4f} mm behind surface {plane['after_surface']} "
        f"(z = {plane['z_mm']:.4f} mm)"
    )
    if name == EVALUATION_PLANE:
        print(f"    {where}, the image moved to it (the surfaces between deleted): ", end="")
        print("everything done for as_exported")
    else:
        print(f"    {where}, the whole system kept; rays traced to it, and ", end="")
        print(", ".join(a[0] for a in plane_beam_analyses(settings["sampling"], 1, 1)))


def plane_beam_analyses(
    sampling: dict[str, Any], field: int, surface: int
) -> list[tuple[str, str, dict[str, Any]]]:
    """The analyses of one beam at a surface that is not the image, in the whole system: those
    whose ZOS-API settings have a ``Surface`` (Wavefront Map, FFT MTF, FFT PSF)."""
    one = {"Field": field, "Wavelength": wavelength_number(sampling), "Surface": surface}
    analyses = [
        ("wavefront_map", "WavefrontMap", {**one, "Sampling": sampling["wavefront_map"]}),
        (
            "fft_mtf",
            "FftMtf",
            {
                **one,
                "SampleSize": sampling["fft_pupil"],
                "MaximumFrequency": sampling["mtf_max_per_mm"],
            },
        ),
        fft_psf_analysis({**sampling, "fft_psf": sampling.get("fft_psf") or True}, one),
    ]
    return without_skipped(analyses, sampling)


def fields_set_text(own_fields: dict[str, Any]) -> str:
    """The line of the plan that says which fields ``set_fields`` gives the file in Zemax
    (``make_zemax_reference.set_own_fields``)."""
    listed = ", ".join(f"{float(value):g}" for value in own_fields["fields_y"])
    unit = FIELD_UNITS[own_fields["field_type"]]
    added = (
        "; those the file lacks are added"
        if own_fields.get("add_missing_fields")
        else "; the file must have as many"
    )
    return (
        f"  fields set through Zemax to {listed} {unit} on every load (set_fields): the file's "
        f"own fields are given these values in place{added}"
    )


def list_plan(design_dir: Path, settings: dict[str, Any]) -> None:
    """Print what would be done, without Zemax."""
    print(f"{design_dir.name}: {settings['zmx']} -> {design_dir / OUTPUT_FOLDER}")
    if "zar" in settings:
        print(
            f"  unpacked from {settings['zar']}; Zemax installs its black boxes; their SHA-256 is recorded"
        )
    elif "zbb" in settings:
        print(
            f"  vendor's loose files {settings['zmx']}, {settings['zbb']}"
            + (f", {settings['zda']}" if "zda" in settings else "")
            + ": copied to a temporary folder; the box is placed in Zemax's BlackBoxes folder "
            "unless one of that name is there (then it must be the same); SHA-256 recorded"
        )
    if "replaced_glass" in settings:
        plan = settings["replaced_glass"]
        print(
            f"  glass {plan['from']} on surfaces {plan['surfaces']} replaced by a model glass "
            f"(nd {plan['nd']}, Vd {plan['vd']}, dPgF {plan['dpgf']}), read back: {plan['reason']}"
        )
    if settings.get("own_fields", {}).get("set_fields"):
        print(fields_set_text(settings["own_fields"]))
    sampling = settings["sampling"]
    reason = pending_reason(design_dir)
    if reason:
        print(f"  why: {reason}")
    integral = huygens_integral_member(sampling)
    if integral:
        print(
            f"  Huygens integral set through Zemax to {integral} on every load (System Explorer, "
            "Advanced), read back, then Zemax's own status"
        )
    if sampling.get("sagittal_fan_points"):
        print(f"  sagittal fan: {sampling['sagittal_fan_points']} rays at each field")
    if sampling.get("rays_at_paraxial_surface"):
        print(
            "  rays at each Paraxial surface: position, direction before and after, and the "
            "optical path to it and through it, for the pupil points of rays_at_image.csv"
        )
    if settings.get("extra_fields"):
        extra = settings["extra_fields"]
        print(
            f"  extra fields {', '.join(f'{v:g}' for v in extra['fields_y'])} (not added to the "
            "file): the numbers and rays of each, as extra_fields.csv and "
            "rays_at_image_extra_fields.csv"
        )
    for entry in settings.get("footprint", []):
        print(
            f"  footprint diagram at surface {entry['surface']} ({entry['label']}): Zemax's "
            "Footprint Diagram text and the rim rays traced to it, in as_exported or own_fields"
        )
    if settings.get("glass_catalogues_added"):
        print("  glass catalogues added:", ", ".join(settings["glass_catalogues_added"]))
    for name in planned_systems(settings):
        print(f"  {name}")
        if name.startswith(RAY_AIMING):
            print(f"    ray aiming set to {name.removeprefix(RAY_AIMING)} through Zemax: ", end="")
            print("everything done for own_fields")
            continue
        if name == FLOAT_BY_STOP:
            print('    aperture type "Float By Stop Size": prescription, first-order numbers')
            continue
        if name == PARAXIAL_OPD_MODE_0:
            print("    every Paraxial surface set to OPD mode 0 through Zemax: ", end="")
            print("everything done for as_exported")
            continue
        if name == "as_exported" and LIGHT_GUIDE_RAYS in settings:
            print_light_guide_plan(settings[LIGHT_GUIDE_RAYS])
            continue
        if name == EACH_CONFIGURATION:
            expected = settings["as_exported"].get("configurations", "every")
            print(
                f"    each of the file's {expected} configurations (scan positions) in turn: "
                "numbers and rays of each field (configurations.csv, rays_at_image.csv) and "
                "configuration_<n>/field_<angle>_<unit>/:",
                ", ".join(a[0] for a in beam_analyses(sampling, 1)),
            )
            continue
        if name == EACH_AFOCAL_CONFIGURATION:
            expected = settings["own_fields"].get("configurations", "every")
            print(
                f"    each of the file's {expected} configurations in turn with Afocal Image Space "
                "ticked: numbers and rays of each field (configurations.csv, rays_at_image.csv) "
                "and configuration_<n>/field_<angle>_<unit>/:",
                ", ".join(a[0] for a in beam_analyses(sampling, 1)),
            )
            continue
        if name == EACH_OWN_CONFIGURATION:
            expected = settings["own_fields"].get("configurations", "every")
            print(
                f"    each of the file's {expected} configurations in turn, the system read back "
                "in each (configuration_<n>/system.json), and the numbers and rays of its own "
                "fields (configurations.csv, rays_at_image.csv)"
                + (
                    ""
                    if is_black_box(settings)
                    else "; the file as Zemax saves it (saved_by_zemax.zmx)"
                )
            )
            continue
        if name == QUICK_FOCUS:
            print("    Quick Focus (spot size radial, centroid): thickness, first-order numbers")
            continue
        if name == FINITE_OBJECT:
            plan = finite_object_plan(settings)
            print(
                f"    the file at its own fields with the object {plan['distance_mm']:g} mm away "
                f"and ray aiming {', '.join(plan['ray_aiming'])} (one system each, set through "
                "Zemax, each followed by Zemax's own status and a chief-ray trace): "
                f"{FINITE_OBJECT}/ (or alone, on a design already run: --only {FINITE_OBJECT}). "
                "Not yet run in Zemax"
            )
            continue
        if name == STOP_ON_GALVO:
            plan = stop_on_galvo_plan(settings)
            print(
                f"    the galvo scan with a flat image and the stop on surface "
                f"{plan['stop_surface']} (set through Zemax, followed by Zemax's own status and a "
                f"chief-ray trace), every configuration: {STOP_ON_GALVO}/ (or alone, on a design "
                f"already run: --only {STOP_ON_GALVO}). Not yet run in Zemax"
            )
            continue
        if name == TANGENT_PLANE_IMAGE:
            plan = settings[TANGENT_PLANE_IMAGE]
            fields = ", ".join(str(plane["field"]) for plane in plan["planes"])
            print(
                f"    a test: the image made its tangent plane at the chief ray of field {fields} "
                "(a coordinate break and a flat image, each change checked by Zemax), FFT and "
                f"Huygens MTF and Huygens PSF there and at field {plan.get('control_fields')} as "
                f"it is: {TANGENT_PLANE_IMAGE}/ (--only {TANGENT_PLANE_IMAGE}). Not yet run in Zemax"
            )
            continue
        if name == RELATIVE_ILLUMINATION:
            plan = relative_illumination_plan(settings)
            print(
                "    Zemax's Relative Illumination, the axis to the largest field in "
                f"{plan['field_density']} steps, at ray densities "
                f"{', '.join(str(n) for n in plan['ray_densities'])}: {RELATIVE_ILLUMINATION}/ "
                f"(or alone, on a design already run: --only {RELATIVE_ILLUMINATION}). Not yet "
                "run in Zemax"
            )
            continue
        if name == HUYGENS_DEFOCUS:
            plan = huygens_defocus_plan(settings)
            print(
                f"    Huygens PSF of field {plan['field']} ({plan['huygens_pupil']} pupil, "
                f"{plan['huygens_image']} image) with the image moved by "
                f"{', '.join(f'{each:+g}' for each in plan['defocus_mm'])} mm, for each of "
                f"{', '.join(plan['variants'])}: {HUYGENS_DEFOCUS}/ (or alone, on a design "
                f"already run: --only {HUYGENS_DEFOCUS})"
            )
            continue
        if name == POP:
            pop = settings[POP]
            print(
                f"    Physical Optics Propagation of a uniform beam from the entrance pupil to the "
                f"image, fields {', '.join(str(n) for n in pop['fields'])}, "
                f"{pop.get('sampling', 1024)} points across"
                + (
                    f", start array {pop['array_width_pupil_diameters']:g} pupil diameters wide"
                    if pop.get("array_width_pupil_diameters")
                    else ""
                )
                + ": pop/field_<n>_irradiance.csv.gz (or alone, on a design already run: --only pop)"
            )
            continue
        if name == IMAGE_SIMULATION:
            chosen = settings[IMAGE_SIMULATION].get("analyses", "all three")
            print(
                f"    a chessboard through the file as it is ({chosen}: Geometric Image "
                "Analysis, Image Simulation geometric and diffraction), primary wavelength: "
                "image_simulation/ (or alone, on a design already run: --only image_simulation)"
            )
            for analysis, given in settings[IMAGE_SIMULATION].get("settings", {}).items():
                print(f"      {analysis}: " + ", ".join(f"{k} {v}" for k, v in given.items()))
            continue
        if name == POLARISATION:
            plan = settings[POLARISATION]
            change = "a Jones Matrix surface" if "jones" in plan else "coated mirrors"
            if not {"jones", "mirror_coating"} & set(plan):
                change = "no change to the file"
            print(
                f"    the central ray's polarisation, in linear light at {plan['launches_deg']} "
                f"degrees, with {change}: polarisation/ (or alone, on a design already run: "
                "--only polarisation)"
            )
            continue
        if name == SPIDER:
            spider = settings[SPIDER]
            steps = spider.get("pupil_grid_steps", 600)
            print(
                f"    the spider on surface {spider['surface']}: the on-axis beam as a grid of "
                f"{steps} rays across, the share reaching the image, and "
                f"{len(spider.get('probes', []))} single rays aimed either side of a vane's edge: "
                "spider/ (or alone, on a design already run: --only spider). Not yet run in Zemax"
            )
            continue
        if name == SECTIONS:
            print(
                "    each section's (x-z and y-z) effective and back focal lengths at each "
                "wavelength, by a paraxial and a near-axis real ray, and EFLX / EFLY: sections/ "
                "(or alone, on a design already run: --only sections). Not yet run in Zemax"
            )
            continue
        if name == CHROMATIC:
            print(
                "    each wavelength's first-order and on-axis beam numbers, AXCL of every pair, "
                "Chromatic Focal Shift: chromatic/ (or alone, on a design already run: "
                "--only chromatic). Not yet run in Zemax"
            )
            continue
        if name == OPTIMISE:
            optimise = settings[OPTIMISE]
            radii = optimise.get("radius_surfaces")
            varied = f"radii of surfaces {radii}" if radii else "radii"
            if optimise.get("asphere_terms"):
                varied += f", asphere terms {optimise['asphere_terms']} ([surface, Par])"
            pair = optimise.get("same_focus_wavelengths")
            focus = f", wavelengths {pair} at one focus" if pair else ""
            limits = optimise.get("boundaries")
            focus += f", {optimise.get('rings', 6)} rings"
            focus += f", thickness limits {limits}" if limits else ", no thickness limits"
            print(
                f"    Zemax's local optimiser from the file as exported, for "
                f"{', '.join(optimise.get('criteria', ['spot']))}: {varied} and image distance "
                f"varied, EFFL held at {optimise.get('focal_length_mm')} mm{focus}: optimise/ "
                "(or alone, on a design already run: --only optimise)"
            )
            continue
        if name == PROBE:
            probe = settings[PROBE]
            convert = probe.get("convert")
            converted = (
                f", and on {convert['file']} with surface {convert['surface']} made a "
                f"{convert['type']} surface (saved as probe/converted.zmx)"
                if convert
                else ""
            )
            print(
                f"    the chief ray at surfaces {probe['surfaces']} and the rays stopped, on "
                f"each of {', '.join(probe['files'])}{converted}: probe/ (or alone, on a design "
                "already run: --only probe). Not yet run in Zemax"
            )
            continue
        if name == PERTURBED:
            print(
                f"    on each of {', '.join(settings[PERTURBED]['files'])}: rays, RMS spot and "
                "wavefront, then Quick Focus on the wavefront: perturbed/ (or alone, on a design "
                "already run: --only perturbed). Not yet run in Zemax"
            )
            continue
        if name in (TOLERANCING, TOLERANCING_BUILDS):
            from evaluation_tools.from_zemax.zemax_tolerancing import plan_text

            print(plan_text(settings, name))
            continue
        if name == ZEMAX_TOLERANCER:
            from evaluation_tools.from_zemax.zemax_tolerancer import plan_text as tolerancer_text

            print(tolerancer_text(settings))
            continue
        if name == MTF_REFERENCE:
            fields = ", ".join(str(field) for field in settings[MTF_REFERENCE]["fields"])
            print(
                f"    Huygens MTF and FFT MTF on a {settings[MTF_REFERENCE]['fft_pupil']} pupil of "
                f"field {fields}: mtf_reference/ (or alone, on a design already run: --only "
                "mtf_reference). Not yet run in Zemax"
            )
            continue
        if name == LIGHT_SHEET:
            print(
                f"    POP of field 1 on each of {', '.join(settings[LIGHT_SHEET]['files'])}: "
                "light_sheet/ (or alone, on a design already run: --only light_sheet). Not yet "
                "run in Zemax"
            )
            continue
        if name in (EVALUATION_PLANE, EVALUATION_PLANE_WHOLE):
            print_evaluation_plane_plan(name, settings)
            continue
        if name == SET_APODIZATION:
            print("    apodization set to", settings["as_exported"]["apodization"], end="")
            print(": everything done for as_exported")
            continue
        if name.startswith("as_authored"):
            print("    numbers, rays and surfaces: every configuration")
            values, unit = settings["as_authored"]["detailed_angles_deg"], "deg"
        else:
            print("    scans:", ", ".join(a[0] for a in field_analyses(sampling)))
            if name in ("own_fields", "own_fields_afocal", "as_exported"):
                own = settings[name.removesuffix("_afocal")]
                values, unit = own["fields_y"], FIELD_UNITS[own["field_type"]]
            else:
                values, unit = settings["field_sweep"]["fields_y_deg"], "deg"
        print("    at", ", ".join(f"{value:g}" for value in values), f"{unit}:", end=" ")
        print(", ".join(a[0] for a in beam_analyses(sampling, 1)))
    if "as_exported" in settings and has_spliced_box(settings):
        print("  no saved_by_zemax.zmx: the file Zemax is given holds the vendor's black box")
    elif "as_exported" in settings:
        print("  as_exported/saved_by_zemax.zmx: the export as Zemax writes it")
    if "index_wavelengths_um" in settings:
        listed = ", ".join(f"{value:g}" for value in settings["index_wavelengths_um"])
        print(f"  glass indices at {listed} um")
