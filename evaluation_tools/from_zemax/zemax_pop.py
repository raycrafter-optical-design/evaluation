"""Zemax's Physical Optics Propagation (POP) of a design, the tie-breaker for "Zemax unsure"
(evaluation #160).

Where Zemax's FFT MTF and Huygens MTF differ from each other by more than the scale S (SMOD4.5,
fold_SMOD45, asphere_ACL2520U at 1 deg), neither can referee RayCrafter. POP propagates the wave
itself from the entrance pupil to the image, with diffraction at every surface, so it relies on
neither shortcut. This step stores its irradiance at the image, one file for each field the design
asks for; the PSF and MTF are worked out from it (``pop_mtf.py``). Nothing is scored against it
yet: the page shows it beside Zemax's other two numbers where it exists.

Opt-in, in a design's ``zemax_analyses.json``::

    "pop": {"fields": [1, 2], "sampling": 1024, "reason": "..."}

``fields`` are the field numbers of the Zemax file (the same numbers as ``fields.csv``);
``sampling`` is the number of points across the beam array (a size OpticStudio offers: 32 to
16384), default 1024. Two optional keys, for a design whose first run (36 pixels across the pupil)
could not referee:

* ``array_width_pupil_diameters``: the start array's width, in entrance-pupil diameters, set by
  hand after OpticStudio has worked out its own (which is about 28 diameters wide: at 1024 points
  only 36 across the pupil). OpticStudio scales the image's window with it (the pilot beam), so a
  smaller number puts more pixels across the pupil and a smaller window round the focus;
* ``bin_pixels``: the image grid is written as the mean of blocks of this many pixels square (a
  divisor of the sampling), so that a 2048-point run does not write 100 MB. The pixel size and
  the grid size in the file are those of the binned grid; the power is unchanged.

Sources, as this could not be tried against OpticStudio when it was written:

* ZOSPy 2.2.0, ``zospy/analyses/physicaloptics/physical_optics_propagation.py``
  (https://zospy.readthedocs.io), whose settings and ZOS-API property names are used here
  (``PhysicalOpticsPropagation``, ``create_beam_parameter_dict``): start surface "Ent. Pupil",
  end surface "Image", beam type, sampling, ``auto_calculate_beam_sampling``, data type Irradiance.
* The OpticStudio help, "Physical Optics Propagation (POP)", and ZOS-API's
  ``AnalysisIDM.PhysicalOpticsPropagation``.

So that a run on the Zemax PC teaches us what is there, every setting that could differ between
OpticStudio versions is logged (the beam types this version has, the parameters of the chosen
beam type with their defaults), written to ``pop/pop_run.json``, and a step that fails is recorded
there and in ``run.json`` without stopping the others. ``pop_run.json`` is written last, so that a
run that stopped leaves no half-written record.
"""

from __future__ import annotations

import gzip
import logging
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax.zemax_windows import plain

LOG = logging.getLogger("make_zemax_reference")

POP_FOLDER = "pop"
DEFAULT_SAMPLING = 1024
# OpticStudio's beam type for a uniformly lit pupil. The names tried, in order: the ZOS-API
# enumeration POPBeamTypes may spell it differently between versions.
UNIFORM_BEAM_NAMES = ("TopHat", "Tophat", "Top_Hat")
# Words in a beam parameter's name that make it the half-size of a top-hat beam in x or in y.
# OpticStudio names a Top Hat's half-widths "Waist X" and "Waist Y" (its sample files define "a
# uniform beam with a waist size of 0.1 mm using the Top Hat beam type"); the others are fallbacks.
SIZE_WORDS = ("waist", "size", "radius", "half", "semi")


def pop_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``pop`` settings, checked (SystemExit with the reason if they are not usable).

    Raises
    ------
    SystemExit
        If ``fields`` is missing, empty or not a list of positive integers.
    """
    plan = settings["pop"]
    fields = plan.get("fields")
    if not (
        isinstance(fields, list)
        and fields
        and all(isinstance(number, int) and number >= 1 for number in fields)
    ):
        raise SystemExit("pop: 'fields' must be a list of field numbers (1 or more).")
    sampling = plan.get("sampling", DEFAULT_SAMPLING)
    if not (isinstance(sampling, int) and sampling >= 32):
        raise SystemExit("pop: 'sampling' must be an integer of at least 32.")
    width = plan.get("array_width_pupil_diameters")
    if width is not None and not (
        isinstance(width, (int, float)) and not isinstance(width, bool) and width >= 1.0
    ):
        raise SystemExit("pop: 'array_width_pupil_diameters' must be a number of 1 or more.")
    bin_pixels = plan.get("bin_pixels", 1)
    if not (isinstance(bin_pixels, int) and bin_pixels >= 1 and sampling % bin_pixels == 0):
        raise SystemExit("pop: 'bin_pixels' must be a whole number that divides the sampling.")
    return {
        "fields": fields,
        "sampling": sampling,
        "array_width_pupil_diameters": width,
        "bin_pixels": bin_pixels,
    }


def member_names(enumeration: Any) -> list[str]:
    """The public names in a .NET enumeration (or any object), for the log."""
    return sorted(name for name in dir(enumeration) if not name.startswith("_"))


def uniform_beam_type(run: Any) -> tuple[Any, list[str]]:
    """OpticStudio's top-hat beam type from ``POPBeamTypes``, and every name that enumeration has.

    Raises
    ------
    AttributeError
        If none of ``UNIFORM_BEAM_NAMES`` is a member (the log has the names there are).
    """
    beam_types = run.zos.ZOSAPI.Analysis.PhysicalOptics.POPBeamTypes
    names = member_names(beam_types)
    for name in UNIFORM_BEAM_NAMES:
        if hasattr(beam_types, name):
            return getattr(beam_types, name), names
    raise AttributeError(f"POPBeamTypes has none of {UNIFORM_BEAM_NAMES}; it has {names}")


def size_parameters(names: list[str]) -> dict[str, str]:
    """Which beam parameters are the half-sizes of the beam: ``{"x": name, "y": name}``.

    A parameter counts if its name (lower case) holds one of ``SIZE_WORDS`` and ends in or holds
    " x" / " y". An empty result says the names were not recognised: the caller records a failure
    and the names, so the settings can be corrected.
    """
    found: dict[str, str] = {}
    for name in names:
        lower = name.lower()
        if not any(word in lower for word in SIZE_WORDS):
            continue
        for axis in ("x", "y"):
            if lower.endswith(f" {axis}") or lower.endswith(f"_{axis}") or lower.endswith(axis):
                found.setdefault(axis, name)
    return found


def beam_parameters_of(settings: Any) -> dict[str, float]:
    """The names and values of the current beam type's parameters, as OpticStudio lists them."""
    return {
        settings.GetParameterName(index): plain(float(settings.GetParameterValue(index)))
        for index in range(settings.NumberOfParameters)
    }


def run_pop_field(
    run: Any,
    field: int,
    plan: dict[str, Any],
    semi_diameter_mm: float,
    record: dict[str, Any],
    array_width_mm: float | None = None,
    relative: str | None = None,
    separate_xy: bool = False,
) -> None:
    """One field: a uniform beam as wide as the entrance pupil, from the entrance pupil to the
    image, its irradiance saved as ``pop/field_<n>_irradiance.csv.gz`` (or ``relative``).

    ``record`` collects what the log should hold (``available``: the beam types and parameters).
    ``array_width_mm`` replaces the array's width that OpticStudio works out, in x and y (the
    light sheet's step, ``zemax_light_sheet.py``: a wider array at the lens is a finer one at a
    line focus). ``separate_xy`` computes x and y apart, each with a pilot beam of its own
    (OpticStudio's "Separate X/Y"), for a cylindrical lens: one round pilot beam cannot follow a
    section that focuses and one that does not, and POP then keeps the lens's coarse grid at the
    line focus (the light sheet's first run, 2026-12-20: 24 um pixels across a 3.4 um sheet).
    """
    if array_width_mm is None and plan.get("array_width_pupil_diameters"):
        array_width_mm = float(plan["array_width_pupil_diameters"]) * 2.0 * semi_diameter_mm
    uniform, record["beam_types"] = uniform_beam_type(run)
    analysis = run.oss.Analyses.New_Analysis_SettingsFirst(
        run.zos.ZOSAPI.Analysis.AnalysisIDM.PhysicalOpticsPropagation
    )
    try:
        settings = analysis.GetSettings()
        record["available_settings"] = member_names(settings)
        settings.StartSurface.SetSurfaceNumber(0)  # the entrance pupil, as ZOSPy's "Ent. Pupil"
        settings.EndSurface.UseImageSurface()
        settings.Wavelength.SetWavelengthNumber(run.wavelength)
        settings.Field.SetFieldNumber(field)
        settings.BeamType = uniform
        record["beam_parameters_default"] = beam_parameters_of(settings)
        names = list(record["beam_parameters_default"])
        sizes = size_parameters(names)
        if len(sizes) < 2:
            raise RuntimeError(
                f"cannot tell which beam parameters are the half-sizes among {names}: set "
                "SIZE_WORDS in zemax_pop.py, and run again with --only pop"
            )
        for axis, name in sizes.items():
            settings.SetParameterValue(names.index(name), semi_diameter_mm)
        record["beam_parameters_set"] = beam_parameters_of(settings)
        sampling = getattr(
            run.zos.ZOSAPI.Analysis.SampleSizes, f"S_{plan['sampling']}x{plan['sampling']}"
        )
        settings.XSampling = sampling
        settings.YSampling = sampling
        settings.UsePeakIrradiance = True
        settings.PeakIrradiance = 1.0
        settings.DataType = run.zos.ZOSAPI.Analysis.PhysicalOptics.POPDataTypes.Irradiance
        if separate_xy:
            settings.SeparateXY = True
            record["separate_xy"] = bool(settings.SeparateXY)  # read back: it took
        settings.AutoCalculateBeamSampling()  # sets the array width from the beam and the system
        record["array_width_mm"] = [plain(float(settings.XWidth)), plain(float(settings.YWidth))]
        if array_width_mm is not None:
            record["array_width_auto_mm"] = record["array_width_mm"]
            settings.XWidth = array_width_mm
            settings.YWidth = array_width_mm
            record["array_width_mm"] = [
                plain(float(settings.XWidth)),
                plain(float(settings.YWidth)),
            ]
        analysis.ApplyAndWaitForCompletion()
        results = analysis.GetResults()
        for index in range(results.NumberOfMessages):
            run.warn(f"pop field {field}: Zemax says {results.GetMessageAt(index).Text!r}")
        if relative is None:
            relative = f"{POP_FOLDER}/field_{field}_irradiance.csv.gz"
        write_irradiance(run, relative, results, field, int(plan.get("bin_pixels", 1)))
    finally:
        analysis.Close()


def bin_grid(values: Any, factor: int) -> Any:
    """The mean of each block of ``factor`` x ``factor`` pixels of a grid whose sides ``factor``
    divides: the same irradiance on pixels ``factor`` times larger (the power is unchanged)."""
    rows, columns = values.shape
    if rows % factor or columns % factor:
        raise ValueError(f"a {rows} x {columns} grid cannot be binned by {factor}")
    blocks = values.reshape(rows // factor, factor, columns // factor, factor)
    return blocks.mean(axis=(1, 3))


def write_irradiance(
    run: Any, relative: str, results: Any, field: int, bin_pixels: int = 1
) -> None:
    """Write the first data grid of a POP result: ``# key: value`` lines (pixel size in mm, size,
    wavelength, field), then one line per row of the grid, full precision, gzipped (the grid is
    about 15 MB of text; the compressed file has no timestamp, so the same grid gives the same
    bytes). With ``bin_pixels`` above 1 the grid is binned first (``bin_grid``): the header's pixel
    size, first pixel's centre and size are those of the binned grid, and ``bin_pixels`` is added.

    Raises
    ------
    RuntimeError
        If the result has no data grid.
    """
    import numpy as np

    if results.NumberOfDataGrids == 0:
        raise RuntimeError("the POP result has no data grid")
    grid = results.GetDataGrid(0)
    values = np.array(grid.Values, dtype=float)
    dx_mm, dy_mm, min_x_mm, min_y_mm = grid.Dx, grid.Dy, grid.MinX, grid.MinY
    if bin_pixels > 1:
        values = bin_grid(values, bin_pixels)
        # the centre of the first block is half a block, less half a pixel, from the first pixel
        min_x_mm += (bin_pixels - 1) * dx_mm / 2.0
        min_y_mm += (bin_pixels - 1) * dy_mm / 2.0
        dx_mm, dy_mm = dx_mm * bin_pixels, dy_mm * bin_pixels
    header = {
        "description": grid.Description,
        "value_label": grid.ValueLabel,
        "field": field,
        "wavelength_number": run.wavelength,
        "dx_mm": dx_mm,
        "dy_mm": dy_mm,
        "min_x_mm": min_x_mm,
        "min_y_mm": min_y_mm,
        "nx": values.shape[1],
        "ny": values.shape[0],
    }
    if bin_pixels > 1:
        header["bin_pixels"] = bin_pixels
    lines = [f"# {key}: {value}\n" for key, value in header.items()]
    lines += [",".join(f"{value:.12g}" for value in row) + "\n" for row in values]
    with run.path(relative).open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, compresslevel=9) as stream:
            stream.write("".join(lines).encode("utf-8"))


def do_pop(run: Any, plan: dict[str, Any]) -> None:
    """POP of every field in ``plan``, on the design Zemax has loaded; each field is its own step
    (a failure is recorded in ``run.failed`` and in ``pop/pop_run.json``, and the others go on).

    The semi-diameter of the beam is the entrance pupil's (Zemax's EPDI operand, half of it, as
    ``zemax_rays`` reads it), so the beam fills the pupil uniformly, as the PSF and MTF of the
    other analyses assume. If even that cannot be read, the failure is recorded and
    ``pop_run.json`` is still written.
    """
    LOG.info("==== pop")
    diameter_mm = run.attempt("pop entrance pupil diameter", lambda: run.operand("EPDI"))
    semi_diameter_mm = diameter_mm / 2 if diameter_mm else None
    record: dict[str, Any] = {
        "fields": plan["fields"],
        "sampling": plan["sampling"],
        "array_width_pupil_diameters": plan.get("array_width_pupil_diameters"),
        "bin_pixels": plan.get("bin_pixels", 1),
        "semi_diameter_mm": semi_diameter_mm,
        "wavelength_number": run.wavelength,
        "per_field": {},
        "failed": [],
    }
    if semi_diameter_mm is None:
        record["failed"].append("pop entrance pupil diameter")
        run.write_json(f"{POP_FOLDER}/pop_run.json", record)
        return
    for field in plan["fields"]:
        entry: dict[str, Any] = {}
        record["per_field"][str(field)] = entry
        step = f"pop field {field}"
        before = len(run.failed)
        run.attempt(
            step,
            lambda field=field, entry=entry: run_pop_field(
                run, field, plan, semi_diameter_mm, entry
            ),
        )
        if len(run.failed) > before:
            record["failed"].append(step)
    run.write_json(f"{POP_FOLDER}/pop_run.json", record)


def pop_folder(design_dir: Path, output_folder: str = "Zemax_reference_output") -> Path:
    """Where a design's POP files are."""
    return design_dir / output_folder / POP_FOLDER
