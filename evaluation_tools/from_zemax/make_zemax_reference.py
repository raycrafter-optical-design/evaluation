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
    For a file that has fields of its own: untouched, at those fields.
``own_fields_afocal``
    As ``own_fields``, with "Afocal Image Space" ticked, so that the wavefront of a nearly
    collimated output is measured from a plane.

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

``as_exported/saved_by_zemax.zmx`` is the export as Zemax writes it again, unchanged.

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

from evaluation_tools.from_raycrafter.export_record import RECORD_FILE  # noqa: E402
from evaluation_tools.from_zemax.zemax_glass import (  # noqa: E402
    ignored_surfaces,
    write_glass_indices,
)
from evaluation_tools.from_zemax.zemax_settings import (  # noqa: E402
    FIELD_UNITS,
    FLOAT_BY_STOP,
    OUTPUT_FOLDER,
    QUICK_FOCUS,
    SET_APODIZATION,
    angle_label,
    beam_analyses,
    chosen_configurations,
    field_analyses,
    find_design,
    hexapolar_pupil,
    list_plan,
    load_settings,
    pending_designs,
    planned_systems,
    wavelength_number,
)
from evaluation_tools.from_zemax.zemax_windows import (  # noqa: E402
    plain,
    run_analysis,
    write_analyses,
)

LOG = logging.getLogger("make_zemax_reference")


RAY_COLUMNS = ["X", "Y", "Z", "L", "M", "N", "opd", "ErrorCode", "vignetteCode"]

# Numbers for one configuration or field, from Zemax's own operands: (column, operand).
FIRST_ORDER_OPERANDS = [
    ("effective_focal_length_mm", "EFFL"),
    ("image_space_f_number", "ISFN"),
    ("working_f_number", "WFNO"),
    ("entrance_pupil_diameter_mm", "EPDI"),
    ("entrance_pupil_position_mm", "ENPP"),
    ("exit_pupil_diameter_mm", "EXPD"),
    ("exit_pupil_position_mm", "EXPP"),
]
# Of the chief ray at the image surface, in its own axes and in global ones.
CHIEF_RAY_OPERANDS = [
    ("chief_x_mm", "REAX"),
    ("chief_y_mm", "REAY"),
    ("chief_z_mm", "REAZ"),
    ("chief_l", "REAA"),
    ("chief_m", "REAB"),
    ("chief_n", "REAC"),
    ("chief_global_x_mm", "RAGX"),
    ("chief_global_y_mm", "RAGY"),
    ("chief_global_z_mm", "RAGZ"),
    ("chief_optical_path_mm", "OPTH"),
]
# Whole-beam merit numbers by Gaussian quadrature (rings, wave, Hx, Hy).
BEAM_OPERANDS = [
    ("rms_spot_centroid_mm", "RSCE"),
    ("rms_spot_chief_mm", "RSCH"),
    ("rms_wavefront_centroid_waves", "RWCE"),
    ("rms_wavefront_chief_waves", "RWCH"),
]
QUADRATURE_RINGS = 6
FIELD_SCAN_POINTS = 21  # from the axis to the largest field
EXTENT_COLUMNS = ["rays", "vignetted", "max_radius_mm", "x_min_mm", "x_max_mm", "y_min_mm"]
EXTENT_COLUMNS.append("y_max_mm")
CHIEF_COLUMNS = ["chief_X", "chief_Y", "chief_L", "chief_M", "chief_N"]  # trace columns
# What the editor shows as the material where there is no glass ("-": coordinate breaks).
NOT_GLASSES = ("", "-", None, "MIRROR")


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
        "ray_aiming": read_cell(lambda: str(data.RayAiming.RayAiming)),
        "opd_reference": read_cell(lambda: str(data.Advanced.ReferenceOPD)),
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
# Rays and numbers
# --------------------------------------------------------------------------------------------


def trace_pupil(
    run: Run, hx: float, hy: float, surface: int | str, wavelength: int | None = None
) -> list[dict[str, Any]]:
    """Trace the standard pupil grid of one field to a surface (its own axes), at the
    wavelength analysed unless another is given."""
    from zospy.tools.batch_raytrace import BatchRayTraceNormUnpol

    px, py = hexapolar_pupil(run.settings["sampling"]["ray_rings"])
    result = BatchRayTraceNormUnpol(
        hx=[hx] * len(px),
        hy=[hy] * len(px),
        px=px,
        py=py,
        wavelength=run.wavelength if wavelength is None else wavelength,
        surface=surface,
        opd_mode="CurrentAndChief" if surface == "Image" else "None",
    ).run(run.oss)
    table = result.data
    rows = []
    for i in range(len(px)):
        row = {"px": px[i], "py": py[i]}
        for column in RAY_COLUMNS:
            value = table[column].iloc[i]
            row[column] = plain(value.item() if hasattr(value, "item") else value)
        rows.append(row)
    return rows


def extent(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """The largest radius and the x and y limits of the rays that were traced."""
    good = [row for row in rows if row["ErrorCode"] == 0]
    if not good:
        return {"rays": 0}
    x, y = [row["X"] for row in good], [row["Y"] for row in good]
    return {
        "rays": len(good),
        "vignetted": sum(1 for row in good if row["vignetteCode"] != 0),
        "max_radius_mm": max(math.hypot(a, b) for a, b in zip(x, y)),
        "x_min_mm": min(x),
        "x_max_mm": max(x),
        "y_min_mm": min(y),
        "y_max_mm": max(y),
    }


def beam_numbers(run: Run, hx: float, hy: float, wavelength: int | None = None) -> dict[str, Any]:
    """First-order, chief-ray and whole-beam numbers of one field, as the system is now, at
    the wavelength analysed unless another is given.

    Zemax gives the spots of a system with afocal image space as angles, in the unit its
    ``spot.txt`` names, so those columns are not called ``_mm``.
    """
    afocal = bool(run.oss.SystemData.Aperture.AFocalImageSpace)
    image = run.oss.LDE.NumberOfSurfaces - 1
    wave = run.wavelength if wavelength is None else wavelength
    row: dict[str, Any] = {}
    for key, name in FIRST_ORDER_OPERANDS:
        row[key] = run.attempt(f"operand {name}", lambda name=name: run.operand(name, 0, wave))
    for key, name in CHIEF_RAY_OPERANDS:
        row[key] = run.attempt(
            f"operand {name}",
            lambda name=name: run.operand(name, image, wave, hx, hy, 0.0, 0.0),
        )
    for key, name in BEAM_OPERANDS:
        if afocal and key.startswith("rms_spot"):
            key = key.replace("_mm", "_afocal_units")
        row[key] = run.attempt(
            f"operand {name}",
            lambda name=name: run.operand(name, QUADRATURE_RINGS, wave, hx, hy),
        )
    return row


def check_same_ray(
    run: Run, label: str, numbers: dict[str, Any], rays: list[dict], afocal: bool = False
) -> None:
    """Warn if the chief ray of the operands is not the centre ray of the pupil grid.

    With Afocal Image Space ticked, Zemax's ray trace ends on the exit pupil (``Z`` is its
    distance from the image surface), where the chief ray crosses the axis, while the operands
    give the image surface. The traced ray is then carried on to the image surface before the two
    are compared (raycrafter #203). Otherwise ``Z`` is the sag of the image and is left alone.
    """
    x_mm, y_mm = rays[0]["X"], rays[0]["Y"]
    if afocal and None not in (x_mm, y_mm) and rays[0].get("N"):
        to_image_mm = -rays[0]["Z"] / rays[0]["N"]
        x_mm, y_mm = x_mm + to_image_mm * rays[0]["L"], y_mm + to_image_mm * rays[0]["M"]
    pairs = [(numbers["chief_x_mm"], x_mm), (numbers["chief_y_mm"], y_mm)]
    if any(a is None or b is None or abs(a - b) > 1e-7 for a, b in pairs):
        run.warn(f"{label}: operands and ray trace disagree on the chief ray: {pairs}")


# --------------------------------------------------------------------------------------------
# The systems
# --------------------------------------------------------------------------------------------


def open_design(run: Run, source: Path) -> dict[str, Any]:
    """Load the design, check it is usable, and return what was read of it."""
    run.oss.load(source)
    if run.oss.LDE.NumberOfSurfaces < 3:
        raise SystemExit(f"Zemax did not load {source}: it has no surfaces.")
    system = read_system(run)
    system["flagged_ignored_in_file"] = ignored_surfaces(source.read_bytes())
    check_glasses(system["surfaces"], system["flagged_ignored_in_file"])
    if not system["wavelengths_um"][run.wavelength - 1]["primary"]:
        raise SystemExit(f"Wavelength {run.wavelength} is not the primary one in {source.name}.")
    return system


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


def do_as_authored(run: Run, source: Path, folder: str) -> None:
    """The file exactly as it is, or with a flat image surface, in each configuration."""
    LOG.info("==== %s", folder)
    wanted = run.settings["as_authored"]
    system = open_design(run, source)
    if folder.endswith("flat_image"):
        flatten_image(run)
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
        "fields_y": [field["y"] for field in system["fields"]],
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


def do_own_fields(run: Run, source: Path, name: str) -> None:
    """The file untouched, at its own fields; an exported one is checked to be as expected."""
    LOG.info("==== %s", name)
    system = open_design(run, source)
    if name == "as_exported":
        check_as_expected(run, system)
    elif [field["y"] for field in system["fields"]] != run.settings[name]["fields_y"]:
        run.warn(f"{name}: the fields are {system['fields']}")
    run.write_json(f"{name}/system.json", system)
    run.attempt(
        f"{name} prescription",
        lambda: run_analysis(run, f"{name}/prescription", "PrescriptionDataSettings", {}),
    )
    do_surfaces_and_fields(run, name, system)
    if name == "as_exported":  # the lines Zemax writes for what it read
        run.attempt(f"{name} saved by Zemax", lambda: save_as_zemax_writes_it(run, source, name))
    if "index_wavelengths_um" in run.settings and name in ("own_fields", "as_exported"):
        run.attempt(f"{name} glass indices", lambda: write_glass_indices(run, source, name))


def save_as_zemax_writes_it(run: Run, source: Path, name: str) -> None:
    """Load the file again and save it unchanged, as ``saved_by_zemax.zmx``."""
    run.oss.load(source)
    run.oss.save_as(run.path(f"{name}/saved_by_zemax.zmx").resolve())


def do_surfaces_and_fields(run: Run, name: str, system: dict[str, Any]) -> None:
    """How far the rays of each field reach on each surface, then everything over the fields."""
    surfaces: list[dict[str, Any]] = []
    for number, (_, y, hx, hy) in enumerate(normalised_fields(system), start=1):
        label = {"field": number, f"field_y_{FIELD_UNITS[system['field_type']]}": y}
        located = run.attempt(
            f"{name} field {number} surfaces",
            lambda hx=hx, hy=hy, label=label: surface_rows(run, hx, hy, label),
        )
        surfaces += located or []
    run.attempt(f"{name} surfaces", lambda: run.write_csv(f"{name}/surfaces.csv", surfaces))
    do_fields(run, name, system)


def do_own_fields_afocal(run: Run, source: Path, name: str) -> None:
    """The file at its own fields with "Afocal Image Space" ticked, saved as ``system.zmx``."""
    LOG.info("==== %s", name)
    open_design(run, source)
    run.oss.SystemData.Aperture.AFocalImageSpace = True
    if not run.oss.SystemData.Aperture.AFocalImageSpace:
        raise RuntimeError("Afocal Image Space was not ticked")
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
        for number, (_, _, hx, hy) in enumerate(normalised_fields(system), start=1)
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
        for number, (_, _, hx, hy) in enumerate(normalised_fields(system), start=1)
    ]
    run.attempt(f"{name} numbers", lambda: run.write_csv(f"{name}/fields.csv", rows))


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
    for number, (_, _, hx, hy) in enumerate(normalised_fields(system), start=1):
        traced = run.attempt(
            f"{name} field {number} wavelength {wavelength} rays",
            lambda hx=hx, hy=hy: trace_pupil(run, hx, hy, "Image", wavelength),
        )
        rays += [{"field": number, **ray} for ray in traced or []]
    relative = f"{name}/rays_at_image_wavelength_{wavelength}.csv"
    run.attempt(relative, lambda: run.write_csv(relative, rays))


def do_fields(run: Run, name: str, system: dict[str, Any]) -> None:
    """Everything that is done at each field of the loaded system, and over its fields."""
    unit = FIELD_UNITS[system["field_type"]]
    numbers: list[dict[str, Any]] = []
    rays: list[dict[str, Any]] = []
    for number, (x, y, hx, hy) in enumerate(normalised_fields(system), start=1):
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

    largest = max(abs(row[f"field_y_{unit}"]) for row in numbers)
    if largest > 0:  # otherwise there is only the axis, and nothing to scan
        scan_fields(run, f"{name}/field_scan.csv", largest, unit, run.wavelength)
        for wave in run.settings["sampling"].get("scan_wavelengths", []):
            scan_fields(run, f"{name}/field_scan_wavelength_{wave}.csv", largest, unit, wave)
    for wave in run.settings["sampling"].get("scan_wavelengths", []):
        trace_fields(run, name, system, wave)

    write_analyses(run, name, field_analyses(run.settings["sampling"]))
    for number, (_, y, _, _) in enumerate(normalised_fields(system), start=1):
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
    lines = [
        f"# Zemax reference output: {design}",
        "",
        f"Written by `evaluation_tools/from_zemax/make_zemax_reference.py` from `{summary['zmx']}` "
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


def do_design(zos: Any, oss: Any, design_dir: Path, settings: dict[str, Any], output: Path) -> Run:
    """Everything for one design, written to ``output``."""
    source = design_dir / settings["zmx"]
    run = Run(zos, oss, output, settings)
    steps: dict[str, Callable[[], None]] = {
        "as_authored": lambda: do_as_authored(run, source, "as_authored"),
        "as_authored_flat_image": lambda: do_as_authored(run, source, "as_authored_flat_image"),
        "field_sweep": lambda: do_field_sweep(run, source, "field_sweep"),
        "field_sweep_flat_image": lambda: do_field_sweep(run, source, "field_sweep_flat_image"),
        "own_fields": lambda: do_own_fields(run, source, "own_fields"),
        "as_exported": lambda: do_own_fields(run, source, "as_exported"),
        "own_fields_afocal": lambda: do_own_fields_afocal(run, source, "own_fields_afocal"),
        FLOAT_BY_STOP: lambda: do_float_by_stop_size(run, source, FLOAT_BY_STOP),
        SET_APODIZATION: lambda: do_set_apodization(run, source, SET_APODIZATION),
        QUICK_FOCUS: lambda: do_quick_focus(run, source, QUICK_FOCUS),
    }
    for name in planned_systems(settings):
        run.attempt(f"system {name}", steps[name])

    summary = {
        "design": design_dir.name,
        "zmx": settings["zmx"],
        "zmx_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "date": datetime.date.today().isoformat(),
        "versions": software_versions(zos),
        "settings": settings,
        "failed_steps": run.failed,
        "warnings": run.warnings,
    }
    if "as_exported" in settings:  # which export, from which design and RayCrafter
        record = json.loads((design_dir / RECORD_FILE).read_text(encoding="utf-8"))
        summary["zmx_export"] = record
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


def run_design(zos: Any, oss: Any, design_dir: Path, settings: dict[str, Any]) -> int:
    """Do one design in a temporary folder, log it and copy it; return how many steps failed."""
    destination = design_dir / OUTPUT_FOLDER
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        output = Path(temporary)
        handler = logging.FileHandler(output / "run.log", mode="w", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        LOG.addHandler(handler)
        try:
            LOG.info("%s with %s", design_dir.name, software_versions(zos))
            run = do_design(zos, oss, design_dir, settings, output)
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
            copy_output(output, destination)
        new = {path.relative_to(output) for path in output.rglob("*")}
        for path in sorted(p for p in destination.rglob("*") if p.is_file()):
            if path.relative_to(destination) not in new:
                LOG.info("  left over from an earlier run: %s", path.relative_to(destination))
    return len(run.failed)


def load_plans(names: list[str]) -> tuple[list[tuple[Path, dict[str, Any]]], list[str]]:
    """Find each design and load its settings; a design that cannot be is logged and set aside.

    Returns
    -------
    plans : list of (pathlib.Path, dict)
        The design folders and their settings.
    stopped : list of str
        The names of the designs that cannot be analysed (no folder, no ``.zmx``, or an export
        that does not fit its record), so that the others are still run.
    """
    plans, stopped = [], []
    for name in names:
        try:
            folder = find_design(name)
            plans.append((folder, load_settings(folder)))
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
    parser.add_argument("--pending", action="store_true", help="every design not yet run")
    parser.add_argument("--overwrite", action="store_true", help="replace an earlier run")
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
        if (design_dir / OUTPUT_FOLDER / "run.json").exists() and not options.overwrite:
            raise SystemExit(f"{design_dir.name} has been run. Use --overwrite to replace it.")

    if not plans:
        raise SystemExit(f"No design can be analysed: {', '.join(stopped)}")
    zos, oss = connect()
    failures = 0
    designs_run = 0
    for design_dir, settings in plans:
        try:
            failures += run_design(zos, oss, design_dir, settings)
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
