"""A black-box design's Zemax system rebuilt in Optiland, with the surrogate for the box (#33).

Zemax's own run of the design (``Zemax_reference_output/<system>/``) says where every surface is
(``surfaces.csv``), and the aperture, fields and wavelengths (``system.json``). This module builds
the same system in Optiland, surface for surface, with the surrogate (``surrogates/<lens>.json``)
on the black-box surface, so that ``from_zemax/compare_optiland.py`` can compare it with Zemax
exactly as it compares a lens it can read.

In the vendors' files every surface is flat and in air: only the box bends light. A design with
the box inside a system (#34) adds lenses to the vendor's file, by script, before Zemax runs
(``from_zemax/zemax_inserted_surfaces.py``); their radii, conics and glasses are read from the
same ``system.json`` (``surface_shape``). A floating
aperture on a surface other than the box is carried over (``surface_aperture``); the box's own
aperture is part of the surrogate's clipping, which was fitted to the rays Zemax blocked. The surfaces
between the box and the output plane do not exist in Optiland's sense (``optiland_import``); in
Zemax the box surface's own ray data are also from inside the lens.

Surrogates are not committed (they are fitted to vendor data): they are read from the git-ignored
``blackbox_files/surrogates_range/`` unless another folder is given. A design uses the surrogate
of its own name, or of the box its ``design.json`` names (``black_box``), so that a system built
around a box uses that box's fit.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from optiland.apodization import GaussianApodization
from optiland.materials import IdealMaterial, Material
from optiland.optic import Optic
from optiland.physical_apertures import RadialAperture

from evaluation_tools.blackbox import surrogate_file
from evaluation_tools.blackbox.optiland_import import BlackBoxInteraction
from evaluation_tools.blackbox.pupil import aimed_beams, entrance_pupil_diameter_of_run_mm
from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.from_zemax.zemax_inserted_surfaces import SETTING
from evaluation_tools.from_zemax.zemax_settings import BOXES_AS_ONE

REPO_ROOT = Path(__file__).resolve().parents[2]
SURROGATES = REPO_ROOT / "blackbox_files" / "surrogates_range"
BLACK_BOX = "Black Box Lens"
MODEL_GLASS = "MaterialModel"  # ``material_solve`` of a surface with a model glass
# Optiland's name for each Zemax field type that is rebuilt
FIELD_TYPES = {"Angle": "angle", "RealImageHeight": "real_image_height"}
GEOMETRY_TOLERANCE_MM = 1e-6  # the surrogate's planes against Zemax's surfaces


def surrogate_path(design_dir: Path, folder: Path = SURROGATES) -> Path:
    """The surrogate of a black-box design: ``<folder>/<name>.json``, where ``name`` is the
    ``design.json``'s ``black_box`` if it has one, otherwise the design's own name."""
    description = design_dir / "design.json"
    name = design_dir.name
    if description.exists():
        name = json.loads(description.read_text(encoding="utf-8")).get("black_box") or name
    path = folder / f"{name}.json"
    if not path.exists():
        raise SystemExit(
            f"{path} is missing. Surrogates are fitted from samples on the Zemax PC "
            "(evaluation_tools/blackbox/fit_blackbox.py) and are not in git."
        )
    return path


def surface_positions_mm(folder: Path) -> dict[int, float]:
    """Each surface's global z (mm) in Zemax's run, from the first field of ``surfaces.csv``."""
    with (folder / "surfaces.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    first = rows[0]["field"]
    positions = {
        int(row["surface"]): float(row["global_z_mm"]) for row in rows if row["field"] == first
    }
    if any(abs(float(row["global_x_mm"])) + abs(float(row["global_y_mm"])) > 0 for row in rows):
        raise ValueError("a surface is off the axis: only straight systems are rebuilt")
    return positions


def build_like_zemax(
    surrogate: surrogate_file.Surrogate,
    folder: Path,
    lenses_inserted: bool = False,
    as_one: list[int] | None = None,
) -> Optic:
    """The system of one Zemax run folder in Optiland, with ``surrogate`` for its black box.

    Parameters
    ----------
    surrogate : Surrogate
        The fitted black box (``surrogate_file.read``).
    folder : pathlib.Path
        A system folder of ``Zemax_reference_output/`` (``own_fields``).
    lenses_inserted : bool
        True if the design inserted lenses behind the box (``inserted_surfaces``), or its own
        file has glass there (``design.json``'s ``image_beyond_box_air_gap``: Cousa's coverslip
        and water), so that the image is no longer where the surrogate's file had it.
    as_one : list of int, optional
        The surfaces of the boxes that ``surrogate`` stands for together (``boxes_as_one.py``). It
        goes on the first; those after it, up to the last box, are then empty planes with no
        aperture, as the stop between them is in the fit. Zemax aims its beams at that stop, so
        surface 1 is moved to where its chief rays cross the axis (``entrance_pupil_z_mm``) and is
        the stop here: the rays go back from it to the box.

    Returns
    -------
    optiland.optic.Optic
        Surface ``i`` is Zemax's surface ``i`` (but for surface 1 with ``as_one``).

    Raises
    ------
    ValueError
        If the system has no black box, others than it should, or its surfaces are not where the
        surrogate was sampled (the input plane on the stop, the output plane after the box,
        and, for the box alone, the image).
    """
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    surfaces = zemax_reference.traced_surfaces(description)
    boxes = [row["surface"] for row in surfaces if row["type"] == BLACK_BOX]
    if len(boxes) != 1 and boxes != as_one:
        raise ValueError(f"expected one black box surface, or {as_one}, found {boxes}")
    box, last_box = boxes[0], boxes[-1]
    z = surface_positions_mm(folder)
    numbers = [row["surface"] for row in surfaces]

    # The surrogate's input plane is surface 1 of the file it was sampled from (the stop), and
    # its output plane is the surface after the box. Where lenses were inserted behind the
    # output plane (#34) the image has moved, so it is checked only for the box alone.
    input_z = z[1]
    expected = {"output plane": (z[last_box + 1] - input_z, surrogate.output_plane_z_mm)}
    if not lenses_inserted:
        expected["image"] = (z[numbers[-1]] - input_z, surrogate.image_z_mm)
    if as_one:
        pupil_mm = aimed_beams(folder).diameter_mm
        z = z | {1: input_z + entrance_pupil_z_mm(folder)}
    else:
        pupil_mm = entrance_pupil_diameter_of_run_mm(description)
    for name, (zemax_mm, surrogate_mm) in expected.items():
        if abs(zemax_mm - surrogate_mm) > GEOMETRY_TOLERANCE_MM:
            raise ValueError(
                f"the {name} is at {zemax_mm} mm in Zemax, {surrogate_mm} mm in the fit"
            )

    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    for index, number in enumerate(numbers[1:], start=1):
        row = surfaces[index]
        following = numbers[index + 1] if index + 1 < len(numbers) else None
        thickness = z[following] - z[number] if following is not None else 0.0
        aperture = None
        in_fit = box <= number <= last_box
        if not in_fit and not (following is None and image_aperture_stops_nothing(folder, row)):
            aperture = surface_aperture(row, pupil_mm)
        optic.surfaces.add(
            index=index,
            thickness=thickness,
            is_stop=number == 1 if as_one else bool(row["is_stop"]),
            aperture=aperture,
            **surface_shape(row),
        )
        if number == box:
            surface = optic.surfaces[index]
            surface.interaction_model = BlackBoxInteraction(
                surface, surrogate, input_offset_mm=z[box] - input_z
            )
            surface.comment = f"black box surrogate: {surrogate.name}"

    optic.set_aperture("EPD", pupil_mm)
    if description["field_type"] not in FIELD_TYPES:
        raise ValueError(f"field type {description['field_type']} is not rebuilt")
    optic.fields.set_type(FIELD_TYPES[description["field_type"]])
    for field in description["fields"]:
        optic.fields.add(x=float(field["x"]), y=float(field["y"]))
    for entry in description["wavelengths_um"]:
        optic.wavelengths.add(float(entry["wavelength"]), is_primary=bool(entry["primary"]))
    set_apodization(optic, description["apodization"], float(description["apodization_factor"]))
    return optic


def entrance_pupil_z_mm(folder: Path) -> float:
    """How far behind surface 1 (mm) the chief ray of the run's widest field along y crosses the
    axis, going straight on from surface 1: where Zemax's beams pivot when it aims them at a stop
    inside the lens."""
    with (folder / "surfaces.csv").open(encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if int(row["surface"]) == 1]
    widest = max(rows, key=lambda row: abs(float(row["field_y_deg"])))
    slope = math.tan(math.radians(float(widest["field_y_deg"])))
    return -float(widest["chief_Y"]) / slope


def surface_shape(row: dict[str, Any]) -> dict[str, Any]:
    """Optiland's radius, conic and glass behind a Zemax surface (``system.json`` row).

    A blank radius is flat and a blank material is air. A glass is looked up in the catalogue
    Zemax found it in (``material_catalogue``, e.g. ``SCHOTT.AGF``).

    Raises
    ------
    ValueError
        If the surface is not a plain one (Standard) or the black box.
    """
    if row["type"] not in ("Standard", BLACK_BOX):
        raise ValueError(f"surface {row['surface']} is a {row['type']}, which is not rebuilt")
    radius = row.get("radius_mm")
    shape: dict[str, Any] = {
        "radius": np.inf if radius is None else float(radius),
        "conic": float(row.get("conic") or 0.0),
    }
    glass = row.get("material") or ""
    if row.get("material_solve") == MODEL_GLASS:
        # A model glass (the water of a replaced glass): Optiland has no model glass, so its
        # index is Zemax's own at the primary wavelength, from this run's ``system.json``
        shape["material"] = IdealMaterial(n=float(row["index"]))
    elif glass:
        catalogue = Path(row["material_catalogue"]).stem.lower()
        shape["material"] = Material(glass, reference=catalogue)
    return shape


def surface_aperture(row: dict[str, Any], pupil_diameter_mm: float) -> RadialAperture | None:
    """Optiland's aperture for a Zemax surface other than the black box (``system.json`` row).

    A floating aperture blocks rays beyond the surface's semi-diameter, and so does a circular
    aperture with no inner radius (``aperture_min_radius_mm`` and ``aperture_max_radius_mm``,
    which a run records). The stop's own circular aperture is the entrance pupil: Optiland's
    pupil already is that, and a ray on the rim could be lost to rounding, so it is not repeated.
    Any other kind has its own radii, which ``system.json`` does not record, so it is refused
    rather than dropped.

    Raises
    ------
    ValueError
        If the surface has an aperture other than none, floating, or circular from the axis.
    """
    kind = row.get("aperture_type", "None")
    if kind == "None":
        return None
    if kind == "FloatingAperture":
        return RadialAperture(r_max=float(row["semi_diameter_mm"]))
    if kind == "CircularAperture" and row.get("aperture_min_radius_mm") == 0.0:
        radius_mm = float(row["aperture_max_radius_mm"])
        if row.get("is_stop") and abs(2.0 * radius_mm - pupil_diameter_mm) < GEOMETRY_TOLERANCE_MM:
            return None
        return RadialAperture(r_max=radius_mm)
    raise ValueError(f"surface {row['surface']} has a {kind}, which is not rebuilt")


def image_aperture_stops_nothing(folder: Path, row: dict[str, Any]) -> bool:
    """Whether the image surface has a rectangular aperture that stops none of Zemax's rays.

    A run does not record a rectangle's size, so it cannot be rebuilt. Where no ray of the run
    was stopped by it (Zemax's vignette code is the number of the surface that stopped a ray),
    leaving it out changes nothing (FTH100-1064: 72 mm square, the farthest ray at 35 mm).
    """
    if row.get("aperture_type") != "RectangularAperture":
        return False
    with (folder / "rays_at_image.csv").open(encoding="utf-8") as handle:
        codes = {int(float(ray["vignetteCode"])) for ray in csv.DictReader(handle)}
    return int(row["surface"]) not in codes


def gaussian_sigma(factor: float) -> float:
    """Optiland's Gaussian ``sigma`` for Zemax's Gaussian apodization factor ``G``.

    Zemax: amplitude ``exp(-G r**2)`` over the normalised pupil radius ``r``, so intensity
    ``exp(-2 G r**2)`` (G = 1 puts the 1/e**2 intensity at the rim). Optiland: intensity
    ``exp(-r**2 / (2 sigma**2))``. Equal when ``sigma = 1 / (2 sqrt(G))``.
    """
    if factor <= 0:
        raise ValueError(f"a Gaussian apodization factor must be positive, not {factor}")
    return 1.0 / (2.0 * np.sqrt(factor))


def set_apodization(optic: Optic, kind: str, factor: float) -> None:
    """Give ``optic`` Zemax's apodization (``system.json``): uniform or Gaussian."""
    if kind == "Uniform":
        return
    if kind != "Gaussian":
        raise ValueError(f"apodization {kind} is not rebuilt")
    optic.updater.set_apodization(GaussianApodization(sigma=gaussian_sigma(factor)))


def loader(surrogates: Path = SURROGATES) -> Any:
    """A system loader for ``compare_optiland.main``: ``(design_dir, system) -> Optic``."""

    def load(design_dir: Path, system: str) -> Optic:
        surrogate = surrogate_file.read(surrogate_path(design_dir, surrogates))
        folder = zemax_reference.reference_folder(design_dir) / system
        settings = json.loads((design_dir / "zemax_analyses.json").read_text(encoding="utf-8"))
        design = json.loads((design_dir / "design.json").read_text(encoding="utf-8"))
        moved = SETTING in settings or bool(design.get("image_beyond_box_air_gap"))
        as_one = settings.get(BOXES_AS_ONE, {}).get("boxes")
        return build_like_zemax(surrogate, folder, lenses_inserted=moved, as_one=as_one)

    return load
