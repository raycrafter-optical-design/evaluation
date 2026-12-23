"""The three benches of raycrafter #552, so that they can be rebuilt.

Each has something at or in front of its source plane that RayCrafter's ZMX import used to lose,
so the comparison also imports the exported file again (``zmx_round_trip.py``) and sets that
against Zemax:

- ``cube_source_on_entry_face_in_water``: a Thorlabs DFM1/M cage cube (no insert) from z = 10 mm,
  the source plane on its entry face, the beams starting in water: 5 mm, 550 nm, at 0 and 2
  degrees in the water; an AC254-100-A behind the cube, the image 95 mm behind the lens. The water
  ends at the cube's entry face. The import read the file back in air (a 2 degree beam at 3.46 mm,
  not 4.62 mm); since #552 it puts the source plane 1e-6 mm in front of the face.
- ``cube_source_on_entry_face_in_water_filled_stop``: the same with an 8 mm aperture 10 mm behind
  the lens as the stop, which the fields fill. Save ZMX now marks the source plane even with no
  gap in front of the first element.
- ``aperture_in_front_of_source_tilted_beams``: a 3 mm aperture 8 mm in front of the source plane,
  in air, and an AC254-100-A 20 mm behind the source plane, under 4 mm beams at 0, 4 and 8
  degrees, the image at the best focus. The bench clips the rays carried back to the aperture: it
  narrows every beam, and cuts the 8 degree one on its side too (shifted 1.12 mm there, so its
  chief ray still gets through). The import left that aperture out, so every ray got through;
  since #552 it is kept in front of the source plane.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.source_plane_designs [name ...]
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from raycrafter.api import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
CUBE_FRONT_Z_MM = 10.0
WAVELENGTH_NM = 550.0


def cube_source_on_entry_face_in_water() -> Bench:
    """The cage cube with the source plane on its entry face, the beams in water (#552)."""
    bench = Bench(empty=True)
    bench.set_field(0, diameter_mm=5.0, angle_deg=0.0, wavelength_nm=WAVELENGTH_NM)
    bench.add_field(angle_deg=2.0)
    bench.add_instrument(
        "cage_cube", front_z_mm=CUBE_FRONT_Z_MM, part="DFM1/M", insert="nothing", entry_face="-z"
    )
    bench.add_lens("AC254-100-A")
    bench.set_source_medium("water")
    bench.set_image_z(bench.elements[-1].back_z_mm + 95.0)
    bench.set_source_z(CUBE_FRONT_Z_MM)
    return bench


def cube_source_on_entry_face_in_water_filled_stop() -> Bench:
    """The same, with an 8 mm aperture behind the lens as a stop the fields fill (#552)."""
    bench = cube_source_on_entry_face_in_water()
    bench.add_aperture(diameter_mm=8.0)
    bench.set_stop(len(bench.elements) - 1)
    bench.set_fields_fill_stop(True)
    bench.set_source_z(CUBE_FRONT_Z_MM)
    return bench


def aperture_in_front_of_source_tilted_beams() -> Bench:
    """A 3 mm aperture 8 mm in front of the source plane, clipping tilted beams (#552, #561)."""
    bench = Bench(empty=True)
    bench.set_field(0, diameter_mm=4.0, angle_deg=0.0, wavelength_nm=WAVELENGTH_NM)
    bench.add_field(angle_deg=4.0)
    bench.add_field(angle_deg=8.0)
    bench.add_aperture(front_z_mm=12.0, diameter_mm=3.0)
    bench.add_lens("AC254-100-A", front_z_mm=40.0)
    bench.set_source_z(20.0)
    bench.set_image_z(round(bench.autofocus(), 3))
    return bench


DESIGNS: dict[str, Callable[[], Bench]] = {
    "cube_source_on_entry_face_in_water": cube_source_on_entry_face_in_water,
    "cube_source_on_entry_face_in_water_filled_stop": (
        cube_source_on_entry_face_in_water_filled_stop
    ),
    "aperture_in_front_of_source_tilted_beams": aperture_in_front_of_source_tilted_beams,
}


def main(names: list[str] | None = None) -> None:
    """Write the designs' ``.raycrafter`` files (only those named, if any are)."""
    for name, build in DESIGNS.items():
        if names and name not in names:
            continue
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        bench = build()
        bench.save_project(str(folder / f"{name}.raycrafter"))
        print(f"{name}: written, image at z = {bench.image_z_mm:.4f} mm")


if __name__ == "__main__":
    main(sys.argv[1:])
