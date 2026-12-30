# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Run Zemax on a design and write ``Zemax_reference_output/``, the same way for every design.

Run by a person on the Windows PC that has OpticStudio (see ``RUN_ZEMAX.md`` in this folder)::

    uv run make_zemax_reference.py --check                    # connect, print versions, stop
    uv run make_zemax_reference.py twinkle_scan_lens --list   # what it would do (no Zemax needed)
    uv run make_zemax_reference.py twinkle_scan_lens          # the real run
    uv run make_zemax_reference.py --pending                  # every design not yet run

What to do for a design is in its ``zemax_analyses.json``; why is in ``zemax_analyses.md``.

A design is analysed as one or more *systems*, each in a folder of its own. Designs made in Zemax
(``designs/from_zemax/``) have one or more of:

``as_authored``
    The file exactly as it is, in every one of its configurations.
``as_authored_flat_image``
    As ``as_authored``, with a flat image surface.
``field_sweep``
    The same lenses, with the galvo straight and the beam tilted by Zemax fields instead, so that
    Zemax's field analyses (field curvature, distortion, RMS against field) have fields to scan.
``field_sweep_flat_image``
    As ``field_sweep``, with a flat image surface.
``own_fields``
    For a file that has fields of its own: untouched, at those fields. Where
    ``own_fields.set_fields`` asks, the file's fields are given the values of ``fields_y`` first
    (``set_own_fields``), and where ``own_fields.add_missing_fields`` also asks, those the file
    lacks are added; otherwise ``fields_y`` is only checked.
``own_fields_configurations``
    Where asked for (``own_fields.also_each_configuration``), the file in each of its own
    configurations in turn, the whole system read back in each, and the file as Zemax saves it:
    ``zemax_configurations.py``, raycrafter #524.
``own_fields_afocal``
    As ``own_fields``, with "Afocal Image Space" ticked, so that the wavefront of a nearly
    collimated output is measured from a plane.
``own_fields_afocal_configurations``
    Where both are asked for (``also_afocal`` and ``also_each_configuration``): the file with "Afocal
    Image Space" ticked in each of its configurations, with every analysis window of each beam
    (``zemax_configurations.trace_each_configuration``, raycrafter #596).
``own_fields_ray_aiming_off``, ``_paraxial``, ``_real``
    Where asked for (``own_fields.also_ray_aiming``): as ``own_fields``, with Zemax's ray aiming set
    through Zemax and the system saved as ``system.zmx`` (raycrafter #204). ``surfaces.csv`` of
    every system has the paraxial marginal ray's height at each surface (operand PARY) beside the
    real rays' reach.

Added to a design already run (``--only <step>``, like ``pop``), where its settings ask:

``finite_object/``
    The file at its own fields with the object at a finite distance and each ray aiming setting in
    turn (``zemax_variants.py``, raycrafter #572).
``stop_on_galvo/``
    The galvo scan with a flat image and the stop on the galvo mirror (evaluation #269).
``tolerancing/``
    Copies of the design with one build error each, their RMS wavefront through focus at
    RayCrafter's tolerancing field points (``zemax_tolerancing.py``, raycrafter #257); done with
    the first run of a new design too.
``tolerancing_builds/``
    The same for whole builds (every error at once) and for a design whose light is sent back
    through its lenses (``from_raycrafter/tolerancing_builds.py``, raycrafter #257, stage B).
``zemax_tolerancer/``
    Zemax's own sensitivity table for a few errors of one lens, the image distance the
    compensator (``zemax_tolerancer.py``, raycrafter #257, stage B).
``tangent_plane_image/``
    A curved image replaced, field by field, by its tangent plane at the chief ray (a coordinate
    break and a flat image), with Zemax's two MTFs and its Huygens PSF there
    (``zemax_tangent_plane.py``, evaluation #264). A test, not a reference.

``finite_object``, ``stop_on_galvo``, ``tangent_plane_image`` and ``sampling.huygens_integral``
(the Huygens integral set through Zemax on every load, evaluation #288) read Zemax's own status
after the change and stop that step if it is not Okay.

Designs made in RayCrafter (``designs/from_raycrafter/``) have:

``as_exported``
    The ``.zmx`` RayCrafter exported, untouched, at its own fields (angles or object heights).
    Nothing is run unless the file fits the record of its export (``export_record.py``).
``as_exported_float_by_stop_size``
    Where asked for, the same with the aperture type "Float By Stop Size": first-order numbers.
``as_exported_set_apodization``
    Where asked for, the same with the design's apodization set through Zemax itself.
``as_exported_quick_focus``
    Where asked for, the same after Zemax's Quick Focus: where Zemax puts the focus.
``as_exported_paraxial_opd_mode_0``
    Where asked for, the same with every Paraxial surface set to OPD mode 0 (the export writes
    mode 1, "integrates the actual phase"): raycrafter #217.
``as_exported_configurations``
    Where asked for, the same in each of the file's configurations in turn (a scanning mirror
    part way along the path, one configuration per scan position): ``zemax_configurations.py``,
    raycrafter #387.

A design with a light guide (a fibre end, raycrafter #330) has a ``light_guide_rays`` entry in
its settings, and its ``as_exported`` has no field analyses, as they mean nothing for a guide.
Instead every ray of a committed ray set, made from the definition of the source, is traced from
the guide's face to the image by the batch ray trace and written raw (``zemax_light_guide.py``).

``as_exported/saved_by_zemax.zmx`` is the export as Zemax writes it again, unchanged (not for a
bench with a vendor's black box spliced in: it would hold the vendor's surfaces).

Black-box lenses (``designs/blackbox/``) are vendor files analysed at their ``own_fields``. Their
lens file is in the vendor's archive (``zar``) or a loose download (``zbb``), neither in git: it is
unpacked or copied and its black box is given to Zemax first (``zemax_archive.py``), and
``run.json`` records which files and which box.

The changed systems are saved as ``system.zmx``: that file, not a copy of the change, is what
Optiland and RayCrafter load.

This script only asks Zemax for numbers. It imports neither Optiland nor RayCrafter. Every step
is tried on its own: one that fails is logged and the run goes on.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import logging
import math
import shutil
import sys
import tempfile
import time
import traceback
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation_tools.blackbox.prepare_box import Probe, unfold_before_box  # noqa: E402
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE  # noqa: E402
from evaluation_tools.from_zemax import zemax_box_check  # noqa: E402
from evaluation_tools.from_zemax import zemax_inserted_surfaces as inserted_surfaces  # noqa: E402
from evaluation_tools.from_zemax.duplicate_fields import (  # noqa: E402
    distinct_field_numbers,
    skipped_duplicates,
)
from evaluation_tools.from_zemax.zemax_archive import (  # noqa: E402
    has_spliced_box,
    is_black_box,
    opened_lens_file,
    vendor_file_problem,
)
from evaluation_tools.from_zemax.zemax_chromatic import do_chromatic  # noqa: E402
from evaluation_tools.from_zemax.zemax_configurations import (  # noqa: E402
    read_back_each_configuration,
    trace_each_configuration,
)
from evaluation_tools.from_zemax.zemax_evaluation_plane import (  # noqa: E402
    cut_off_at,
    insert_plane_surface,
    plane_field_analyses,
    set_afocal,
    trace_plane_rays,
)
from evaluation_tools.from_zemax.zemax_footprint import trace_footprints  # noqa: E402
from evaluation_tools.from_zemax.zemax_glass import (  # noqa: E402
    ignored_surfaces,
    write_glass_indices,
)
from evaluation_tools.from_zemax.zemax_huygens_defocus import do_huygens_defocus  # noqa: E402
from evaluation_tools.from_zemax.zemax_image_simulation import (  # noqa: E402
    do_image_simulation,
    image_simulation_plan,
)
from evaluation_tools.from_zemax.zemax_light_guide import (  # noqa: E402
    trace_light_guide_rays,
)
from evaluation_tools.from_zemax.zemax_light_sheet import do_light_sheet  # noqa: E402
from evaluation_tools.from_zemax.zemax_mtf_reference import do_mtf_reference  # noqa: E402
from evaluation_tools.from_zemax.zemax_optimise import do_optimise, optimise_plan  # noqa: E402
from evaluation_tools.from_zemax.zemax_perturbed import do_perturbed  # noqa: E402
from evaluation_tools.from_zemax.zemax_polarisation import (  # noqa: E402
    do_polarisation,
    polarisation_plan,
)
from evaluation_tools.from_zemax.zemax_pop import do_pop, pop_plan  # noqa: E402
from evaluation_tools.from_zemax.zemax_probe import do_probe  # noqa: E402
from evaluation_tools.from_zemax.zemax_rays import (  # noqa: E402
    beam_numbers,
    check_same_ray,
    extent,
    rays_at_surface,
    sagittal_fan,
    trace_pupil,
)
from evaluation_tools.from_zemax.zemax_relative_illumination import (  # noqa: E402
    do_relative_illumination,
)
from evaluation_tools.from_zemax.zemax_sections import do_sections  # noqa: E402
from evaluation_tools.from_zemax.zemax_settings import (  # noqa: E402
    CHROMATIC,
    EACH_AFOCAL_CONFIGURATION,
    EACH_CONFIGURATION,
    EACH_OWN_CONFIGURATION,
    EVALUATION_PLANE,
    EVALUATION_PLANE_WHOLE,
    FIELD_UNITS,
    FINITE_OBJECT,
    FLOAT_BY_STOP,
    HUYGENS_DEFOCUS,
    IMAGE_SIMULATION,
    LIGHT_GUIDE_RAYS,
    LIGHT_SHEET,
    MTF_REFERENCE,
    OPTIMISE,
    OUTPUT_FOLDER,
    PARAXIAL_OPD_MODE_0,
    PERTURBED,
    POLARISATION,
    POP,
    PROBE,
    QUICK_FOCUS,
    RAY_AIMING,
    RELATIVE_ILLUMINATION,
    SECTIONS,
    SET_APODIZATION,
    SPIDER,
    STOP_ON_GALVO,
    TANGENT_PLANE_IMAGE,
    TOLERANCING,
    TOLERANCING_BUILDS,
    ZEMAX_TOLERANCER,
    angle_label,
    beam_analyses,
    chosen_configurations,
    designs_without_layouts,
    field_analyses,
    find_design,
    list_plan,
    load_settings,
    pending_designs,
    planned_systems,
    set_old_run_aside,
    set_old_step_aside,
    stop_on_galvo_plan,
    wavelength_number,
)
from evaluation_tools.from_zemax.zemax_spider import do_spider, spider_plan  # noqa: E402
from evaluation_tools.from_zemax.zemax_tangent_plane import (  # noqa: E402
    do_tangent_plane_image,
)
from evaluation_tools.from_zemax.zemax_tolerancer import do_zemax_tolerancer  # noqa: E402
from evaluation_tools.from_zemax.zemax_tolerancing import do_tolerancing  # noqa: E402
from evaluation_tools.from_zemax.zemax_variants import (  # noqa: E402
    do_finite_object,
    move_stop,
    set_huygens_integral,
)
from evaluation_tools.from_zemax.zemax_windows import (  # noqa: E402
    plain,
    run_analysis,
    write_analyses,
)
from evaluation_tools.replaced_runs import remove_if_in_git  # noqa: E402

LOG = logging.getLogger("make_zemax_reference")


FIELD_SCAN_POINTS = 21  # from the axis to the largest field
EXTENT_COLUMNS = ["rays", "vignetted", "max_radius_mm", "x_min_mm", "x_max_mm", "y_min_mm"]
EXTENT_COLUMNS.append("y_max_mm")
CHIEF_COLUMNS = ["chief_X", "chief_Y", "chief_L", "chief_M", "chief_N"]  # trace columns
# What the editor shows as the material where there is no glass ("-": coordinate breaks).
NOT_GLASSES = ("", "-", None, "MIRROR")


def numbered_fields(system: dict[str, Any]) -> list[tuple[int, tuple[float, float, float, float]]]:
    """``(file's field number, (x, y, Hx, Hy))`` of each distinct field.

    A field that repeats an earlier one (same x and y, hence same type) is left out: Rob's
    decision, see ``duplicate_fields``. The number stays the file's, as Zemax's field analyses
    are asked for by it. Normalisation is by the largest field of the whole file.
    """
    fields = normalised_fields(system)
    kept = distinct_field_numbers([(f["x"], f["y"]) for f in system["fields"]])
    return [(number, fields[number - 1]) for number in kept]


# --------------------------------------------------------------------------------------------
# Plain helpers (no Zemax)
# --------------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------------
# One run: the connection, the output folder, and what failed
# --------------------------------------------------------------------------------------------


class Run:
    """The connection to Zemax, where files go, what was written and what failed.

    Parameters
    ----------
    zos, oss
        ZOSPy's connection and optical system.
    output : pathlib.Path
        The folder to write in: a temporary one, copied to the design at the end (Dropbox holds
        new files open, so a file Zemax has just written there cannot be written again).
    settings : dict
        The design's settings.
    """

    def __init__(self, zos: Any, oss: Any, output: Path, settings: dict[str, Any]) -> None:
        self.zos, self.oss, self.output, self.settings = zos, oss, output, settings
        self.wavelength = wavelength_number(settings["sampling"])
        self.failed: list[str] = []
        self.warnings: list[str] = []
        self.written: list[str] = []
        self.duplicate_fields_skipped: list[dict[str, Any]] = []
        # What a step adds to ``run.json`` (a light guide's ray set: its SHA-256 and count)
        self.record: dict[str, Any] = {}

    def attempt(self, step: str, function: Callable[[], Any]) -> Any:
        """Run ``function``; on failure log the traceback, note ``step`` and return None."""
        try:
            return function()
        except Exception:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
            LOG.error("FAILED %s", step)
            LOG.debug("%s", traceback.format_exc())  # run.log only
            self.failed.append(step)
            return None

    def warn(self, message: str) -> None:
        """Log a warning and keep it for ``run.json``."""
        LOG.warning("WARNING %s", message)
        self.warnings.append(message)

    def path(self, relative: str) -> Path:
        """A path in the output folder, its folder made; noted as written."""
        path = self.output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if relative not in self.written:
            self.written.append(relative)
        return path

    def write_json(self, relative: str, content: Any) -> None:
        """Write ``content`` as JSON."""
        text = json.dumps(content, indent=1, default=str) + "\n"
        self.path(relative).write_text(text, encoding="utf-8")

    def write_csv(self, relative: str, rows: list[dict[str, Any]]) -> None:
        """Write rows (dictionaries with the same keys) as CSV."""
        if not rows:
            raise ValueError(f"no rows for {relative}")
        with self.path(relative).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)

    def operand(self, name: str, int1: int = 0, int2: int = 0, *data: float) -> float | None:
        """The value of one merit function operand, without adding it to the merit function."""
        kind = getattr(self.zos.ZOSAPI.Editors.MFE.MeritOperandType, name)
        padded = [*data, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0][:6]
        return plain(float(self.oss.MFE.GetOperandValue(kind, int1, int2, *padded)))


# --------------------------------------------------------------------------------------------
# Reading the system
# --------------------------------------------------------------------------------------------


def read_cell(getter: Callable[[], Any]) -> Any:
    """A value of the editor, or why it could not be read."""
    try:
        return plain(getter())
    except Exception as error:  # noqa: BLE001
        return f"unreadable: {error}"


def read_surfaces(run: Run) -> list[dict[str, Any]]:
    """Every row of the Lens Data Editor, with each glass's index as Zemax has it."""
    rows = []
    for number in range(run.oss.LDE.NumberOfSurfaces):
        surface = run.oss.LDE.GetSurfaceAt(number)
        row: dict[str, Any] = {"surface": number}
        for key, attribute in [
            ("type", "TypeName"),
            ("comment", "Comment"),
            ("radius_mm", "Radius"),
            ("thickness_mm", "Thickness"),
            ("conic", "Conic"),
            ("material", "Material"),
            ("material_catalogue", "MaterialCatalog"),
            ("coating", "Coating"),
            ("semi_diameter_mm", "SemiDiameter"),
            ("is_stop", "IsStop"),
        ]:
            row[key] = read_cell(lambda attribute=attribute: getattr(surface, attribute))
        row["semi_diameter_solve"] = read_cell(
            lambda: str(surface.SemiDiameterCell.GetSolveData().Type)
        )
        row["aperture_type"] = read_cell(lambda: str(surface.ApertureData.CurrentType))
        if row["aperture_type"] == "CircularAperture":  # a clear aperture's radii (Cousa's)
            for key, attribute in [("min", "MinimumRadius"), ("max", "MaximumRadius")]:
                row[f"aperture_{key}_radius_mm"] = read_cell(
                    lambda attribute=attribute: float(
                        getattr(
                            surface.ApertureData.CurrentTypeSettings._S_CircularAperture,  # noqa: SLF001
                            attribute,
                        )
                    )
                )
        row["ignored"] = read_cell(lambda: str(surface.TypeData.IgnoreSurface))
        row["material_solve"] = read_cell(lambda: str(surface.MaterialCell.GetSolveData().Type))
        if "Model" in str(row["material_solve"]):
            for key, attribute in [("nd", "IndexNd"), ("vd", "AbbeVd"), ("dpgf", "dPgF")]:
                row[f"model_{key}"] = read_cell(
                    lambda attribute=attribute: getattr(
                        surface.MaterialCell.GetSolveData()._S_MaterialModel, attribute
                    )
                )
        row["index"] = read_cell(lambda number=number: run.operand("INDX", number, run.wavelength))
        rows.append(row)
    return rows


def check_glasses(surfaces: list[dict[str, Any]], ignored: Iterable[int] = ()) -> None:
    """Stop if Zemax has no index for a glass: every number would then be wrong. Surfaces
    in ``ignored`` are not part of the system, so are not checked.

    Raises
    ------
    SystemExit
        Naming the glasses.
    """
    missing = [
        f"{row['material']} (surface {row['surface']}, index {row['index']})"
        for row in surfaces
        if row["material"] not in NOT_GLASSES
        and row["surface"] not in ignored
        and not (isinstance(row["index"], float) and abs(row["index"]) > 1.05)
    ]
    if missing:
        raise SystemExit(
            "Zemax has no data for: " + "; ".join(missing) + ". Nothing was analysed. "
            "Check that the catalogue holding it is installed."
        )


def read_system(run: Run) -> dict[str, Any]:
    """The aperture, fields, wavelengths, surfaces and configurations of the system as it is."""
    data = run.oss.SystemData
    configurations = run.attempt("read configurations", lambda: read_configurations(run))
    return {
        "status": read_cell(run.oss.update_status),
        "aperture_type": read_cell(lambda: str(data.Aperture.ApertureType)),
        "aperture_value": read_cell(lambda: data.Aperture.ApertureValue),
        "apodization": read_cell(lambda: str(data.Aperture.ApodizationType)),
        "apodization_factor": read_cell(lambda: plain(data.Aperture.ApodizationFactor)),
        "field_type": read_cell(lambda: str(data.Fields.GetFieldType())),
        "field_normalization": read_cell(lambda: str(data.Fields.Normalization)),
        "fields": [
            {"x": plain(data.Fields.GetField(i).X), "y": plain(data.Fields.GetField(i).Y)}
            for i in range(1, data.Fields.NumberOfFields + 1)
        ],
        "wavelengths_um": [
            {
                "wavelength": plain(data.Wavelengths.GetWavelength(i).Wavelength),
                "primary": plain(data.Wavelengths.GetWavelength(i).IsPrimary),
            }
            for i in range(1, data.Wavelengths.NumberOfWavelengths + 1)
        ],
        "afocal_image_space": read_cell(lambda: plain(data.Aperture.AFocalImageSpace)),
        "telecentric_object_space": read_cell(lambda: plain(data.Aperture.TelecentricObjectSpace)),
        "ray_aiming": read_cell(lambda: str(data.RayAiming.RayAiming)),
        "opd_reference": read_cell(lambda: str(data.Advanced.ReferenceOPD)),
        "huygens_integral": read_cell(lambda: str(data.Advanced.HuygensIntegralMethod)),
        "configurations": configurations,
        "surfaces": read_surfaces(run),
    }


def read_configurations(run: Run) -> list[dict[str, Any]]:
    """Every multi-configuration operand: what it drives, and its value in each configuration."""
    editor = run.oss.MCE
    rows = []
    for number in range(1, editor.NumberOfOperands + 1):
        operand = editor.GetOperandAt(number)
        rows.append(
            {
                "operand": str(operand.Type),
                "parameters": [plain(operand.Param1), plain(operand.Param2)],
                "values": [
                    read_cell(lambda c=c, operand=operand: operand.GetOperandCell(c).Value)
                    for c in range(1, editor.NumberOfConfigurations + 1)
                ],
            }
        )
    return rows


def tilt_about_x_deg(run: Run, surface: int) -> float:
    """The tilt about x (degrees) of a coordinate break, as it is now."""
    column = run.zos.ZOSAPI.Editors.LDE.SurfaceColumn.Par3
    return float(run.oss.LDE.GetSurfaceAt(surface).GetSurfaceCell(column).DoubleValue)


def normalised_fields(system: dict[str, Any]) -> list[tuple[float, float, float, float]]:
    """``(x, y, Hx, Hy)`` of each field, normalised by the largest field radius."""
    fields = system["fields"]
    largest = max(math.hypot(f["x"], f["y"]) for f in fields) or 1.0
    return [(f["x"], f["y"], f["x"] / largest, f["y"] / largest) for f in fields]


# --------------------------------------------------------------------------------------------
# The systems
# --------------------------------------------------------------------------------------------


def open_design(run: Run, source: Path) -> dict[str, Any]:
    """Load the design, check it is usable, and return what was read of it."""
    run.oss.load(source)
    if run.oss.LDE.NumberOfSurfaces < 3:
        raise SystemExit(f"Zemax did not load {source}: it has no surfaces.")
    add_glass_catalogues(run)
    inserted_surfaces.apply(run)  # a black box inside a system (evaluation #34)
    unfold_scanner(run.zos, run.oss, run.settings)  # before the fields: it drops configurations
    set_own_fields(run)
    set_huygens_integral(run)  # only where sampling.huygens_integral asks (evaluation #288)
    system = read_system(run)
    flagged = ignored_surfaces(source.read_bytes())  # numbered as in the file
    system["flagged_ignored_in_file"] = inserted_surfaces.renumbered(flagged, run.settings)
    check_glasses(system["surfaces"], system["flagged_ignored_in_file"])
    if not system["wavelengths_um"][run.wavelength - 1]["primary"]:
        raise SystemExit(f"Wavelength {run.wavelength} is not the primary one in {source.name}.")
    return system


def unfold_scanner(zos: Any, oss: Any, settings: dict[str, Any]) -> None:
    """Where ``own_fields.unfold_before_box`` asks, take the scan mirrors out from in front of a
    black box (``blackbox/prepare_box.py``), so that the fields do the scanning."""
    if settings.get("own_fields", {}).get("unfold_before_box"):
        unfold_before_box(Probe(zos, oss))


def set_own_fields(run: Run) -> None:
    """Give the file the fields of ``own_fields.fields_y`` where ``own_fields.set_fields`` asks.

    Without ``set_fields``, ``fields_y`` is only checked against the file's fields (a warning if
    they differ), as for every design whose fields are the file's own. ``set_fields`` is for a
    reference set at fields the vendor's file does not have (``Cousa_wide_field``). The Y of each
    of the file's fields is replaced in place, so the field type must be the one asked for, and
    the file must have no vignetting factors (they belong to its old fields). The count must
    match, unless ``own_fields.add_missing_fields`` is also true: then a file with fewer fields
    keeps its own as the first ones and the rest are added, weight 1, as ``make_field_sweep``
    adds them (Thorlabs' OAP files have one field, at 0 deg; evaluation #196). Every value is
    read back. It is done on every load, so each system of the design has them.
    """
    own = run.settings.get("own_fields", {})
    if not own.get("set_fields"):
        return
    fields = run.oss.SystemData.Fields
    wanted = [float(y) for y in own["fields_y"]]
    field_type = str(fields.GetFieldType())
    if field_type != own["field_type"]:
        raise RuntimeError(
            f"set_fields: the file's field type is {field_type}, not {own['field_type']}"
        )
    in_file = fields.NumberOfFields
    adding = own.get("add_missing_fields", False) and in_file < len(wanted)
    if in_file != len(wanted) and not adding:
        raise RuntimeError(f"set_fields: the file has {in_file} fields and fields_y {len(wanted)}")
    for number, y in enumerate(wanted[:in_file], start=1):
        field = fields.GetField(number)
        vignetting = [field.VDX, field.VDY, field.VCX, field.VCY]
        if any(value != 0 for value in vignetting):
            raise RuntimeError(f"set_fields: field {number} has vignetting factors {vignetting}")
        field.X, field.Y = 0.0, y
    for y in wanted[in_file:]:
        fields.AddField(0.0, y, 1.0)
    run.oss.update_status()
    if fields.NumberOfFields != len(wanted):
        raise RuntimeError(f"set_fields: the file has {fields.NumberOfFields} fields after setting")
    found = [(fields.GetField(n).X, fields.GetField(n).Y) for n in range(1, len(wanted) + 1)]
    if found != [(0.0, y) for y in wanted]:
        raise RuntimeError(f"set_fields: the fields read back as {found}, not {wanted}")


def add_glass_catalogues(run: Run) -> None:
    """Load the glass catalogues the design's settings add (``glass_catalogues_added``) beside
    those the file names on its GCAT line.

    Zemax looks a glass up only in the catalogues the file names. A file that names its glasses
    but not their makers' catalogues (US08964096-2: SCHOTT only, with Hikari, Hoya and CDGM
    glasses) has no index for them, and is stopped by ``check_glasses``. Optiland searches every
    catalogue. The glasses and the geometry are the file's; only where Zemax looks is changed,
    and ``run.json`` says so.
    """
    added = run.settings.get("glass_catalogues_added", [])
    if not added:
        return
    catalogues = run.oss.SystemData.MaterialCatalogs
    named_in_file = [name for name in catalogues.GetCatalogsInUse() if name]  # Zemax pads blanks
    newly_added = [name for name in added if name not in named_in_file]
    for name in newly_added:
        catalogues.AddCatalog(name)
    in_use = [name for name in catalogues.GetCatalogsInUse() if name]
    missing = [name for name in added if name not in in_use]
    if missing:
        raise SystemExit(f"Zemax could not add the glass catalogues {missing}.")
    if not newly_added:
        return
    message = (
        f"Glass catalogues {', '.join(newly_added)} added to the file's "
        f"{', '.join(named_in_file) or 'none'}, so that Zemax finds every glass the file names"
    )
    if message not in run.warnings:
        run.warn(message)


def surface_rows(run: Run, hx: float, hy: float, label: dict[str, Any]) -> list[dict[str, Any]]:
    """For each surface: where it is in space, its semi-diameter and how far the rays reach."""
    rows = []
    for number in range(1, run.oss.LDE.NumberOfSurfaces):
        surface = run.oss.LDE.GetSurfaceAt(number)
        row = {**label, "surface": number, "semi_diameter_mm": plain(surface.SemiDiameter)}
        # (success, nine rotation terms by rows, x, y, z)
        matrix = list(run.oss.LDE.GetGlobalMatrix(number))[1:13]
        names = [f"r{i}{j}" for i in (1, 2, 3) for j in (1, 2, 3)] + ["x_mm", "y_mm", "z_mm"]
        row.update({f"global_{name}": plain(value) for name, value in zip(names, matrix)})
        row["paraxial_marginal_y_mm"] = run.attempt(
            f"surface {number} paraxial marginal ray",
            # PARY: the paraxial ray's y at the surface, for field (Hx, Hy) = (0, 0) and pupil
            # (Px, Py) = (0, 1), the on-axis marginal ray. (OpticStudio has no PMGY operand.)
            lambda number=number: run.operand("PARY", number, run.wavelength, 0.0, 0.0, 0.0, 1.0),
        )
        row.update(dict.fromkeys(EXTENT_COLUMNS + CHIEF_COLUMNS))
        traced = run.attempt(
            f"surface {number} rays, {', '.join(f'{k} {v}' for k, v in label.items())}",
            lambda number=number: trace_pupil(run, hx, hy, number),
        )
        if traced:
            row.update(extent(traced))
            # The first ray is the chief ray; its direction is the one after the surface.
            row.update({column: traced[0][column[6:]] for column in CHIEF_COLUMNS})
        rows.append(row)
    return rows


def flatten_image(run: Run) -> None:
    """Make the image surface flat, and check that it is."""
    image = run.oss.LDE.GetSurfaceAt(run.oss.LDE.NumberOfSurfaces - 1)
    image.Radius = float("inf")
    if abs(image.Radius) < 1e9:
        raise RuntimeError("the image surface is still curved")


def do_as_authored(run: Run, source: Path, folder: str, stop_surface: int | None = None) -> None:
    """The file exactly as it is, or with a flat image surface, in each configuration.

    ``stop_surface`` (the ``stop_on_galvo`` step, evaluation #269) moves the stop onto that
    surface first, through Zemax (``zemax_variants.move_stop``), and the folder says so.
    """
    LOG.info("==== %s", folder)
    wanted = run.settings["as_authored"]
    system = open_design(run, source)
    changed = False
    if folder.endswith("flat_image"):
        flatten_image(run)
        changed = True
    if stop_surface is not None:
        run.write_json(f"{folder}/moved_stop.json", move_stop(run, stop_surface))
        changed = True
    if changed:
        run.oss.save_as(run.path(f"{folder}/system.zmx").resolve())
        system = read_system(run)
    run.write_json(f"{folder}/system.json", system)
    run.attempt(
        f"{folder} prescription",
        lambda: run_analysis(run, f"{folder}/prescription", "PrescriptionDataSettings", {}),
    )

    count = run.oss.MCE.NumberOfConfigurations
    angles: list[float] = []
    numbers: list[dict[str, Any]] = []
    rays: list[dict[str, Any]] = []
    surfaces: list[dict[str, Any]] = []
    for configuration in range(1, count + 1):
        run.oss.MCE.SetCurrentConfiguration(configuration)
        angle = tilt_about_x_deg(run, wanted["angle_surface"])
        angles.append(angle)
        label = {"configuration": configuration, "galvo_angle_deg": angle}
        step = f"{folder} configuration {configuration}"
        row = {**label, **beam_numbers(run, 0.0, 0.0)}
        numbers.append(row)
        traced = run.attempt(f"{step} rays", lambda: trace_pupil(run, 0.0, 0.0, "Image"))
        if traced:
            check_same_ray(run, step, row, traced)
            rays += [{**label, **ray} for ray in traced]
        located = run.attempt(
            f"{step} surfaces", lambda label=label: surface_rows(run, 0.0, 0.0, label)
        )
        surfaces += located or []
        LOG.info("  configuration %d of %d: galvo %+g deg", configuration, count, angle)

    if count > 1 and len(set(angles)) == 1:
        run.warn("the galvo angle is the same in every configuration: were they switched?")
    run.attempt(f"{folder} numbers", lambda: run.write_csv(f"{folder}/configurations.csv", numbers))
    run.attempt(f"{folder} rays", lambda: run.write_csv(f"{folder}/rays_at_image.csv", rays))
    run.attempt(f"{folder} surfaces", lambda: run.write_csv(f"{folder}/surfaces.csv", surfaces))

    for configuration in chosen_configurations(angles, wanted["detailed_angles_deg"]):
        run.oss.MCE.SetCurrentConfiguration(configuration)
        name = f"{folder}/galvo_{angle_label(angles[configuration - 1])}_deg"
        write_analyses(run, name, beam_analyses(run.settings["sampling"], 1))


def make_field_sweep(run: Run, source: Path, flat_image: bool) -> None:
    """Change the loaded design into a field sweep; every change is read back.

    The galvo is put straight (by choosing a configuration and dropping the others). The pupil
    is moved onto it, with no change to the light: in front of the galvo the beam is collimated.
    """
    wanted = run.settings["field_sweep"]
    open_design(run, source)
    run.oss.MCE.SetCurrentConfiguration(wanted["configuration"])
    run.oss.MCE.MakeSingleConfiguration()
    tilt = tilt_about_x_deg(run, wanted["galvo_surface"])
    if abs(tilt) > 1e-12:
        raise RuntimeError(f"configuration {wanted['configuration']} has the galvo at {tilt} deg")

    lens_data = run.oss.LDE
    for number, thickness in wanted["set_thickness_mm"].items():
        lens_data.GetSurfaceAt(int(number)).Thickness = float(thickness)
        if lens_data.GetSurfaceAt(int(number)).Thickness != float(thickness):
            raise RuntimeError(f"the thickness of surface {number} was not changed")
    lens_data.GetSurfaceAt(wanted["stop_surface"]).IsStop = True
    if lens_data.StopSurface != wanted["stop_surface"]:
        raise RuntimeError(f"the stop is at surface {lens_data.StopSurface}")
    if flat_image:
        flatten_image(run)

    fields = run.oss.SystemData.Fields
    first, *others = wanted["fields_y_deg"]
    fields.GetField(1).X, fields.GetField(1).Y = 0.0, float(first)
    for angle in others:
        fields.AddField(0.0, float(angle), 1.0)
    run.oss.update_status()


def do_field_sweep(run: Run, source: Path, name: str) -> None:
    """The design with fields instead of galvo angles, with its own or a flat image surface."""
    LOG.info("==== %s", name)
    make_field_sweep(run, source, flat_image=name.endswith("flat_image"))
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    run.attempt(
        f"{name} prescription",
        lambda: run_analysis(run, f"{name}/prescription", "PrescriptionDataSettings", {}),
    )
    do_fields(run, name, system)


def check_as_expected(run: Run, system: dict[str, Any]) -> None:
    """Warn where Zemax read the exported file differently from what its design says."""
    expected = run.settings["as_exported"]
    found = {
        "field_type": system["field_type"],
        "fields_y": [field["y"] for _, field in numbered_fields_of_file(system)],
        "afocal_image_space": system["afocal_image_space"],
        "wavelengths_um": [each["wavelength"] for each in system["wavelengths_um"]],
        "aperture_type": system["aperture_type"],
        # With "Float By Stop Size", Zemax reports the stop's semi-diameter (mm) here.
        "aperture_value": system["aperture_value"],
    }
    if "apodization" in expected:
        wanted = expected["apodization"]
        factor = system["apodization_factor"]
        same = system["apodization"] == wanted["type"] and (
            "factor" not in wanted
            or (isinstance(factor, float) and math.isclose(factor, wanted["factor"], rel_tol=1e-9))
        )
        if not same:
            run.warn(
                f"as_exported: apodization is {system['apodization']}, factor {factor}; "
                f"the design says {wanted}"
            )
    if "telecentric_object_space" in expected:  # a tissue phantom's cones, about the axis
        found["telecentric_object_space"] = system["telecentric_object_space"]
    for key, value in found.items():
        if key == "fields_y" or key == "wavelengths_um":
            same = len(value) == len(expected[key]) and all(
                math.isclose(a, b, abs_tol=1e-9) for a, b in zip(value, expected[key])
            )
        elif key == "aperture_value":
            same = isinstance(value, float) and math.isclose(value, expected[key], rel_tol=1e-9)
        else:
            same = value == expected[key]
        if not same:
            run.warn(f"as_exported: {key} is {value}; the design says {expected[key]}")


def numbered_fields_of_file(system: dict[str, Any]) -> list[tuple[int, dict[str, float]]]:
    """``(number, field)`` of each distinct field of the file (``fields_y`` lists these)."""
    return [(number, system["fields"][number - 1]) for number, _ in numbered_fields(system)]


def note_duplicate_fields(run: Run, system: dict[str, Any]) -> None:
    """Keep the file's repeated fields for ``run.json``; they are skipped in the analyses."""
    skipped = skipped_duplicates([(f["x"], f["y"]) for f in system["fields"]])
    for each in skipped:
        if each not in run.duplicate_fields_skipped:
            run.duplicate_fields_skipped.append(each)
            LOG.info("field %d repeats field %d: skipped", each["field"], each["same_as"])


def do_own_fields(run: Run, source: Path, name: str) -> None:
    """The file untouched, at its own fields; an exported one is checked to be as expected."""
    LOG.info("==== %s", name)
    system = open_design(run, source)
    if name == "as_exported":
        check_as_expected(run, system)
        if has_spliced_box(run.settings):
            zemax_box_check.check_boxes_read(run, system, name)
    elif [f["y"] for _, f in numbered_fields_of_file(system)] != run.settings[name]["fields_y"]:
        run.warn(f"{name}: the fields are {system['fields']}")
    wanted_um = run.settings[name].get("wavelengths_um")
    if wanted_um is not None:  # which wavelengths Zemax counts as in use (a file keeps unused ones)
        found_um = [each["wavelength"] for each in system["wavelengths_um"]]
        if len(found_um) != len(wanted_um) or any(
            not math.isclose(a, b, abs_tol=1e-9) for a, b in zip(found_um, wanted_um)
        ):
            run.warn(f"{name}: the wavelengths are {found_um} um; the design says {wanted_um}")
    run.write_json(f"{name}/system.json", system)
    run.attempt(
        f"{name} prescription",
        lambda: run_analysis(run, f"{name}/prescription", "PrescriptionDataSettings", {}),
    )
    do_surfaces_and_fields(run, name, system)
    # The lines Zemax writes for what it read; not of a file with a vendor's surfaces in it.
    if name == "as_exported" and not has_spliced_box(run.settings):
        run.attempt(f"{name} saved by Zemax", lambda: save_as_zemax_writes_it(run, source, name))
    if "index_wavelengths_um" in run.settings and name in ("own_fields", "as_exported"):
        run.attempt(f"{name} glass indices", lambda: write_glass_indices(run, source, name))


def do_light_guide_system(run: Run, design_dir: Path, source: Path, name: str) -> None:
    """A light guide's exported file as it is, and its ray set traced through it
    (``zemax_light_guide.py``): no field analyses, as a fibre end has none that mean anything.

    ``system.json``, the prescription and ``saved_by_zemax.zmx`` are written as for any design,
    and checked as expected; the ray trace comes last, as it turns ray aiming off.
    """
    LOG.info("==== %s (light guide rays)", name)
    system = open_design(run, source)
    check_as_expected(run, system)
    run.write_json(f"{name}/system.json", system)
    run.attempt(
        f"{name} prescription",
        lambda: run_analysis(run, f"{name}/prescription", "PrescriptionDataSettings", {}),
    )
    run.attempt(f"{name} saved by Zemax", lambda: save_as_zemax_writes_it(run, source, name))
    open_design(run, source)  # the file as it is again, whatever the steps above left
    run.attempt(
        f"{name} light guide rays",
        lambda: trace_light_guide_rays(run, design_dir, run.settings[LIGHT_GUIDE_RAYS], name),
    )


def save_as_zemax_writes_it(run: Run, source: Path, name: str) -> None:
    """Load the file again and save it unchanged (but for the surfaces the settings insert),
    as ``saved_by_zemax.zmx``."""
    run.oss.load(source)
    inserted_surfaces.apply(run)
    run.oss.save_as(run.path(f"{name}/saved_by_zemax.zmx").resolve())


def do_surfaces_and_fields(run: Run, name: str, system: dict[str, Any]) -> None:
    """How far the rays of each field reach on each surface, then everything over the fields."""
    surfaces: list[dict[str, Any]] = []
    for number, (_, y, hx, hy) in numbered_fields(system):
        label = {"field": number, f"field_y_{FIELD_UNITS[system['field_type']]}": y}
        located = run.attempt(
            f"{name} field {number} surfaces",
            lambda hx=hx, hy=hy, label=label: surface_rows(run, hx, hy, label),
        )
        surfaces += located or []
    run.attempt(f"{name} surfaces", lambda: run.write_csv(f"{name}/surfaces.csv", surfaces))
    do_fields(run, name, system)


def tick_afocal_image_space(run: Run) -> None:
    """Tick "Afocal Image Space" in the loaded system, and check that it is."""
    run.oss.SystemData.Aperture.AFocalImageSpace = True
    if not run.oss.SystemData.Aperture.AFocalImageSpace:
        raise RuntimeError("Afocal Image Space was not ticked")
    run.oss.update_status()


def do_own_fields_afocal(run: Run, source: Path, name: str) -> None:
    """The file at its own fields with "Afocal Image Space" ticked, saved as ``system.zmx``."""
    LOG.info("==== %s", name)
    open_design(run, source)
    tick_afocal_image_space(run)
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    do_surfaces_and_fields(run, name, system)


def do_ray_aiming(run: Run, source: Path, name: str) -> None:
    """The file at its own fields with ray aiming set through Zemax (off, paraxial or real),
    saved as ``system.zmx``, which also shows how Zemax writes that setting (the RAIM line;
    raycrafter #204). Everything done for ``own_fields`` is done again."""
    LOG.info("==== %s", name)
    open_design(run, source)
    method = getattr(
        run.zos.ZOSAPI.SystemData.RayAimingMethod, name.removeprefix(RAY_AIMING).capitalize()
    )
    run.oss.SystemData.RayAiming.RayAiming = method
    if str(run.oss.SystemData.RayAiming.RayAiming) != str(method):
        raise RuntimeError(f"ray aiming is {run.oss.SystemData.RayAiming.RayAiming}")
    run.oss.update_status()
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    do_surfaces_and_fields(run, name, system)


def do_float_by_stop_size(run: Run, source: Path, name: str) -> None:
    """The exported file with "Float By Stop Size", saved as ``system.zmx``: what Zemax then
    gives as f-numbers (raycrafter #5). Only the first-order and whole-beam numbers."""
    LOG.info("==== %s", name)
    open_design(run, source)
    aperture = run.oss.SystemData.Aperture
    aperture.ApertureType = run.zos.ZOSAPI.SystemData.ZemaxApertureType.FloatByStopSize
    if str(aperture.ApertureType) != "FloatByStopSize":
        raise RuntimeError(f"the aperture type is {aperture.ApertureType}")
    run.oss.update_status()
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    run.attempt(
        f"{name} prescription",
        lambda: run_analysis(run, f"{name}/prescription", "PrescriptionDataSettings", {}),
    )
    rows = [
        {"field": number, **beam_numbers(run, hx, hy)}
        for number, (_, _, hx, hy) in numbered_fields(system)
    ]
    run.attempt(f"{name} numbers", lambda: run.write_csv(f"{name}/fields.csv", rows))


def apodization_is(held: tuple[str, Any], wanted: dict[str, Any]) -> bool:
    """Whether Zemax's apodization (type, factor) is the design's; the factor only if it gives one.

    Parameters
    ----------
    held : tuple
        The type as text and the factor as ``plain`` gives it (None for NaN, text if not a number).
    wanted : dict
        The design's ``apodization``: ``type`` and, optionally, ``factor``.
    """
    kind, factor = held
    if kind != wanted["type"]:
        return False
    if "factor" not in wanted:
        return True
    return isinstance(factor, float) and math.isclose(factor, wanted["factor"], abs_tol=1e-9)


def do_set_apodization(run: Run, source: Path, name: str) -> None:
    """The exported file with the design's apodization set through Zemax itself, saved as
    ``system.zmx``: how Zemax writes it, and its numbers however it read the export's line
    (raycrafter #140)."""
    LOG.info("==== %s", name)
    wanted = run.settings["as_exported"]["apodization"]
    open_design(run, source)
    aperture = run.oss.SystemData.Aperture
    kinds = run.zos.ZOSAPI.SystemData.ZemaxApodizationType
    aperture.ApodizationType = getattr(kinds, wanted["type"])
    if "factor" in wanted:
        aperture.ApodizationFactor = float(wanted["factor"])
    held = str(aperture.ApodizationType), plain(aperture.ApodizationFactor)
    if not apodization_is(held, wanted):
        raise RuntimeError(f"the apodization is {held}, not {wanted}")
    run.oss.update_status()
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    do_fields(run, name, system)


def paraxial_surfaces(run: Run) -> list[int]:
    """The numbers of the surfaces of type Paraxial."""
    return [
        number
        for number in range(run.oss.LDE.NumberOfSurfaces)
        if str(run.oss.LDE.GetSurfaceAt(number).TypeName) == "Paraxial"
    ]


def set_paraxial_opd_mode(run: Run, mode: int) -> list[int]:
    """Set the OPD mode (the second parameter, ``PARM 2``: 0 or 1) of every Paraxial surface,
    and check each took it; return their numbers.

    Raises
    ------
    RuntimeError
        If the system has no Paraxial surface, or one did not take the mode.
    """
    column = run.zos.ZOSAPI.Editors.LDE.SurfaceColumn.Par2
    surfaces = paraxial_surfaces(run)
    if not surfaces:
        raise RuntimeError("the system has no Paraxial surface")
    for number in surfaces:
        cell = run.oss.LDE.GetSurfaceAt(number).GetSurfaceCell(column)
        # The OPD mode is an integer cell: setting DoubleValue raises "Expected Double, got 'Integer'".
        cell.IntegerValue = int(mode)
        if int(cell.IntegerValue) != mode:
            raise RuntimeError(f"surface {number}: the OPD mode is {cell.IntegerValue}, not {mode}")
    return surfaces


def do_paraxial_opd_mode_0(run: Run, source: Path, name: str) -> None:
    """The exported file with every Paraxial surface in OPD mode 0, saved as ``system.zmx``
    (its ``PARM 2 0``); everything done for ``as_exported`` is done again (raycrafter #217).
    ``paraxial_opd_mode.json`` says which surfaces were set."""
    LOG.info("==== %s", name)
    open_design(run, source)
    surfaces = set_paraxial_opd_mode(run, 0)
    run.oss.update_status()
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    run.write_json(f"{name}/paraxial_opd_mode.json", {"surfaces": surfaces, "opd_mode": 0})
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    do_surfaces_and_fields(run, name, system)


def do_evaluation_plane(run: Run, source: Path, name: str) -> None:
    """The exported file with its image moved to the evaluation plane (a dummy surface put there,
    every surface between it and the image deleted, ``cut_off_at``) and Afocal Image Space set as
    the settings say; saved as
    ``system.zmx``, and everything done for ``as_exported`` is done again (raycrafter #245).
    ``evaluation_plane.json`` says where the plane is."""
    LOG.info("==== %s", name)
    open_design(run, source)
    plan = run.settings["evaluation_plane"]
    surface = cut_off_at(run, insert_plane_surface(run, plan))
    set_afocal(run, plan)
    run.oss.update_status()
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    run.write_json(f"{name}/evaluation_plane.json", {**plan, "surface": surface})
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    do_surfaces_and_fields(run, name, system)


def do_evaluation_plane_whole(run: Run, source: Path, name: str) -> None:
    """The whole exported system with a dummy surface at the evaluation plane, analysed there:
    the rays of every field traced to it (``rays_at_image.csv``) and the analyses that have a
    ``Surface`` setting. The stop behind the plane still sets the pupil (raycrafter #245)."""
    LOG.info("==== %s", name)
    open_design(run, source)
    plan = run.settings["evaluation_plane"]
    surface = insert_plane_surface(run, plan)
    set_afocal(run, plan)
    run.oss.update_status()
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    run.write_json(f"{name}/evaluation_plane.json", {**plan, "surface": surface})
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    unit = FIELD_UNITS[system["field_type"]]
    note_duplicate_fields(run, system)
    fields = numbered_fields(system)
    relative = f"{name}/rays_at_image.csv"
    run.attempt(relative, lambda: trace_plane_rays(run, relative, surface, fields, unit))
    folders = [(number, f"field_{angle_label(y)}_{unit}") for number, (_, y, _, _) in fields]
    plane_field_analyses(run, name, surface, folders)


def do_each_configuration(run: Run, source: Path, name: str) -> None:
    """The exported file in each of its configurations (``zemax_configurations.py``); the
    number of configurations is checked against the settings' ``configurations``."""
    LOG.info("==== %s", name)
    system = open_design(run, source)
    run.write_json(f"{name}/system.json", system)
    expected = run.settings["as_exported"].get("configurations")
    found = run.oss.MCE.NumberOfConfigurations
    if expected is not None and found != expected:
        run.warn(f"{name}: the file has {found} configurations; the design says {expected}")
    unit = FIELD_UNITS[system["field_type"]]
    afocal = bool(system["afocal_image_space"])
    count = trace_each_configuration(
        run, name, numbered_fields(system), unit, afocal, system["configurations"]
    )
    LOG.info("  %d configurations", count)


def do_each_own_configuration(run: Run, source: Path, name: str) -> None:
    """A file made in Zemax in each of its own configurations, read back in each
    (``zemax_configurations.read_back_each_configuration``), and the file as Zemax saves it;
    the number of configurations is checked against the settings' ``configurations``. A black
    box's file is its vendor's, which is never committed, so no copy of it is saved."""
    LOG.info("==== %s", name)
    if not is_black_box(run.settings):
        run.attempt(f"{name} saved by Zemax", lambda: save_as_zemax_writes_it(run, source, name))
    system = open_design(run, source)
    run.write_json(f"{name}/system.json", system)
    expected = run.settings["own_fields"].get("configurations")
    found = run.oss.MCE.NumberOfConfigurations
    if expected is not None and found != expected:
        run.warn(f"{name}: the file has {found} configurations; the design says {expected}")
    unit = FIELD_UNITS[system["field_type"]]
    count = read_back_each_configuration(run, name, read_system, numbered_fields, unit)
    LOG.info("  %d configurations", count)


def do_each_afocal_configuration(run: Run, source: Path, name: str) -> None:
    """A file made in Zemax with "Afocal Image Space" ticked, in each of its own configurations:
    each field's numbers, rays and analysis windows, as for an exported file's configurations
    (``zemax_configurations.trace_each_configuration``). The number of configurations is checked
    by ``do_each_own_configuration``."""
    LOG.info("==== %s", name)
    open_design(run, source)
    tick_afocal_image_space(run)
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    count = trace_each_configuration(
        run,
        name,
        numbered_fields(system),
        FIELD_UNITS[system["field_type"]],
        True,
        system["configurations"],
    )
    LOG.info("  %d configurations", count)


def quick_focus(run: Run) -> None:
    """Zemax's Quick Focus: smallest RMS spot radius about the centroid, by the last thickness."""
    tool = run.oss.Tools.OpenQuickFocus()
    try:
        tool.Criterion = run.zos.ZOSAPI.Tools.General.QuickFocusCriterion.SpotSizeRadial
        tool.UseCentroid = True
        tool.RunAndWaitForCompletion()
    finally:
        tool.Close()


def do_quick_focus(run: Run, source: Path, name: str) -> None:
    """The exported file after Quick Focus, saved as ``system.zmx``: where Zemax puts the
    focus (``quick_focus.json``), and the first-order and whole-beam numbers there."""
    LOG.info("==== %s", name)
    open_design(run, source)
    surface = run.oss.LDE.NumberOfSurfaces - 2  # the one whose thickness reaches the image
    before = plain(run.oss.LDE.GetSurfaceAt(surface).Thickness)
    quick_focus(run)
    after = plain(run.oss.LDE.GetSurfaceAt(surface).Thickness)
    run.oss.update_status()
    run.oss.save_as(run.path(f"{name}/system.zmx").resolve())
    system = read_system(run)
    run.write_json(f"{name}/system.json", system)
    found = {"surface": surface, "thickness_before_mm": before, "thickness_after_mm": after}
    run.write_json(f"{name}/quick_focus.json", found)
    rows = [
        {"field": number, **beam_numbers(run, hx, hy)}
        for number, (_, _, hx, hy) in numbered_fields(system)
    ]
    run.attempt(f"{name} numbers", lambda: run.write_csv(f"{name}/fields.csv", rows))


def do_pop_step(run: Run, source: Path) -> None:
    """Zemax's Physical Optics Propagation of the design's file, for the fields its ``pop``
    settings name (``zemax_pop.py``): the file as it is, in its own system folder's place."""
    open_design(run, source)
    do_pop(run, pop_plan(run.settings))


def do_image_simulation_step(run: Run, source: Path) -> None:
    """Zemax's images of a chessboard through the design's file as it is
    (``zemax_image_simulation.py``); for a design with a galvo (``field_sweep``), through the
    field sweep with the file's own image surface, the system its other analyses compare."""
    if "field_sweep" in run.settings:
        make_field_sweep(run, source, flat_image=False)
        system = read_system(run)
        system["image_simulation_system"] = "field_sweep"
    else:
        system = open_design(run, source)
    do_image_simulation(run, system, image_simulation_plan(run.settings))


def do_spider_step(run: Run, source: Path) -> None:
    """The file's spider checked with rays: the light through on the axis and single rays
    either side of a vane's edge (``zemax_spider.py``; not yet run in Zemax)."""
    open_design(run, source)
    do_spider(run, spider_plan(run.settings))


def do_polarisation_step(run: Run, source: Path) -> None:
    """The central ray's polarisation (``zemax_polarisation.py``)."""
    open_design(run, source)
    do_polarisation(run, polarisation_plan(run.settings))


def do_chromatic_step(run: Run, source: Path) -> None:
    """Each wavelength's focus in the file as it is (``zemax_chromatic.py``, raycrafter #420)."""
    open_design(run, source)
    do_chromatic(run)


def do_sections_step(run: Run, source: Path) -> None:
    """Each section's focal lengths in the file as it is (``zemax_sections.py``, raycrafter
    #365)."""
    open_design(run, source)
    do_sections(run)


def do_optimise_step(run: Run, source: Path) -> None:
    """Zemax's optimiser started from the file as exported, once per criterion, each from the
    file afresh (``zemax_optimise.py``, raycrafter #420)."""
    do_optimise(
        run,
        optimise_plan(run.settings),
        lambda: open_design(run, source),
        lambda system: [(hx, hy) for _, (_, _, hx, hy) in numbered_fields(system)],
    )


def do_probe_step(run: Run, source: Path) -> None:
    """The other exports of the design that its ``probe`` settings name, traced on the axis
    (``zemax_probe.py``); the files are beside the design's own."""
    do_probe(run, run.settings[PROBE], source.parent, lambda path: open_design(run, path))


def do_perturbed_step(run: Run, source: Path) -> None:
    """The copies of the design with one lens out of place that its ``perturbed`` settings name
    (``zemax_perturbed.py``, raycrafter #402); the files are beside the design's own."""
    do_perturbed(run, run.settings[PERTURBED], source.parent, lambda path: open_design(run, path))


def do_tolerancing_step(run: Run, source: Path) -> None:
    """The copies of the design with one build error each that its ``tolerancing`` settings
    name, through focus at RayCrafter's field points (``zemax_tolerancing.py``, raycrafter
    #257); the files are beside the design's own."""
    do_tolerancing(run, run.settings, source.parent, lambda path: open_design(run, path))


def do_tolerancing_builds_step(run: Run, source: Path) -> None:
    """The same for whole builds, and builds of a design that sends the light back, that the
    ``tolerancing_builds`` settings name (raycrafter #257, stage B)."""
    do_tolerancing(
        run,
        run.settings,
        source.parent,
        lambda path: open_design(run, path),
        TOLERANCING_BUILDS,
    )


def do_zemax_tolerancer_step(run: Run, source: Path) -> None:
    """Zemax's own sensitivity table for the operands of the ``zemax_tolerancer`` settings
    (``zemax_tolerancer.py``, raycrafter #257, stage B)."""
    do_zemax_tolerancer(run, run.settings, source.parent, lambda path: open_design(run, path))


def do_light_sheet_step(run: Run, source: Path) -> None:
    """POP through the copies of the design with the image moved that its ``light_sheet``
    settings name (``zemax_light_sheet.py``, raycrafter #439); the files are beside the design's
    own."""
    do_light_sheet(
        run, run.settings[LIGHT_SHEET], source.parent, lambda path: open_design(run, path)
    )


def do_mtf_reference_step(run: Run, source: Path) -> None:
    """Zemax's Huygens MTF and a finer FFT MTF of the fields its ``mtf_reference`` settings name
    (``zemax_mtf_reference.py``, raycrafter #440)."""
    open_design(run, source)
    do_mtf_reference(run, run.settings[MTF_REFERENCE], run.settings["sampling"])


def do_stop_on_galvo_step(run: Run, source: Path) -> None:
    """The galvo scan with a flat image and the stop on the galvo mirror, every configuration
    (``zemax_variants.move_stop``, evaluation #269); in ``stop_on_galvo/``."""
    plan = stop_on_galvo_plan(run.settings)
    do_as_authored(
        run, source, f"{STOP_ON_GALVO}/as_authored_flat_image", stop_surface=plan["stop_surface"]
    )


def do_tangent_plane_image_step(run: Run, source: Path) -> None:
    """The exported file with its curved image replaced by the tangent plane at each planned
    field's chief ray, and the file as it is at the control fields (``zemax_tangent_plane.py``,
    evaluation #264); in ``tangent_plane_image/``."""
    do_tangent_plane_image(run, lambda: open_design(run, source), read_system)


def do_relative_illumination_step(run: Run, source: Path) -> None:
    """Zemax's Relative Illumination of the file as it is (``zemax_relative_illumination.py``,
    evaluation #194)."""
    open_design(run, source)
    do_relative_illumination(run)


def do_huygens_defocus_step(run: Run, source: Path) -> None:
    """Huygens PSFs with the image out of focus, the integral or the stop changed
    (``zemax_huygens_defocus.py``, raycrafter #558); in ``huygens_defocus/``."""
    do_huygens_defocus(run, lambda: open_design(run, source), read_system)


def do_finite_object_step(run: Run, source: Path) -> None:
    """The file with its object at a finite distance and each ray aiming setting in turn, all
    its own fields (``zemax_variants.do_finite_object``, raycrafter #572); in
    ``finite_object/``."""

    def analyse(name: str) -> None:
        system = read_system(run)
        run.write_json(f"{name}/system.json", system)
        do_surfaces_and_fields(run, name, system)

    do_finite_object(run, lambda: open_design(run, source), analyse)


def scan_fields(run: Run, relative: str, largest: float, unit: str, wavelength: int) -> None:
    """Numbers along y, from the axis to the largest field, at one wavelength."""
    scan = []
    for point in range(FIELD_SCAN_POINTS):
        hy = point / (FIELD_SCAN_POINTS - 1)
        numbers = beam_numbers(run, 0.0, hy, wavelength)
        scan.append({f"field_y_{unit}": hy * largest, **numbers})
    run.attempt(relative, lambda: run.write_csv(relative, scan))


def trace_fields(run: Run, name: str, system: dict[str, Any], wavelength: int) -> None:
    """The rays of every field at the image, at one wavelength."""
    rays: list[dict[str, Any]] = []
    for number, (_, _, hx, hy) in numbered_fields(system):
        traced = run.attempt(
            f"{name} field {number} wavelength {wavelength} rays",
            lambda hx=hx, hy=hy: trace_pupil(run, hx, hy, "Image", wavelength),
        )
        rays += [{"field": number, **ray} for ray in traced or []]
    relative = f"{name}/rays_at_image_wavelength_{wavelength}.csv"
    run.attempt(relative, lambda: run.write_csv(relative, rays))


def trace_sagittal_fans(run: Run, name: str, system: dict[str, Any], points: int) -> None:
    """The rays of a sagittal-only fan (``px`` from -1 to 1, ``py`` = 0) of every field at the
    image, with each ray's OPD: ``rays_at_image_sagittal_fan.csv``."""
    unit = FIELD_UNITS[system["field_type"]]
    rays: list[dict[str, Any]] = []
    for number, (x, y, hx, hy) in numbered_fields(system):
        label = {"field": number, f"field_x_{unit}": x, f"field_y_{unit}": y}
        traced = run.attempt(
            f"{name} field {number} sagittal fan",
            lambda hx=hx, hy=hy: trace_pupil(run, hx, hy, "Image", pupil=sagittal_fan(points)),
        )
        rays += [{**label, **ray} for ray in traced or []]
    relative = f"{name}/rays_at_image_sagittal_fan.csv"
    run.attempt(relative, lambda: run.write_csv(relative, rays))


def trace_extra_fields(run: Run, name: str, system: dict[str, Any], heights: list[float]) -> None:
    """The numbers and rays at field heights that are not fields of the file, in the file's own
    field unit and along y: ``extra_fields.csv`` and ``rays_at_image_extra_fields.csv``.

    The field is the normalised ``Hy`` of Zemax's own ray trace, so none is added to the file and
    the file's fields, and every other output, stay as they are.
    """
    unit = FIELD_UNITS[system["field_type"]]
    largest = max(math.hypot(f["x"], f["y"]) for f in system["fields"]) or 1.0
    numbers: list[dict[str, Any]] = []
    rays: list[dict[str, Any]] = []
    for number, height in enumerate(heights, start=1):
        hy = height / largest
        label = {"extra_field": number, f"field_x_{unit}": 0.0, f"field_y_{unit}": height}
        row = run.attempt(
            f"{name} extra field {height:g} numbers", lambda hy=hy: beam_numbers(run, 0.0, hy)
        )
        if row:
            numbers.append({**label, **row})
        traced = run.attempt(
            f"{name} extra field {height:g} rays",
            lambda hy=hy: trace_pupil(run, 0.0, hy, "Image"),
        )
        rays += [{**label, **ray} for ray in traced or []]
    run.attempt(f"{name} extra fields", lambda: run.write_csv(f"{name}/extra_fields.csv", numbers))
    run.attempt(
        f"{name} extra field rays",
        lambda: run.write_csv(f"{name}/rays_at_image_extra_fields.csv", rays),
    )


def trace_paraxial_surfaces(run: Run, name: str, system: dict[str, Any]) -> None:
    """The rays of every field at each Paraxial surface (the pupil grid of ``rays_at_image.csv``),
    with the direction before and after the surface and the optical path to it and through it:
    ``rays_at_paraxial_surface_<n>.csv`` for surface ``n`` (raycrafter #233)."""
    unit = FIELD_UNITS[system["field_type"]]
    for surface in paraxial_surfaces(run):
        rays: list[dict[str, Any]] = []
        for number, (x, y, hx, hy) in numbered_fields(system):
            label = {"field": number, f"field_x_{unit}": x, f"field_y_{unit}": y}
            traced = run.attempt(
                f"{name} field {number} rays at surface {surface}",
                lambda hx=hx, hy=hy, surface=surface: rays_at_surface(run, hx, hy, surface),
            )
            rays += [{**label, **ray} for ray in traced or []]
        relative = f"{name}/rays_at_paraxial_surface_{surface}.csv"
        run.attempt(relative, lambda relative=relative, rays=rays: run.write_csv(relative, rays))


def do_fields(run: Run, name: str, system: dict[str, Any]) -> None:
    """Everything that is done at each field of the loaded system, and over its fields."""
    unit = FIELD_UNITS[system["field_type"]]
    note_duplicate_fields(run, system)
    numbers: list[dict[str, Any]] = []
    rays: list[dict[str, Any]] = []
    for number, (x, y, hx, hy) in numbered_fields(system):
        label = {"field": number, f"field_x_{unit}": x, f"field_y_{unit}": y}
        row = {**label, **beam_numbers(run, hx, hy)}
        numbers.append(row)
        traced = run.attempt(
            f"{name} field {number} rays",
            lambda hx=hx, hy=hy: trace_pupil(run, hx, hy, "Image"),
        )
        if traced:
            afocal = bool(system["afocal_image_space"])
            check_same_ray(run, f"{name} field {number}", row, traced, afocal)
            rays += [{**label, **ray} for ray in traced]
    run.attempt(f"{name} numbers", lambda: run.write_csv(f"{name}/fields.csv", numbers))
    run.attempt(f"{name} rays", lambda: run.write_csv(f"{name}/rays_at_image.csv", rays))
    fan_points = run.settings["sampling"].get("sagittal_fan_points")
    if fan_points:
        trace_sagittal_fans(run, name, system, fan_points)
    if run.settings["sampling"].get("rays_at_paraxial_surface"):
        trace_paraxial_surfaces(run, name, system)
    if name in ("as_exported", "own_fields") and run.settings.get("extra_fields"):
        trace_extra_fields(run, name, system, run.settings["extra_fields"]["fields_y"])
    if name in ("as_exported", "own_fields") and run.settings.get("footprint"):
        trace_footprints(run, name, normalised_fields(system), unit)

    largest = max(abs(row[f"field_y_{unit}"]) for row in numbers)
    if largest > 0:  # otherwise there is only the axis, and nothing to scan
        scan_fields(run, f"{name}/field_scan.csv", largest, unit, run.wavelength)
        for wave in run.settings["sampling"].get("scan_wavelengths", []):
            scan_fields(run, f"{name}/field_scan_wavelength_{wave}.csv", largest, unit, wave)
    for wave in run.settings["sampling"].get("scan_wavelengths", []):
        trace_fields(run, name, system, wave)

    write_analyses(run, name, field_analyses(run.settings["sampling"]))
    for number, (_, y, _, _) in numbered_fields(system):
        folder = f"{name}/field_{angle_label(y)}_{unit}"
        write_analyses(run, folder, beam_analyses(run.settings["sampling"], number))


# --------------------------------------------------------------------------------------------
# One design
# --------------------------------------------------------------------------------------------


def software_versions(zos: Any) -> dict[str, str]:
    """The versions that made the numbers."""
    import zospy

    versions = {"zospy": zospy.__version__}
    try:
        versions["opticstudio"] = str(zos.version)
    except Exception as error:  # noqa: BLE001
        versions["opticstudio"] = f"unknown ({error})"
    return versions


def files_in(folder: Path) -> list[str]:
    """Every file in ``folder`` but its README, as sorted relative paths with ``/``.

    Zemax writes files of its own beside those asked for (a ``.ZDA`` beside every saved
    ``.zmx``), so the README lists what is there, not only what was asked for.
    """
    return sorted(
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if path.is_file() and path.relative_to(folder).as_posix() != "README.md"
    )


def write_readme(run: Run, design: str, summary: dict[str, Any]) -> None:
    """Write the README of the output folder: where it came from, and every file."""
    source = f"`{summary['zmx']}`"
    if "archive" in summary:  # a vendor's lens file, not kept in git
        if "zar" in summary["archive"]:
            source += f" in the archive `{summary['archive']['zar']}`"
        elif "spliced" in summary["archive"]:  # a bench: the export, its box put in
            source += (
                " with the vendor's black box put in place of its placeholder (the vendor's "
                "files are not kept in git; their SHA-256 and the file Zemax was given are in "
                "`run.json`)"
            )
        else:  # a loose download: the lens file, its black box and its .ZDA
            source += " (the vendor's loose download, not kept in git; SHA-256 in `run.json`)"
    lines = [
        f"# Zemax reference output: {design}",
        "",
        f"Written by `evaluation_tools/from_zemax/make_zemax_reference.py` from {source} "
        f"with OpticStudio {summary['versions']['opticstudio']} on {summary['date']}. Ground "
        "truth: do not edit. What each analysis is for is in `../zemax_analyses.md`.",
        "",
        "Text files are Zemax's own, as UTF-8 and without the folder of the file. `_curves.csv` "
        "and `_grid.csv` are the same plots in full precision. Lengths are in mm unless the "
        "column says otherwise; `opd` is in waves; `ErrorCode` and `vignetteCode` are 0 for a "
        "ray that gets through.",
        "",
        f"Steps that failed: {len(run.failed)}. Warnings: {len(run.warnings)} (see `run.json`).",
        "",
        "| File |",
        "|---|",
        *[f"| `{name}` |" for name in files_in(run.output)],
        "",
    ]
    (run.output / "README.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def copy_output(source: Path, destination: Path, attempts: int = 20) -> None:
    """Copy a finished run into the design, waiting for any file that is held open."""
    for path in sorted(p for p in source.rglob("*") if p.is_file()):
        target = destination / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(1, attempts + 1):
            try:
                shutil.copyfile(path, target)
                break
            except OSError:
                if attempt == attempts:
                    raise
                time.sleep(0.5)


def do_design(
    zos: Any,
    oss: Any,
    design_dir: Path,
    settings: dict[str, Any],
    output: Path,
    source: Path,
    archive: dict[str, Any] | None = None,
) -> Run:
    """Everything for one design, written to ``output``.

    ``source`` is the lens file: the design's own, or one unpacked from its archive, in which
    case ``archive`` records the unpacking (``zemax_archive.opened_lens_file``).
    """
    run = Run(zos, oss, output, settings)
    steps: dict[str, Callable[[], None]] = {
        "as_authored": lambda: do_as_authored(run, source, "as_authored"),
        "as_authored_flat_image": lambda: do_as_authored(run, source, "as_authored_flat_image"),
        "field_sweep": lambda: do_field_sweep(run, source, "field_sweep"),
        "field_sweep_flat_image": lambda: do_field_sweep(run, source, "field_sweep_flat_image"),
        "own_fields": lambda: do_own_fields(run, source, "own_fields"),
        "as_exported": lambda: (
            do_light_guide_system(run, design_dir, source, "as_exported")
            if LIGHT_GUIDE_RAYS in settings
            else do_own_fields(run, source, "as_exported")
        ),
        EACH_OWN_CONFIGURATION: lambda: do_each_own_configuration(
            run, source, EACH_OWN_CONFIGURATION
        ),
        "own_fields_afocal": lambda: do_own_fields_afocal(run, source, "own_fields_afocal"),
        EACH_AFOCAL_CONFIGURATION: lambda: do_each_afocal_configuration(
            run, source, EACH_AFOCAL_CONFIGURATION
        ),
        FLOAT_BY_STOP: lambda: do_float_by_stop_size(run, source, FLOAT_BY_STOP),
        SET_APODIZATION: lambda: do_set_apodization(run, source, SET_APODIZATION),
        QUICK_FOCUS: lambda: do_quick_focus(run, source, QUICK_FOCUS),
        PARAXIAL_OPD_MODE_0: lambda: do_paraxial_opd_mode_0(run, source, PARAXIAL_OPD_MODE_0),
        EACH_CONFIGURATION: lambda: do_each_configuration(run, source, EACH_CONFIGURATION),
        POP: lambda: do_pop_step(run, source),
        IMAGE_SIMULATION: lambda: do_image_simulation_step(run, source),
        SPIDER: lambda: do_spider_step(run, source),
        POLARISATION: lambda: do_polarisation_step(run, source),
        CHROMATIC: lambda: do_chromatic_step(run, source),
        SECTIONS: lambda: do_sections_step(run, source),
        OPTIMISE: lambda: do_optimise_step(run, source),
        PROBE: lambda: do_probe_step(run, source),
        PERTURBED: lambda: do_perturbed_step(run, source),
        TOLERANCING: lambda: do_tolerancing_step(run, source),
        TOLERANCING_BUILDS: lambda: do_tolerancing_builds_step(run, source),
        ZEMAX_TOLERANCER: lambda: do_zemax_tolerancer_step(run, source),
        LIGHT_SHEET: lambda: do_light_sheet_step(run, source),
        MTF_REFERENCE: lambda: do_mtf_reference_step(run, source),
        FINITE_OBJECT: lambda: do_finite_object_step(run, source),
        STOP_ON_GALVO: lambda: do_stop_on_galvo_step(run, source),
        TANGENT_PLANE_IMAGE: lambda: do_tangent_plane_image_step(run, source),
        RELATIVE_ILLUMINATION: lambda: do_relative_illumination_step(run, source),
        HUYGENS_DEFOCUS: lambda: do_huygens_defocus_step(run, source),
        EVALUATION_PLANE: lambda: do_evaluation_plane(run, source, EVALUATION_PLANE),
        EVALUATION_PLANE_WHOLE: lambda: do_evaluation_plane_whole(
            run, source, EVALUATION_PLANE_WHOLE
        ),
    }
    for setting in settings.get("own_fields", {}).get("also_ray_aiming", []):
        steps[RAY_AIMING + setting] = lambda name=RAY_AIMING + setting: do_ray_aiming(
            run, source, name
        )
    for name in planned_systems(settings):
        run.attempt(f"system {name}", steps[name])

    summary = {
        "design": design_dir.name,
        "zmx": settings["zmx"],
        "zmx_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "date": datetime.date.today().isoformat(),
        "time": datetime.datetime.now().strftime("%H:%M"),
        "versions": software_versions(zos),
        "settings": settings,
        "failed_steps": run.failed,
        "warnings": run.warnings,
        "duplicate_fields_skipped": run.duplicate_fields_skipped,
        **run.record,
    }
    if "as_exported" in settings:  # which export, from which design and RayCrafter
        record = json.loads((design_dir / RECORD_FILE).read_text(encoding="utf-8"))
        summary["zmx_export"] = record
    if archive is not None:  # a vendor archive: which one, and which black boxes Zemax was given
        summary["archive"] = archive
    run.write_json("run.json", summary)
    write_readme(run, design_dir.name, summary)
    return run


def connect() -> tuple[Any, Any]:
    """Start an invisible OpticStudio with ZOSPy; return (zos, optical system)."""
    if sys.platform != "win32":
        raise SystemExit("OpticStudio's API needs Windows: run this on the Zemax PC.")
    import zospy as zp

    zos = zp.ZOS()
    return zos, zos.connect("standalone")


def log_earlier_output(design_dir: Path, what: str, aside: Path) -> None:
    """Remove an earlier output that was set aside if git has all of it, now that the new one is
    in its place; say where it is."""
    if remove_if_in_git(aside):
        LOG.info("%s: the earlier %s is replaced (git has it)", design_dir.name, what)
    else:
        LOG.info("%s: the earlier %s is now in %s", design_dir.name, what, aside)


def run_design(zos: Any, oss: Any, design_dir: Path, settings: dict[str, Any]) -> int:
    """Do one design in a temporary folder, log it and copy it; return how many steps failed."""
    destination = design_dir / OUTPUT_FOLDER
    finished = False
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        output = Path(temporary)
        handler = logging.FileHandler(output / "run.log", mode="w", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        LOG.addHandler(handler)
        try:
            LOG.info("%s with %s", design_dir.name, software_versions(zos))
            with opened_lens_file(zos, oss, design_dir, settings) as (source, archive):
                run = do_design(zos, oss, design_dir, settings, output, source, archive)
            finished = True
            LOG.info("%s: %d files written.", design_dir.name, len(run.written))
            for step in run.failed:
                LOG.info("  FAILED: %s", step)
            for warning in run.warnings:
                LOG.info("  WARNING: %s", warning)
            if not run.failed:
                LOG.info("  No step failed.")
        finally:
            LOG.removeHandler(handler)
            handler.close()
            aside = set_old_run_aside(design_dir) if finished else None
            if finished or not (destination / "run.json").exists():
                copy_output(output, destination)  # a run that stopped keeps an earlier one intact
            if aside:
                log_earlier_output(design_dir, "run", aside)
        new = {path.relative_to(output) for path in output.rglob("*")}
        for path in sorted(p for p in destination.rglob("*") if p.is_file()):
            if path.relative_to(destination) not in new:
                LOG.info("  left over from an earlier run: %s", path.relative_to(destination))
    return len(run.failed)


ADDED_STEP_FUNCTIONS = {
    POP: do_pop_step,
    IMAGE_SIMULATION: do_image_simulation_step,
    SPIDER: do_spider_step,
    POLARISATION: do_polarisation_step,
    CHROMATIC: do_chromatic_step,
    SECTIONS: do_sections_step,
    OPTIMISE: do_optimise_step,
    PROBE: do_probe_step,
    PERTURBED: do_perturbed_step,
    TOLERANCING: do_tolerancing_step,
    TOLERANCING_BUILDS: do_tolerancing_builds_step,
    ZEMAX_TOLERANCER: do_zemax_tolerancer_step,
    LIGHT_SHEET: do_light_sheet_step,
    MTF_REFERENCE: do_mtf_reference_step,
    FINITE_OBJECT: do_finite_object_step,
    STOP_ON_GALVO: do_stop_on_galvo_step,
    TANGENT_PLANE_IMAGE: do_tangent_plane_image_step,
    RELATIVE_ILLUMINATION: do_relative_illumination_step,
    HUYGENS_DEFOCUS: do_huygens_defocus_step,
}


def stamp_step_record(path: Path) -> None:
    """Add the date and time of this run to an added step's ``<step>_run.json`` (if it wrote
    one and it has none), so that a later run of the step sets it aside under its own date."""
    if not path.exists():
        return
    record = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(record, dict) and "date" not in record:
        record["date"] = datetime.date.today().isoformat()
        record["time"] = datetime.datetime.now().strftime("%H:%M")
        path.write_text(json.dumps(record, indent=1, default=str) + "\n", encoding="utf-8")


def run_only(zos: Any, oss: Any, design_dir: Path, settings: dict[str, Any], name: str) -> int:
    """Only one added step (``ADDED_STEP_FUNCTIONS``) of a design that has been run, added
    to its ``Zemax_reference_output/<name>/``. Nothing else there is touched (``run.json``
    included: the outcome is in ``<name>/<name>_run.json``, the log with any traceback in
    ``<name>/<name>_run.log``); return how many steps failed.

    If the step has run before, its earlier folder is first moved whole to ``superseded/``
    (``set_old_step_aside``; removed at the end if git has it), as long as the new run wrote
    anything but its log: a run that could not open the design leaves the earlier one where it
    is."""
    destination = design_dir / OUTPUT_FOLDER
    if not (destination / "run.json").exists():
        raise SystemExit(f"{design_dir.name} has not been run: run it first (without --only).")
    if name not in settings:
        raise SystemExit(f"{design_dir.name}: zemax_analyses.json has no {name!r} settings.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        output = Path(temporary)
        (output / name).mkdir()
        log_path = output / name / f"{name}_run.log"
        handler = logging.FileHandler(log_path, mode="w", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        LOG.addHandler(handler)
        run = Run(zos, oss, output, settings)
        try:
            LOG.info("%s, %s only, with %s", design_dir.name, name, software_versions(zos))
            with opened_lens_file(zos, oss, design_dir, settings) as (source, _archive):
                run.attempt(name, lambda: ADDED_STEP_FUNCTIONS[name](run, source))
        except Exception:  # noqa: BLE001  (opening the file: the other designs still run)
            LOG.error("FAILED %s: could not open %s", name, design_dir.name)
            LOG.debug("%s", traceback.format_exc())
            run.failed.append(f"{name}: open the design")
        finally:
            LOG.removeHandler(handler)
            handler.close()
        stamp_step_record(output / name / f"{name}_run.json")
        written = [p for p in (output / name).rglob("*") if p.is_file() and p != log_path]
        aside = set_old_step_aside(design_dir, name) if written else None
        for path in sorted(p for p in (output / name).rglob("*") if p.is_file()):
            target = destination / path.relative_to(output)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            LOG.info("  wrote %s", target.relative_to(design_dir))
        if aside:
            log_earlier_output(design_dir, name, aside)
    for step in run.failed:
        LOG.info("  FAILED: %s", step)
    return len(run.failed)


def load_plans(names: list[str]) -> tuple[list[tuple[Path, dict[str, Any]]], list[str]]:
    """Find each design and load its settings; a design that cannot be is logged and set aside.

    Returns
    -------
    plans : list of (pathlib.Path, dict)
        The design folders and their settings.
    stopped : list of str
        The names of the designs that cannot be analysed (no folder, no ``.zmx``, a vendor
        archive not downloaded, or an export that does not fit its record), so that the others
        are still run.
    """
    plans, stopped = [], []
    for name in names:
        try:
            folder = find_design(name)
            settings = load_settings(folder)
            problem = vendor_file_problem(folder, settings)  # not in git, so checked only here
            if problem:
                raise SystemExit(problem)
            plans.append((folder, settings))
        except SystemExit as error:
            LOG.error("%s: %s", name, error)
            stopped.append(name)
    return plans, stopped


def main() -> int:
    """Run the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("designs", nargs="*", help="design folders, e.g. twinkle_scan_lens")
    parser.add_argument("--check", action="store_true", help="only connect and print versions")
    parser.add_argument("--list", action="store_true", help="show what would be done; no Zemax")
    parser.add_argument(
        "--pending",
        action="store_true",
        help="every design not yet run, or run with other settings",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="run again; the earlier run is replaced if git has it, else moved to superseded/",
    )
    parser.add_argument(
        "--only",
        choices=list(ADDED_STEP_FUNCTIONS),
        help="only this analysis, added to a design already run (pop: Physical Optics "
        "Propagation; image_simulation: Zemax's images of a chessboard; spider: the spider "
        "checked with rays; probe: other exports traced; perturbed: copies with a lens out "
        "of place; light_sheet: POP through a line focus; mtf_reference: Huygens and finer "
        "FFT MTF of chosen fields; finite_object: the object at a finite distance, each ray "
        "aiming in turn; stop_on_galvo: the galvo scan with the stop on the galvo; tolerancing: "
        "copies with one build error each, through focus; tolerancing_builds: whole builds, the "
        "same way; zemax_tolerancer: Zemax's own sensitivity table; tangent_plane_image: a curved image "
        "replaced by its tangent plane at the chief ray, MTFs and PSF there; "
        "relative_illumination: Zemax's Relative Illumination; each where "
        "its zemax_analyses.json asks for it); the run is not replaced",
    )
    options = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(message)s", stream=sys.stdout)
    logging.getLogger().handlers[0].setLevel(logging.INFO)  # tracebacks go to run.log only
    LOG.setLevel(logging.DEBUG)

    if options.check:
        zos, _ = connect()
        LOG.info("Connected: %s. Nothing was loaded or written.", software_versions(zos))
        return 0
    if options.pending:
        if options.designs or options.overwrite:
            parser.error("--pending takes no design names and no --overwrite")
        options.designs = pending_designs()
        options.overwrite = True  # a pending design may have an older run
        layouts = designs_without_layouts()
        if layouts:
            print(
                "Also, the layout pictures (not part of the reference run), in this folder: "
                f"uv run save_zemax_layouts.py {' '.join(layouts)}"
            )
        if not options.designs:
            LOG.info("Every design has been run.")
            return 0
    if not options.designs:
        parser.error("name at least one design, or use --pending or --check")

    plans, stopped = load_plans(options.designs)
    if options.list:
        for design_dir, settings in plans:
            list_plan(design_dir, settings)
        if stopped:
            LOG.info("Cannot be analysed: %s", ", ".join(stopped))
        return 1 if stopped else 0
    for design_dir, _ in plans:
        if options.only:
            continue
        if (design_dir / OUTPUT_FOLDER / "run.json").exists() and not options.overwrite:
            raise SystemExit(f"{design_dir.name} has been run. Use --overwrite to replace it.")

    if not plans:
        raise SystemExit(f"No design can be analysed: {', '.join(stopped)}")
    zos, oss = connect()
    failures = 0
    designs_run = 0
    for design_dir, settings in plans:
        try:
            failures += (
                run_only(zos, oss, design_dir, settings, options.only)
                if options.only
                else run_design(zos, oss, design_dir, settings)
            )
            designs_run += 1
        except SystemExit as error:  # this design cannot be analysed; the others still can
            LOG.error("%s: %s", design_dir.name, error)
            stopped.append(design_dir.name)
    LOG.info("Designs run: %d. Failed steps: %d.", designs_run, failures)
    if stopped:
        LOG.info("Not analysed: %s", ", ".join(stopped))
    try:
        zos.disconnect()
    except Exception as error:  # noqa: BLE001
        LOG.info("disconnect: %s", error)
    return 1 if failures or stopped else 0


if __name__ == "__main__":
    raise SystemExit(main())
