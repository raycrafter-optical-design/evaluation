"""Three designs of things RayCrafter's ZMX export learnt on 2026-12-22, so they can be rebuilt.

All are invented benches round a Thorlabs AC254-100-A achromat (f = 100.1 mm).

- ``plate_tilt_in_water`` (raycrafter #525): water behind the lens up to a 3 mm N-BK7 window turned
  6 degrees about x, air behind it. The file has a tilted plate with a different medium on each
  side. The image plane is at the best focus. Until 2026-12-23 the window was turned 20 degrees
  and the image plane was 1 mm in front of the focus: 2.7 waves RMS, where no Strehl ratio or MTF
  means anything. At 6 degrees it is a misaligned window, about 0.2 waves RMS, nearly all the
  plate's astigmatism (evaluation #225, WP3d).
- ``two_folds_in_water`` (raycrafter #201): two fold mirrors, both standing in water, out of plane.
- ``conic_image_paraboloid_r4`` (raycrafter #195): the lens in air onto a concave image surface, a
  paraboloid with an r^4 term, under beams at 0, 5 and 10 degrees.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.liquid_and_curved_image_designs [name ...]
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from raycrafter.api import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
LENS = "AC254-100-A"
LENS_FRONT_Z_MM = 100.0
BEAM_DIAMETER_MM = 10.0
PLATE_TILT_DEG = 6.0  # RayCrafter (pin 492ce4a9): 0.217 waves RMS at the best focus, Strehl 0.19


def achromat_bench(wavelength_nm: float) -> Bench:
    """The achromat alone, under one 10 mm beam on the axis."""
    bench = Bench(empty=True)
    bench.add_lens(LENS, front_z_mm=LENS_FRONT_Z_MM)
    bench.set_field(0, diameter_mm=BEAM_DIAMETER_MM, angle_deg=0.0, wavelength_nm=wavelength_nm)
    return bench


def plate_tilt_in_water() -> Bench:
    """A tilted window with water in front of it and air behind."""
    bench = achromat_bench(550.0)
    bench.add_window(front_z_mm=150.0, diameter_mm=25.4, thickness_mm=3.0, material="N-BK7")
    bench.set_gap_medium(0, "water")
    bench.set_plate_tilt(1, PLATE_TILT_DEG, axis="x")
    bench.set_image_z(round(bench.autofocus(), 3))
    return bench


def two_folds_in_water() -> Bench:
    """Two mirrors in the water that fills the space from the lens to the image."""
    bench = achromat_bench(550.0)
    bench.add_mirror(130.0, incidence_deg=45.0, turn_deg=90.0, diameter_mm=25.4)
    bench.add_mirror(160.0, incidence_deg=30.0, turn_deg=0.0, diameter_mm=25.4)
    bench.set_gap_medium(0, "water")
    bench.add_field(angle_deg=2.0)
    bench.set_image_z(280.4)
    return bench


def conic_image_paraboloid_r4() -> Bench:
    """A concave paraboloid with an r^4 term as the image surface."""
    bench = achromat_bench(587.6)
    bench.set_image_z(bench.elements[0].back_z_mm + 97.0)
    bench.set_image_radius(-40.0, conic=-1.0, aspheric_coefficients=[0.0, -2e-6])
    bench.add_field(angle_deg=5.0)
    bench.add_field(angle_deg=10.0)
    return bench


DESIGNS: dict[str, Callable[[], Bench]] = {
    "plate_tilt_in_water": plate_tilt_in_water,
    "two_folds_in_water": two_folds_in_water,
    "conic_image_paraboloid_r4": conic_image_paraboloid_r4,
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
