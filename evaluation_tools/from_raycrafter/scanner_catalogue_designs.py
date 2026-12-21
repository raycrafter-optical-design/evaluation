"""Designs built from catalogue scanners (raycrafter #451, #483), so they can be rebuilt.

- ``gvs002_clipping``: a Thorlabs GVS002 close-coupled pair (its two polygon plates, 9.84 mm
  apart) under the 5 mm collimated beam it is rated for, at 550 nm, each mirror scanning -20, 0
  and +20 degrees (optical), all 9 pairs of angles; then an ideal f = 50 mm lens and the image at
  its focus. At rest nothing is cut; at the scan's corners the plates cut over a third of the
  beam. Save ZMX writes each plate as the rectangle centred on the mirror that
  holds it (Zemax takes a polygon only from a ``.uda`` file, which is not written); for this beam
  RayCrafter's trace cuts exactly the same rays with those rectangles as with the polygons, so
  Zemax's clipping checks RayCrafter's (``main`` checks it again).
- ``parabolic_scan_engine_catalogue``: RayCrafter's example "Parabolic scan engine (catalogue
  parts)", the parabolic scan engine built by hand from two Thorlabs MPD249-P01 off-axis
  parabolas between a QS7X-AG and a QS7Y-AG galvo (``raycrafter.core.examples``).

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.scanner_catalogue_designs
"""

from __future__ import annotations

import dataclasses
import tempfile
from pathlib import Path

from raycrafter import Bench
from raycrafter.core import examples
from raycrafter.core.project_file import save_project
from raycrafter.core.state import MirrorShape, OpticalState, PlacedMirror

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
GVS002_NAME = "gvs002_clipping"
PSE_NAME = "parabolic_scan_engine_catalogue"
BEAM_MM = 5.0  # the GVS002's rated beam
SCAN_DEG = 20.0  # optical, each way (the part allows 25; beyond 20 the corners differ)
SCAN_ANGLES = 3
FIRST_MIRROR_Z_MM = 40.0
SCAN_LENS_FOCAL_MM = 50.0
RINGS = 16  # rays for the polygon-against-rectangle check


def gvs002_clipping() -> Bench:
    """The GVS002 pair under a 7 mm beam, then an ideal scan lens (module docstring)."""
    bench = Bench(empty=True)
    bench.add_scanner("GVS002", z_mm=FIRST_MIRROR_Z_MM)
    for element in bench.elements:
        if element.kind == "fold_mirror":
            bench.set_mirror_scan(element.index, max_angle_deg=SCAN_DEG, angle_count=SCAN_ANGLES)
    bench.set_field(0, diameter_mm=BEAM_MM, wavelength_nm=550.0)
    last_mirror_z = max(element.z for element in bench.state().elements)
    lens_z = last_mirror_z + SCAN_LENS_FOCAL_MM
    bench.add_paraxial_lens(SCAN_LENS_FOCAL_MM, front_z_mm=lens_z, diameter_mm=60.0)
    bench.set_image_z(lens_z + SCAN_LENS_FOCAL_MM)
    return bench


def as_written_to_zmx(state: OpticalState) -> OpticalState:
    """The bench with each polygon plate replaced by the centred rectangle Save ZMX writes,
    and no longer a catalogue part (which would bring the polygon back on loading)."""
    state = dataclasses.replace(state, elements=list(state.elements))
    for index, element in enumerate(state.elements):
        if isinstance(element, PlacedMirror) and element.shape == MirrorShape.POLYGON:
            assert element.scan is not None
            state.elements[index] = dataclasses.replace(
                element,
                shape=MirrorShape.RECTANGLE,
                outline_mm=None,
                width_mm=2.0 * element.half_width_mm,
                length_mm=2.0 * element.half_length_mm,
                scan=dataclasses.replace(element.scan, part=None),
            )
    return state


def rays_through(bench: Bench) -> list[tuple[int, int]]:
    """For each field (scan position): the measuring rays and the drawn rays that get through."""
    return [(len(spot.position_x), spot.pattern_rays_through) for spot in bench.spots(rings=RINGS)]


def main() -> None:
    """Write the designs' projects; check that the GVS002's rectangles cut what its polygons do."""
    bench = gvs002_clipping()
    folder = FROM_RAYCRAFTER / GVS002_NAME
    folder.mkdir(exist_ok=True)
    bench.save_project(folder / f"{GVS002_NAME}.raycrafter")
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "rectangles.raycrafter"
        save_project(as_written_to_zmx(bench.state()), path)
        rectangles = Bench.from_project(path)
        polygon_rays, rectangle_rays = rays_through(bench), rays_through(rectangles)
    print(f"{GVS002_NAME}: rays through (measuring, drawn of 817) per scan position")
    print(f"  polygons:   {polygon_rays}")
    print(f"  rectangles: {rectangle_rays}")
    if polygon_rays != rectangle_rays:
        raise SystemExit("The rectangles cut different rays: Zemax would not check the polygons.")

    folder = FROM_RAYCRAFTER / PSE_NAME
    folder.mkdir(exist_ok=True)
    save_project(examples.parabolic_scan_engine_catalogue(), folder / f"{PSE_NAME}.raycrafter")
    print(f"{PSE_NAME}: written")


if __name__ == "__main__":
    main()
