"""The design of a rectangular aperture and a rectangular glass block (raycrafter #23), so that it
can be rebuilt.

``rectangular_aperture_and_block``: a collimated 30 mm beam at 587.6 nm meets a 20 x 12 mm
aperture, then a 14 x 25 mm N-BK7 block 25 mm thick, then an ideal lens (f = 100 mm) with the
image at its focus. On the axis the aperture cuts the beam in y and the block cuts it in x, so
14 x 12 mm gets through and both rectangles, each the right way round, are needed for that. At 8
degrees (in y) the block's top edge cuts the light too.

Run from the repository root to write the ``.raycrafter`` file (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.rectangular_opening_designs
"""

from __future__ import annotations

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

NAME = "rectangular_aperture_and_block"
FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
APERTURE_Z_MM = 20.0
APERTURE_SIDES_MM = (20.0, 12.0)  # along x and y, as the block's
BLOCK_Z_MM = 60.0
BLOCK_SIDES_MM = (14.0, 25.0)
BLOCK_THICKNESS_MM = 25.0
LENS_Z_MM = 100.0
LENS_DIAMETER_MM = 50.0
FOCAL_LENGTH_MM = 100.0
BEAM_DIAMETER_MM = 30.0
WAVELENGTH_NM = 587.6
ANGLES_DEG = (0.0, 8.0)


def rectangular_aperture_and_block() -> Bench:
    """The aperture, the block and the lens, with the beams defined at the aperture."""
    bench = Bench(empty=True)
    width_mm, height_mm = APERTURE_SIDES_MM
    bench.add_aperture(front_z_mm=APERTURE_Z_MM, width_mm=width_mm, height_mm=height_mm)
    width_mm, height_mm = BLOCK_SIDES_MM
    bench.add_window(
        front_z_mm=BLOCK_Z_MM,
        width_mm=width_mm,
        height_mm=height_mm,
        thickness_mm=BLOCK_THICKNESS_MM,
        material="N-BK7",
    )
    bench.add_paraxial_lens(FOCAL_LENGTH_MM, front_z_mm=LENS_Z_MM, diameter_mm=LENS_DIAMETER_MM)
    for index, angle_deg in enumerate(ANGLES_DEG):
        if index:
            bench.add_field()
        bench.set_field(
            index, diameter_mm=BEAM_DIAMETER_MM, wavelength_nm=WAVELENGTH_NM, angle_deg=angle_deg
        )
    bench.lock_source_gap(False)
    bench.set_source_z(APERTURE_Z_MM)
    bench.set_image_z(LENS_Z_MM + FOCAL_LENGTH_MM)
    return bench


def main() -> None:
    """Write the design's project."""
    folder = FROM_RAYCRAFTER / NAME
    folder.mkdir(exist_ok=True)
    rectangular_aperture_and_block().save_project(str(folder / f"{NAME}.raycrafter"))
    print(f"{NAME}: written")


if __name__ == "__main__":
    main()
