"""A black-box design built in RayCrafter from parts, as a user would (evaluation #26, raycrafter #266).

RayCrafter cannot read the vendor's file (an encrypted black box), so this builds the same
system with the ``Bench`` a person uses: the box from RayCrafter's catalogue (vendor "Whitebox",
e.g. "Thorlabs LSM54-850"), any lenses behind it from the Thorlabs catalogue, the beam, fields
and wavelengths of our own Zemax run, and the image plane where Zemax has it. The numbers then
come from RayCrafter alone: nothing here traces a ray.

Where Zemax's run is the reference (``Zemax_reference_output/<system>/``):

* Zemax's surface 1 (the stop, the box's input plane) is where the source plane is, so every
  distance of the run is measured from it (``surrogate_system.surface_positions_mm``).
* The beam is Zemax's entrance pupil diameter. Zemax's field angles are beams through the centre
  of surface 1 (no ray aiming), RayCrafter's beams with no offset at the source plane. The
  primary wavelength carries every angle; each other wavelength is an on-axis beam, as
  RayCrafter's own file import does.
* A Gaussian apodization ``exp(-G rho**2)`` of amplitude is a Gaussian beam of fill factor
  ``1 / sqrt(G)`` (RayCrafter's fill factor is the 1/e**2 diameter over the edge's).
* Lenses a design inserts behind the box (``design.json``'s ``raycrafter_lenses``) are catalogue
  parts at the z of Zemax's first surface of each; ``turned_round`` flips one.

Anything a user could not do here is an error that stops the build, never a workaround: the
caller records it as a Fail row.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any

from raycrafter import Bench
from raycrafter.lenscatalog import whitebox

from evaluation_tools.blackbox import surrogate_system
from evaluation_tools.blackbox.pupil import entrance_pupil_diameter_of_run_mm
from evaluation_tools.from_zemax import zemax_reference

WHITEBOX = "Whitebox"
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


def set_beams(bench: Bench, description: dict) -> None:
    """Give the bench Zemax's beams: its angles at the primary wavelength, each other
    wavelength on axis, all as wide as the entrance pupil and centred on the source plane.

    Raises
    ------
    ValueError
        If Zemax's aperture is not an entrance pupil diameter (or float by stop size with the
        stop on surface 1, which is the same), or its fields are not angles.
    """
    if description["field_type"] != "Angle":
        raise ValueError(f"field type {description['field_type']} is not rebuilt")
    diameter_mm = entrance_pupil_diameter_of_run_mm(description)
    wavelengths = description["wavelengths_um"]
    primary_nm = 1000.0 * next(w["wavelength"] for w in wavelengths if w["primary"])
    beams = [
        {
            "angle_deg": float(field["y"]),
            "angle_x_deg": float(field["x"]),
            "wavelength_nm": primary_nm,
        }
        for field in description["fields"]
    ]
    beams += [
        {"angle_deg": 0.0, "wavelength_nm": 1000.0 * w["wavelength"]}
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
        z of the box's front in Zemax, from surface 1 (where the box was put).
    output_plane_z_mm : float
        z of the surface after the box in Zemax, from surface 1.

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
        The ``Bench`` (surface 1 of Zemax at z = 0 mm, as the source plane), and one note per
        step taken.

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
    box = next(
        row["surface"]
        for row in description["surfaces"]
        if row["type"] == surrogate_system.BLACK_BOX
    )

    bench = Bench(empty=True)
    notes = []
    set_beams(bench, description)  # first: a box accepts only wavelengths it was fitted at
    part = box_part_number(bench, design.get("black_box") or design["name"])
    box_front_mm = z[box] - origin_mm
    element = place(bench, part, box_front_mm, WHITEBOX)
    check_box_geometry(part, element.back_z_mm, box_front_mm, z[box + 1] - origin_mm)
    notes.append(f"{part} (vendor {WHITEBOX}) with its front at z = {element.front_z_mm:g} mm")
    for lens in design.get("raycrafter_lenses", []):
        front_mm = z[lens["first_surface"]] - origin_mm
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
    # The source plane is Zemax's surface 1; adding the box moved it with the first lens
    bench.lock_source_gap(False)
    bench.set_source_z(0.0)
    bench.set_image_z(z[numbers[-1]] - origin_mm)
    notes.append(f"source plane at z = 0 mm, image plane at z = {bench.image_z_mm:g} mm")
    return bench, notes
