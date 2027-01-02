"""A black-box design built in RayCrafter from parts, as a user would (evaluation #26, raycrafter #266).

RayCrafter cannot read the vendor's file (an encrypted black box), so this builds the same
system with the ``Bench`` a person uses: the box from RayCrafter's catalogue (vendor "Whitebox",
e.g. "Thorlabs LSM54-850"), any lenses behind it from the Thorlabs catalogue, the beam, fields
and wavelengths of our own Zemax run, and the image plane where Zemax has it. The numbers then
come from RayCrafter alone: nothing here traces a ray.

Where Zemax's run is the reference (``Zemax_reference_output/<system>/``):

* Zemax's surface 1 (the stop, the box's input plane) is where the source plane is, so every
  distance of the run is measured from it (``surrogate_system.surface_positions_mm``). Where the
  box's body starts in front of its input plane (Cousa: its back aperture is 1 mm inside the
  barrel), the source plane cannot be inside the box: it is at the box's front, and the whole
  bench is moved along by what the first lens needs (``front_shift_mm``).
* The beam is Zemax's entrance pupil diameter. Zemax's field angles are beams through the centre
  of surface 1 (no ray aiming), RayCrafter's beams with no offset at the source plane. Where the
  source plane is in front of surface 1 (above), each beam is given the offset that brings its
  chief ray to the centre of surface 1, as a user does to centre a beam on the back aperture
  (``chief_ray_offset_mm``). The primary wavelength carries every angle; each other wavelength is
  an on-axis beam, as RayCrafter's own file import does.
* A file with two boxes and the stop between them (the Avocado, ``boxes_as_one.py``) is one part in
  RayCrafter. Zemax aims each field's beam at the stop inside, so it crosses surface 1 off its
  centre: each beam gets the height there of Zemax's own chief ray, and the width of Zemax's
  on-axis beam (``aimed_beams``).
* A Gaussian apodization ``exp(-G rho**2)`` of amplitude is a Gaussian beam of fill factor
  ``1 / sqrt(G)`` (RayCrafter's fill factor is the 1/e**2 diameter over the edge's).
* Lenses a design inserts behind the box (``design.json``'s ``raycrafter_lenses``) are catalogue
  parts at the z of Zemax's first surface of each; ``turned_round`` flips one.
* A cover glass behind it (``raycrafter_coverslip``) is a RayCrafter window, as wide and thick as
  Zemax's and of the material the design names (RayCrafter has no old BK7), at the z of Zemax's
  surface of its front face (and the image plane no nearer than the bench allows, with the
  evaluation plane at Zemax's image: see ``build``). ``raycrafter_image_medium`` fills the gap
  from the last element to the image plane with that medium (RayCrafter's own water), as Zemax's
  glass there is.

Anything a user could not do here is an error that stops the build, never a workaround: the
caller records it as a Fail row.
"""

from __future__ import annotations

import json
import math
import warnings
from pathlib import Path
from typing import Any, Callable

from raycrafter import Bench
from raycrafter.lenscatalog import whitebox

from evaluation_tools.blackbox import surrogate_system
from evaluation_tools.blackbox.pupil import (
    AimedBeams,
    aimed_beams,
    entrance_pupil_diameter_of_run_mm,
)
from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.from_zemax.compare_raycrafter import beam_angles_deg
from evaluation_tools.from_zemax.zemax_settings import BOXES_AS_ONE, SETTINGS_FILE

WHITEBOX = "Whitebox"
FIRST_LENS_FRONT_MIN_MM = 1.0  # the nearest the bench puts a first lens to the axis's start
MIN_IMAGE_GAP_MM = 1.0  # the nearest the bench puts the image plane to the last element
PLACEMENT_TOLERANCE_MM = 1e-6  # RayCrafter's placement against Zemax's surfaces
SYSTEM = "own_fields"


def box_part_number(bench: Bench, name: str) -> str:
    """The catalogue key of the black box ``name`` (e.g. "LSM54-850" is "Thorlabs LSM54-850").

    Raises
    ------
    KeyError
        If RayCrafter has no black box of that name, or several.
    """
    found = [
        entry.part_number
        for entry in bench.search_lenses(name)
        if entry.vendor == WHITEBOX and entry.part_number.endswith(name)
    ]
    if len(found) != 1:
        raise KeyError(f"expected one Whitebox part named {name}, RayCrafter lists {found}")
    return found[0]


def zemax_description(design_dir: Path, system: str = SYSTEM) -> tuple[dict, Path]:
    """Zemax's ``system.json`` of a run folder, and the folder."""
    folder = zemax_reference.reference_folder(design_dir) / system
    return json.loads((folder / "system.json").read_text(encoding="utf-8")), folder


def chief_ray_offset_mm(angle_deg: float, distance_mm: float) -> float:
    """The height at the source plane of a beam whose chief ray, at ``angle_deg`` to the axis,
    crosses the axis ``distance_mm`` further on (Zemax's beams cross the centre of surface 1)."""
    return -distance_mm * math.tan(math.radians(angle_deg))


def set_beams(
    bench: Bench,
    description: dict,
    to_surface_1_mm: float = 0.0,
    folder: Path | None = None,
    aimed: AimedBeams | None = None,
) -> None:
    """Give the bench Zemax's beams: its angles at the primary wavelength, each other
    wavelength on axis, all as wide as the entrance pupil. Each angled beam's chief ray crosses
    the axis ``to_surface_1_mm`` after the source plane, at Zemax's surface 1. Fields given as
    real image heights are set as the angles of Zemax's chief rays, read from the run's
    ``folder``. With ``aimed``, the beams have its width and cross surface 1 at its heights.

    Raises
    ------
    ValueError
        If (without ``aimed``) Zemax's aperture is not an entrance pupil diameter (or float by stop size with the
        stop on surface 1, which is the same), or its fields are neither angles nor real image
        heights along y.
    """
    fields = [(float(field["x"]), float(field["y"])) for field in description["fields"]]
    if description["field_type"] == "RealImageHeight" and folder and not any(x for x, _ in fields):
        fields = [(0.0, float(angle)) for angle in beam_angles_deg(folder)[1]]
    elif description["field_type"] != "Angle":
        raise ValueError(f"field type {description['field_type']} is not rebuilt")
    if aimed is None:
        diameter_mm = entrance_pupil_diameter_of_run_mm(description)
        at_surface_1_mm = [(0.0, 0.0)] * len(fields)
    else:
        diameter_mm, at_surface_1_mm = aimed.diameter_mm, aimed.chief_mm
    wavelengths = description["wavelengths_um"]
    primary_nm = 1000.0 * next(w["wavelength"] for w in wavelengths if w["primary"])
    beams = [
        {
            "angle_deg": y_deg,
            "angle_x_deg": x_deg,
            "offset_mm": y_mm + chief_ray_offset_mm(y_deg, to_surface_1_mm),
            "offset_x_mm": x_mm + chief_ray_offset_mm(x_deg, to_surface_1_mm),
            "wavelength_nm": primary_nm,
        }
        for (x_deg, y_deg), (x_mm, y_mm) in zip(fields, at_surface_1_mm, strict=True)
    ]
    beams += [
        # add_field copies the field before it, so the offsets are set again
        {
            "angle_deg": 0.0,
            "offset_mm": 0.0,
            "offset_x_mm": 0.0,
            "wavelength_nm": 1000.0 * w["wavelength"],
        }
        for w in wavelengths
        if not w["primary"]
    ]
    for number, beam in enumerate(beams):
        if number == 0:
            bench.set_field(0, diameter_mm=diameter_mm, **beam)
        else:
            bench.add_field(diameter_mm=diameter_mm, **beam)
    bench.select_field(0)  # the summary's wavelength is that of the selected field
    if description["apodization"] == "Gaussian":
        bench.set_beam_profile(
            "gaussian", fill_factor=1.0 / float(description["apodization_factor"]) ** 0.5
        )
    elif description["apodization"] != "Uniform":
        raise ValueError(f"apodization {description['apodization']} is not rebuilt")


def place(bench: Bench, part_number: str, front_z_mm: float, vendor: str | None = None) -> Any:
    """``Bench.add_lens``, checking that it went where asked (it moves a lens that does not fit).

    Raises
    ------
    ValueError
        If the lens is not at ``front_z_mm``.
    """
    element = bench.add_lens(part_number, front_z_mm=front_z_mm, vendor=vendor)
    if abs(element.front_z_mm - front_z_mm) > PLACEMENT_TOLERANCE_MM:
        raise ValueError(
            f"{part_number} was asked for z = {front_z_mm} mm and put at {element.front_z_mm} mm"
        )
    return element


def add_coverslip(
    bench: Bench, design: dict, description: dict, z: dict, bench_z: Callable[[float], float]
) -> str:
    """Put the design's cover glass on the bench as a window, and say what was done.

    Parameters
    ----------
    bench : Bench
        The bench, with everything in front of the cover glass on it.
    design : dict
        ``design.json``: ``raycrafter_coverslip`` has ``zemax_surface`` (its front face),
        ``thickness_mm`` and ``raycrafter_window`` (the material); ``zemax_glass`` is only said.
    description : dict
        Zemax's ``system.json``, from which the window's diameter (its surface's clear one) is read.
    z : dict
        Zemax's surface positions (mm).
    bench_z : callable
        z on the bench of a z in Zemax's run.

    Raises
    ------
    ValueError
        If the window is not where Zemax's surface is, or its back face is not on Zemax's next
        surface.
    """
    coverslip = design["raycrafter_coverslip"]
    surface = coverslip["zemax_surface"]
    front_mm = bench_z(z[surface])
    diameter_mm = 2.0 * next(
        row["semi_diameter_mm"] for row in description["surfaces"] if row["surface"] == surface
    )
    window = bench.add_window(
        front_z_mm=front_mm,
        diameter_mm=diameter_mm,
        thickness_mm=coverslip["thickness_mm"],
        material=coverslip["raycrafter_window"],
    )
    back_mm = bench_z(z[surface + 1])
    if abs(window.front_z_mm - front_mm) > PLACEMENT_TOLERANCE_MM or (
        abs(window.back_z_mm - back_mm) > PLACEMENT_TOLERANCE_MM
    ):
        raise ValueError(
            f"the window was put at z = {window.front_z_mm} to {window.back_z_mm} mm, "
            f"Zemax's surfaces are at {front_mm} and {back_mm} mm"
        )
    medium = design.get("raycrafter_image_medium")
    if medium:
        bench.set_gap_medium(window.index, medium)
    behind = f", with {medium} behind it" if medium else ""
    return (
        f"a {coverslip['thickness_mm']:g} mm {coverslip['raycrafter_window']} window "
        f"({coverslip['zemax_glass']} in Zemax) with its front at z = {window.front_z_mm:g} "
        f"mm{behind}"
    )


def check_box_geometry(
    part_number: str, back_z_mm: float, front_z_mm: float, output_plane_z_mm: float
) -> None:
    """Check that RayCrafter's box is where Zemax's is: its surrogate's input plane (where the
    fit was made) on Zemax's surface 1, and its output plane where Zemax's next surface is.

    Parameters
    ----------
    part_number : str
        The box's catalogue key.
    back_z_mm : float
        z of the box's back on the bench, from ``add_lens``.
    front_z_mm : float
        z of the box's front in Zemax, from surface 1 (negative if the box starts in front of it).
    output_plane_z_mm : float
        z on the bench of the surface after the box in Zemax.

    Raises
    ------
    ValueError
        If either is more than ``PLACEMENT_TOLERANCE_MM`` out.
    """
    fitted_front_mm = whitebox.surrogate(part_number).lens_front_z_mm
    if abs(fitted_front_mm - front_z_mm) > PLACEMENT_TOLERANCE_MM:
        raise ValueError(
            f"{part_number}: its input plane is {fitted_front_mm} mm before the box's front, "
            f"Zemax's surface 1 is {front_z_mm} mm before it"
        )
    if abs(back_z_mm - output_plane_z_mm) > PLACEMENT_TOLERANCE_MM:
        raise ValueError(
            f"{part_number}: RayCrafter's output plane is at {back_z_mm} mm, Zemax's at "
            f"{output_plane_z_mm} mm"
        )


def has_boxes_as_one(design_dir: Path) -> bool:
    """Whether the design's file has several black boxes, with the stop between them, that one
    surrogate stands for (``boxes_as_one`` in ``zemax_analyses.json``)."""
    settings = design_dir / SETTINGS_FILE
    return settings.exists() and BOXES_AS_ONE in json.loads(settings.read_text(encoding="utf-8"))


def build(design_dir: Path, system: str = SYSTEM) -> tuple[Bench, list[str]]:
    """The design in RayCrafter, built from parts, and what was done (for the page).

    Parameters
    ----------
    design_dir : pathlib.Path
        ``designs/blackbox/<lens>``: its ``design.json`` names the box (``black_box``, or the
        design's own name) and any ``raycrafter_lenses`` behind it, each ``{"part_number",
        "first_surface", "turned_round"}`` with the number of Zemax's first surface of it.
    system : str
        The run folder in ``Zemax_reference_output/``.

    Returns
    -------
    tuple
        The ``Bench`` (surface 1 of Zemax at z = 0 mm, as the source plane, unless the box
        starts in front of it: see the module's text), and one note per step taken.

    Raises
    ------
    ValueError
        If RayCrafter places a part anywhere but where Zemax has it, or cannot take the beam.
    KeyError
        If the box is not in RayCrafter's catalogue.
    """
    warnings.filterwarnings("ignore")
    description, folder = zemax_description(design_dir, system)
    design = json.loads((design_dir / "design.json").read_text(encoding="utf-8"))
    z = surrogate_system.surface_positions_mm(folder)
    origin_mm = z[1]
    numbers = [row["surface"] for row in zemax_reference.traced_surfaces(description)]
    boxes = [
        row["surface"]
        for row in description["surfaces"]
        if row["type"] == surrogate_system.BLACK_BOX
    ]
    box, last_box = boxes[0], boxes[-1]
    settings = design_dir / SETTINGS_FILE
    as_one = None
    if settings.exists():
        as_one = json.loads(settings.read_text(encoding="utf-8")).get(BOXES_AS_ONE)
    if boxes != (as_one["boxes"] if as_one else [box]):
        raise ValueError(f"Zemax's run has black boxes on surfaces {boxes}, not as the design says")

    # Where the box's body starts before surface 1 (its input plane is inside the barrel), the
    # source plane cannot be inside the box, so the bench starts at the box's front instead.
    front_shift_mm = max(0.0, FIRST_LENS_FRONT_MIN_MM - (z[box] - origin_mm))
    source_z_mm = min(0.0, z[box] - origin_mm) + front_shift_mm

    def bench_z(zemax_z_mm: float) -> float:
        """z on the bench of a z in Zemax's run."""
        return zemax_z_mm - origin_mm + front_shift_mm

    bench = Bench(empty=True)
    notes = []
    # First: a box accepts only wavelengths it was fitted at
    aimed = aimed_beams(folder) if as_one else None
    set_beams(bench, description, bench_z(z[1]) - source_z_mm, folder, aimed)
    part = box_part_number(bench, design.get("black_box") or design["name"])
    box_front_mm = bench_z(z[box])
    element = place(bench, part, box_front_mm, WHITEBOX)
    turned_back = ""
    if element.flipped:
        # A tube lens comes on the bench flipped (raycrafter 85336285): its image side to the
        # light, for a scanning microscope. Zemax's run sends the light into the box as the
        # vendor fitted it, from the collimated side, so turn it back, as a user would.
        element = bench.flip_lens(element.index)
        if abs(element.front_z_mm - box_front_mm) > PLACEMENT_TOLERANCE_MM:
            raise ValueError(f"turning {part} back moved it to {element.front_z_mm}")
        turned_back = " (it comes on the bench flipped: turned back to the way Zemax has it)"
    check_box_geometry(part, element.back_z_mm, z[box] - z[1], bench_z(z[last_box + 1]))
    notes.append(
        f"{part} (vendor {WHITEBOX}) with its front at z = {element.front_z_mm:g} mm{turned_back}"
    )
    if aimed:
        notes.append(
            f"one part for the file's {len(boxes)} boxes and the stop between them; beams "
            f"{aimed.diameter_mm:.4g} mm wide, each crossing the front where Zemax's chief ray does, as "
            "Zemax aims them at the stop inside"
        )
    for lens in design.get("raycrafter_lenses", []):
        front_mm = bench_z(z[lens["first_surface"]])
        element = place(bench, lens["part_number"], front_mm)
        if lens.get("turned_round"):
            element = bench.flip_lens(element.index)
            if abs(element.front_z_mm - front_mm) > PLACEMENT_TOLERANCE_MM:
                raise ValueError(
                    f"turning {lens['part_number']} round moved it to {element.front_z_mm}"
                )
        turned = ", turned round" if lens.get("turned_round") else ""
        notes.append(
            f"{lens['part_number']} with its front at z = {element.front_z_mm:g} mm{turned}"
        )
    if "raycrafter_coverslip" in design:
        notes.append(add_coverslip(bench, design, description, z, bench_z))
    # The source plane is Zemax's surface 1, or the box's front where that is behind it; adding
    # the box moved it with the first lens
    bench.lock_source_gap(False)
    bench.set_source_z(source_z_mm)
    image_mm = bench_z(z[numbers[-1]])
    last_back_mm = bench.elements[-1].back_z_mm
    if image_mm >= last_back_mm + MIN_IMAGE_GAP_MM:
        bench.set_image_z(image_mm)
        notes.append(
            f"source plane at z = {source_z_mm:g} mm, image plane at z = {bench.image_z_mm:g} mm"
        )
    else:
        # RayCrafter keeps the image plane this far behind the last element; the analyses are
        # worked out on the evaluation plane, which a user puts where Zemax's image is
        bench.set_image_z(last_back_mm + MIN_IMAGE_GAP_MM)
        bench.evaluation_plane = image_mm
        notes.append(
            f"source plane at z = {source_z_mm:g} mm, image plane at its nearest, "
            f"z = {bench.image_z_mm:g} mm ({MIN_IMAGE_GAP_MM:g} mm behind the last element), and the "
            f"evaluation plane at Zemax's image, z = {image_mm:g} mm"
        )
    if bench_z(z[1]) > source_z_mm:
        notes.append(
            f"the box's input plane (Zemax's surface 1) is {bench_z(z[1]) - source_z_mm:g} mm "
            "inside the box, so each beam is offset to cross the axis there"
        )
    return bench, notes
