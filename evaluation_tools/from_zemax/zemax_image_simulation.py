"""Zemax's image of a chessboard, to set beside RayCrafter's image simulation (evaluation #176).

RayCrafter's ``Bench.image_simulation`` images a picture (by default an 8 x 8 chessboard) through
the design, geometrically: rays from every cell of the picture, added up on the image plane, with
distortion, blur and relative illumination. This step asks Zemax for the same picture in three
ways, so that the page can show them side by side (not scored):

``geometric_image_analysis``
    Geometric Image Analysis: rays traced from an ``.IMA`` picture (monochrome, the chessboard
    with 9 for white and 0 for black), counted on a detector. Of Zemax's tools it is the closest
    to what RayCrafter does. Zemax's "Geometric Bitmap Image Analysis", which takes a colour
    bitmap, has no ZOS-API settings (ZOSPy 2.2's stubs have ``IAS_GeometricImageAnalysis`` and
    ``IAS_ImageSimulation`` only), so it cannot be scripted.
``image_simulation_geometric``, ``image_simulation_diffraction``
    Image Simulation of the same chessboard as a ``.BMP``: Zemax works out a grid of PSFs over the
    field, from rays ("Geometric") or with diffraction ("Diffraction"), and convolves the picture
    with them, adding distortion and relative illumination.

The system is the file as it is, or for a design with a galvo (``field_sweep`` in its settings:
twinkle_scan_lens, twinkle_tube_lens) the field sweep with the file's own image surface, as its
other analyses use; the files' own fields are only on the axis.

All three use the primary wavelength (the one the other analyses use) and the field nearest the
axis as the picture's centre. The picture's width is chosen as RayCrafter chooses it by default
(``default_picture_width``): its corners at the design's farthest field, so for beams the
half-width is atan(tan(farthest) / sqrt 2), for object heights the farthest height / sqrt 2.
That width is written to ``image_simulation_run.json`` and the comparison gives RayCrafter the same.

Opt-in, in a design's ``zemax_analyses.json``::

    "image_simulation": {"reason": "..."}

with, optionally, ``"analyses"`` (a subset of the three names), ``"pixels"`` (Geometric Image
Analysis's detector pixels across, default 256), ``"rays_x1000"`` (its rays in thousands, default
2000) and ``"settings"``: ``{analysis name: {ZOS-API setting: value}}`` to set more (or other)
settings. Like ``pop``, adding it does not make the design pending: run it on a design already
run with ``make_zemax_reference.py --only image_simulation <design>``.

Image Simulation's sampling (evaluation #193): left unset, Zemax uses its own defaults. It takes
each PSF over a window of ``ImageSampling`` pixels of the source bitmap round each of its
``PSFXPoints`` x ``PSFYPoints`` grid points (rays or pupil points: ``PupilSampling``), so a blur
wider than that window is cut off and the image comes out too sharp. A design whose blur is
large sets them under ``"settings"``, e.g. ``{"image_simulation_geometric": {"ImageSampling":
"S_2048x2048", "PupilSampling": "S_1024x1024", "PSFXPoints": 3, "PSFYPoints": 3}}``. Every
setting Zemax holds is read back twice (``read_back_as_set``, ``read_back`` after the run), and a
setting given (or the wavelength) not held as given at either time (``not_taken``) fails the step
once its files are written. Run again with ``--only``, the step's earlier folder is first moved
whole to ``superseded/`` (``zemax_settings.set_old_step_aside``).

Files, in ``Zemax_reference_output/image_simulation/``: Geometric Image Analysis's text
(``geometric_image_analysis.txt``) and detector (``_grid.csv``, W/mm^2); for Image Simulation, which
writes no text, ``<name>_rgb.npz`` (arrays ``red``, ``green``, ``blue`` of shape (ny, nx), in Zemax's
row order, with ``min_x``, ``min_y``, ``dx``, ``dy`` in lens units) or ``<name>_grid.csv`` if Zemax
gives a data grid (24.1.3 gives neither), and its own output bitmap ``<name>.bmp``, which is then
the result; the pixel size Zemax chose is read back into ``image_simulation_run.json``. The
first row of a grid is at ``min_y`` (``image_simulation_figure.top_row_first``). The pictures given
to Zemax are kept beside them (``chessboard.ima``, ``chessboard.bmp``).

Sources, as this could not be tried against OpticStudio when it was written: ZOSPy 2.2.0's stubs
(``zospy/api/stubs/_ZOSAPI/Analysis/Settings/ExtendedScene``: the settings' names and the
enumerations ``ISAberrationTypes``, ``ISShowAsTypes``, ``GiaShowAsTypes``, ``SourceGia``), its
``analyses/extendedscene/geometric_image_analysis.py``, and ``IAR_DataGridRgb.FillValues`` as
ZOSPy's system viewers use the same call on image data. Every step is its own ``run.attempt``, and
a setting this OpticStudio lacks is an error that lists the settings it has, so a first run on the
Zemax PC says what to change.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax.zemax_settings import IMAGE_SIMULATION
from evaluation_tools.from_zemax.zemax_windows import plain, set_setting, write_grid, write_text

LOG = logging.getLogger("make_zemax_reference")

ANALYSES = (
    "geometric_image_analysis",
    "image_simulation_geometric",
    "image_simulation_diffraction",
)
CHESSBOARD_SQUARES = 8  # as RayCrafter's default picture (``CHESSBOARD_SQUARES``)
BMP_PIXELS = 512  # as RayCrafter's ``CHESSBOARD_PIXELS``
IMA_PIXELS = 160  # 20 to a square; an .IMA is text, one character a pixel
IMA_WHITE = "9"  # an .IMA's characters are intensities, 0 to 9
DEFAULT_DETECTOR_PIXELS = 256
DEFAULT_RAYS_X1000 = 2000
DETECTOR_MARGIN = 1.1  # the detector is this much larger than the picture's image
PICTURE_NAME = "raycrafter_chessboard"  # the files given to Zemax, in its images folder
FIELD_TYPES_IN_DEGREES = ("Angle", "TheodoliteAngle")
# Image Simulation's settings read back after its run, so that the record shows what Zemax used
# (evaluation #193: the first runs passed no sampling, and only the pixel size was read back).
# The PSF is taken over a window of ``ImageSampling`` pixels of the source bitmap round each grid
# point; a blur wider than that window is cut off.
IMAGE_SIMULATION_READ_BACK = (
    "Aberrations",
    "PupilSampling",
    "ImageSampling",
    "PSFXPoints",
    "PSFYPoints",
    "Oversampling",
    "GuardBand",
    "Reference",
    "ShowAs",
    "UseRelativeIllumination",
    "ApplyFixedApertures",
    "UsePolarization",
    "PixelSize",
    "XPixels",
    "YPixels",
    "FieldHeight",
    "FlipSource",
    "RotationSource",
    "FlipImage",
    "SuppressFrame",
)
# Given to Zemax but not plain values to compare: the field is an object, the files are paths.
NOT_COMPARED = ("Field", "InputFile", "OutputFile")


def image_simulation_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``image_simulation`` settings with their defaults, checked.

    Raises
    ------
    SystemExit
        If an analysis is not one of ``ANALYSES``, or a number is not positive.
    """
    given = settings[IMAGE_SIMULATION]
    plan = {
        "analyses": list(given.get("analyses", ANALYSES)),
        "pixels": int(given.get("pixels", DEFAULT_DETECTOR_PIXELS)),
        "rays_x1000": int(given.get("rays_x1000", DEFAULT_RAYS_X1000)),
        "settings": dict(given.get("settings", {})),
    }
    unknown = [name for name in plan["analyses"] + list(plan["settings"]) if name not in ANALYSES]
    if unknown:
        raise SystemExit(f"image_simulation: {unknown} not among {list(ANALYSES)}")
    if plan["pixels"] < 8 or plan["rays_x1000"] < 1:
        raise SystemExit("image_simulation: pixels must be at least 8 and rays_x1000 at least 1")
    return plan


def picture_width(field_type: str, largest_field: float) -> float:
    """The picture's full width in field units, its corners at the farthest field.

    As RayCrafter's ``default_picture_width`` for a square picture: for angles, the edge is at
    atan(tan(farthest) / sqrt 2); for heights, at farthest / sqrt 2.
    """
    if largest_field <= 0:
        raise ValueError("every field is on the axis: there is no picture width to take")
    if field_type in FIELD_TYPES_IN_DEGREES:
        half = math.degrees(math.atan(math.tan(math.radians(largest_field)) / math.sqrt(2)))
        return 2 * half
    return 2 * largest_field / math.sqrt(2)


def chessboard_rows(squares: int, pixels: int) -> list[list[bool]]:
    """The chessboard, True for white, first row at the top: RayCrafter's ``chessboard``
    (its top-left square white)."""
    square = [index * squares // pixels for index in range(pixels)]
    return [[(row + column) % 2 == 0 for column in square] for row in square]


def ima_text(squares: int = CHESSBOARD_SQUARES, pixels: int = IMA_PIXELS) -> str:
    """The chessboard as an ``.IMA`` file: its size on the first line, then one line a row."""
    rows = chessboard_rows(squares, pixels)
    lines = ["".join(IMA_WHITE if white else "0" for white in row) for row in rows]
    return f"{pixels}\n" + "\n".join(lines) + "\n"


def write_bmp(path: Path, squares: int = CHESSBOARD_SQUARES, pixels: int = BMP_PIXELS) -> None:
    """The chessboard as a 24-bit ``.BMP``, written here byte by byte (the Zemax PC's environment
    has no Pillow): a 14-byte file header, a 40-byte BITMAPINFOHEADER, then the rows from the
    bottom up, each pixel blue, green, red, each row padded to a multiple of 4 bytes."""
    import struct

    rows = chessboard_rows(squares, pixels)
    padding = b"\0" * (-3 * pixels % 4)
    pixel_bytes = b"".join(
        b"".join(b"\xff\xff\xff" if white else b"\0\0\0" for white in row) + padding
        for row in reversed(rows)
    )
    header_size = 14 + 40
    file_header = struct.pack("<2sIHHI", b"BM", header_size + len(pixel_bytes), 0, 0, header_size)
    # width, height (positive: bottom-up), 1 plane, 24 bits, no compression, image size,
    # 2835 pixels per metre (72 dpi) both ways, no palette.
    info_header = struct.pack(
        "<IiiHHIIiiII", 40, pixels, pixels, 1, 24, 0, len(pixel_bytes), 2835, 2835, 0, 0
    )
    path.write_bytes(file_header + info_header + pixel_bytes)


def nearest_field_number(system: dict[str, Any]) -> int:
    """The number (from 1) of the field nearest the axis: the picture's centre."""
    radii = [math.hypot(field["x"], field["y"]) for field in system["fields"]]
    return 1 + min(range(len(radii)), key=lambda index: radii[index])


def largest_field(system: dict[str, Any]) -> float:
    """The farthest field from the axis, in the system's field units."""
    return max(math.hypot(field["x"], field["y"]) for field in system["fields"])


def apply_settings(run: Any, settings: Any, values: dict[str, Any]) -> None:
    """Set each setting; a setting this OpticStudio lacks names the ones it has."""
    for name, value in values.items():
        if not hasattr(settings, name):
            have = sorted(n for n in dir(settings) if n[:1].isupper())
            raise AttributeError(f"no setting {name!r}; this OpticStudio has {have}")
        try:
            set_setting(settings, name, value)
        except AttributeError as error:  # a value that is not a member of the enumeration
            members = [n for n in dir(type(getattr(settings, name))) if n[:1].isupper()]
            raise AttributeError(f"{name} = {value!r}: {error}; its members: {members}") from error


def read_back(settings: Any) -> dict[str, Any]:
    """Image Simulation's settings as Zemax holds them (``IMAGE_SIMULATION_READ_BACK``, and the
    wavelength number), as plain values: an enumeration as its member's name."""
    values = {
        name: plain(getattr(settings, name))
        for name in IMAGE_SIMULATION_READ_BACK
        if hasattr(settings, name)
    }
    if hasattr(settings, "GetWavelengthNumber"):
        values["WavelengthNumber"] = plain(settings.GetWavelengthNumber())
    return values


def held_otherwise(values: dict[str, Any], wavelength: int, held: dict[str, Any]) -> dict:
    """The settings given (and the wavelength number, set through its own setter) that Zemax
    does not hold as given (``settings_not_taken``)."""
    return settings_not_taken({**values, "WavelengthNumber": wavelength}, held)


def settings_not_taken(asked: dict[str, Any], held: dict[str, Any]) -> dict[str, Any]:
    """The settings given that Zemax does not hold as given: ``{name: [asked, held]}``.

    An enumeration is compared by its member's name (the last part of a dotted name, without the
    ``_`` that ZOSPy's stubs add to a Python keyword, as ``None_``), a number as a number; a
    setting not read back is not compared.
    """

    def name(value: Any) -> str:
        return str(value).rsplit(".", 1)[-1].rstrip("_")

    def same(given: Any, now: Any) -> bool:
        if isinstance(given, bool) or isinstance(now, bool):
            return bool(given) == bool(now)
        if isinstance(given, (int, float)) and isinstance(now, (int, float)):
            return math.isclose(given, now, rel_tol=1e-9, abs_tol=1e-12)
        return name(given) == name(now)

    return {
        name: [value, held[name]]
        for name, value in asked.items()
        if name not in NOT_COMPARED and name in held and not same(value, held[name])
    }


def picture_image_half_mm(run: Any, image_surface: int) -> float:
    """Where Zemax's real chief ray of the picture's corner lands (largest of |x| and |y|)."""
    corner = 1 / math.sqrt(2)  # the corner at the farthest field, normalised radius 1
    x = run.operand("REAX", image_surface, run.wavelength, corner, corner, 0.0, 0.0)
    y = run.operand("REAY", image_surface, run.wavelength, corner, corner, 0.0, 0.0)
    return max(abs(x), abs(y))


def write_rgb(run: Any, relative: str, results: Any) -> None:
    """Write the first RGB grid of an analysis as ``<relative>_rgb.npz``."""
    import numpy as np

    if results.NumberOfDataGridsRgb == 0:
        raise RuntimeError(f"{relative}: Zemax gave no RGB grid")
    grid = results.GetDataGridRgb(0)
    size = grid.Nx * grid.Ny
    try:  # pythonnet returns the three arrays of the out parameters
        red, green, blue = grid.FillValues(size)[-3:]
    except TypeError:  # or fills .NET arrays in place, as ZOSPy does for layout images
        from System import Array, Single  # type: ignore[import-not-found]

        red, green, blue = Array[Single](size), Array[Single](size), Array[Single](size)
        grid.FillValues(size, red, green, blue)

    def shaped(values: Any) -> np.ndarray:
        return np.array(list(values), dtype=float).reshape(grid.Ny, grid.Nx)

    np.savez_compressed(
        run.path(f"{relative}_rgb.npz"),
        red=shaped(red),
        green=shaped(green),
        blue=shaped(blue),
        min_x=float(grid.MinX),
        min_y=float(grid.MinY),
        dx=float(grid.Dx),
        dy=float(grid.Dy),
    )


def analysis_values(
    name: str, plan: dict[str, Any], run: Any, width: float, field: int, image_half_mm: float
) -> tuple[str, dict[str, Any]]:
    """Zemax's name for one analysis and the settings it is given."""
    if name == "geometric_image_analysis":
        values: dict[str, Any] = {
            "Wavelength": run.wavelength,
            "Field": field,
            "File": f"{PICTURE_NAME}.IMA",
            "FieldSize": width,
            "ImageSize": 2 * DETECTOR_MARGIN * image_half_mm,
            "NumberOfPixels": plan["pixels"],
            "RaysX1000": plan["rays_x1000"],
            "ShowAs": "GreyScale",
            "Source": "Uniform",
            "Reference": "ChiefRay",
            "DeleteVignetted": True,
            "UsePixelInterpolation": True,
        }
        return "GeometricImageAnalysis", {**values, **plan["settings"].get(name, {})}
    aberrations = "Geometric" if name.endswith("geometric") else "Diffraction"
    values = {
        "InputFile": f"{PICTURE_NAME}.BMP",
        "OutputFile": f"{PICTURE_NAME}_{name}.BMP",
        "Field": field,
        "FieldHeight": width,
        "Aberrations": aberrations,
        "ShowAs": "SimulatedImage",
        "UseRelativeIllumination": True,
        "ApplyFixedApertures": True,
    }
    return "ImageSimulation", {**values, **plan["settings"].get(name, {})}


def run_one(
    run: Any, name: str, zemax_name: str, values: dict[str, Any], images: Path, entry: dict
) -> None:
    """Run one analysis and write what it gives."""
    relative = f"{IMAGE_SIMULATION}/{name}"
    kind = getattr(run.zos.ZOSAPI.Analysis.AnalysisIDM, zemax_name)
    analysis = run.oss.Analyses.New_Analysis_SettingsFirst(kind)
    try:
        settings = analysis.GetSettings()
        if zemax_name == "ImageSimulation":
            # One wavelength, as the other analyses; Image Simulation's own setter, as its
            # Wavelength is not an IAS_Wavelength.
            settings.SetWavelengthNumber(run.wavelength)
        apply_settings(run, settings, values)
        if zemax_name == "ImageSimulation":
            # What Zemax holds once set, before it runs: a setting it changed or refused is an
            # error, after the files are written (below), so the run's images are still kept.
            entry["read_back_as_set"] = read_back(settings)
            entry["not_taken"] = held_otherwise(values, run.wavelength, entry["read_back_as_set"])
        analysis.ApplyAndWaitForCompletion()
        results = analysis.GetResults()
        entry["messages"] = [results.GetMessageAt(i).Text for i in range(results.NumberOfMessages)]
        if zemax_name != "ImageSimulation":
            write_text(run, relative, results)
            write_grid(run, relative, results)
            return
        # Image Simulation writes no text and gives no data grid (OpticStudio 24.1.3: GetTextFile
        # returns False, no grids of either kind): its result is its output bitmap. The pixel
        # size it chose (when left at 0) gives the bitmap's scale, so it is read back, with the
        # sampling it used (evaluation #193).
        entry["read_back"] = read_back(settings)
        # A setting Zemax changed while it ran counts too: what it held when it finished.
        entry["not_taken"] |= held_otherwise(values, run.wavelength, entry["read_back"])
        written = images / values["OutputFile"]
        entry["output_bitmap_written"] = written.exists()
        if written.exists():
            run.path(f"{relative}.bmp").write_bytes(written.read_bytes())
        entry["data_grids"] = results.NumberOfDataGrids
        entry["data_grids_rgb"] = results.NumberOfDataGridsRgb
        if results.NumberOfDataGridsRgb:
            write_rgb(run, relative, results)
        elif results.NumberOfDataGrids:  # a grey image as a plain grid
            write_grid(run, relative, results)
        elif not written.exists():
            raise RuntimeError(f"{relative}: Zemax gave neither a data grid nor its bitmap")
        if entry["not_taken"]:
            raise RuntimeError(
                f"{relative}: Zemax does not hold these settings as given "
                f"([given, held]): {entry['not_taken']}"
            )
    finally:
        analysis.Close()


def do_image_simulation(run: Any, system: dict[str, Any], plan: dict[str, Any]) -> None:
    """Every analysis of ``plan`` on the design Zemax has loaded (``system``: ``read_system``);
    each is its own step, and ``image_simulation_run.json`` is written last."""
    LOG.info("==== %s", IMAGE_SIMULATION)
    field_type = str(system["field_type"])
    record: dict[str, Any] = {
        "field_type": field_type,
        "field_units": "deg" if field_type in FIELD_TYPES_IN_DEGREES else "lens units",
        "picture": {
            "squares": CHESSBOARD_SQUARES,
            "ima_pixels": IMA_PIXELS,
            "bmp_pixels": BMP_PIXELS,
        },
        "wavelength_number": run.wavelength,
        "per_analysis": {},
        "failed": [],
    }
    try:
        record["field_number"] = nearest_field_number(system)
        record["system"] = system.get("image_simulation_system", "the file as it is")
        farthest = largest_field(system)
        if farthest <= 0:
            # The corner ray is traced at normalised field coordinates, which need a field off
            # the axis: without one Zemax put twinkle_tube_lens's corner at 0 mm (2026-12-14).
            raise ValueError("no field off the axis in the system: the corner cannot be traced")
        record["picture_width"] = picture_width(field_type, farthest)
        images = Path(str(run.zos.Application.ImagesDir))
        (images / f"{PICTURE_NAME}.IMA").write_text(ima_text(), encoding="ascii")
        write_bmp(images / f"{PICTURE_NAME}.BMP")
        run.path(f"{IMAGE_SIMULATION}/chessboard.ima").write_text(ima_text(), encoding="ascii")
        write_bmp(run.path(f"{IMAGE_SIMULATION}/chessboard.bmp"))
        image_surface = run.oss.LDE.NumberOfSurfaces - 1
        record["image_half_mm"] = plain(picture_image_half_mm(run, image_surface))
    except Exception:
        record["failed"].append("setting up the pictures")
        run.write_json(f"{IMAGE_SIMULATION}/image_simulation_run.json", record)
        raise
    for name in plan["analyses"]:
        zemax_name, values = analysis_values(
            name,
            plan,
            run,
            record["picture_width"],
            record["field_number"],
            record["image_half_mm"],
        )
        entry: dict[str, Any] = {"zemax_analysis": zemax_name, "settings": values}
        record["per_analysis"][name] = entry
        step = f"{IMAGE_SIMULATION} {name}"
        before = len(run.failed)
        run.attempt(
            step,
            lambda name=name, z=zemax_name, v=values, e=entry: run_one(run, name, z, v, images, e),
        )
        if len(run.failed) > before:
            record["failed"].append(step)
        LOG.info("  %s", name)
    run.write_json(f"{IMAGE_SIMULATION}/image_simulation_run.json", record)


def image_simulation_folder(
    design_dir: Path, output_folder: str = "Zemax_reference_output"
) -> Path:
    """Where a design's Zemax chessboard images are."""
    return design_dir / output_folder / IMAGE_SIMULATION
