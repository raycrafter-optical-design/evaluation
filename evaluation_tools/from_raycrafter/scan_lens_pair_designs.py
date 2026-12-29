"""Two of Thorlabs' LSM54-850 scan lenses back to back, a 1:1 relay between two scan mirrors, so it can be rebuilt.

- ``two_LSM54_850_back_to_back``: the lens the usual way round, then the same lens turned round. The
  first scan mirror's place is a 10 mm aperture (the stop), 19.86 mm in front of the first lens; the
  second's is the image plane, as far behind the second lens. Evenly lit 4 mm beams at 980 nm
  cross at the first mirror at 0, 6.5 and 13 degrees and leave the second lens parallel. The source
  plane is there too: RayCrafter writes a stop that the beams do not fill as an opening, and has
  them turn about the source plane, so with it anywhere else the file would have them miss the lens.

RayCrafter's search for a relay between scan mirrors compares its designs with this pair
(raycrafter #608). A scan lens turned round at such angles had not been compared with Zemax.

Run from the repository root to write the ``.raycrafter`` (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.scan_lens_pair_designs
"""

from __future__ import annotations

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
NAME = "two_LSM54_850_back_to_back"
SCAN_LENS = "Thorlabs LSM54-850"
FIRST_MIRROR_Z_MM = 100.0  # the light starts here too
APERTURE_MM = 10.0
BEAM_MM = 4.0
ANGLES_DEG = (0.0, 6.5, 13.0)
WAVELENGTH_NM = 980.0
# The distances RayCrafter's search gives the pair: from each mirror to its lens, and between the
# lenses, where the light has its focus
MIRROR_TO_LENS_MM = 19.8635373197353
BETWEEN_LENSES_MM = 127.67238243906309


def two_scan_lenses() -> Bench:
    """The bench of the module docstring."""
    bench = Bench(empty=True)
    bench.set_beam_profile("uniform")
    # The light first: the black box refuses the empty bench's own 555 nm
    for index, angle_deg in enumerate(ANGLES_DEG):
        beam = {
            "diameter_mm": BEAM_MM,
            "angle_deg": angle_deg,
            "wavelength_nm": WAVELENGTH_NM,
        }
        if index < len(bench.fields):
            bench.set_field(index, **beam)
        else:
            bench.add_field(**beam)
    bench.remove_fields(list(range(len(ANGLES_DEG), len(bench.fields))))
    bench.add_aperture(FIRST_MIRROR_Z_MM, diameter_mm=APERTURE_MM)
    bench.set_stop(0)
    bench.lock_source_gap(False)
    bench.set_source_z(FIRST_MIRROR_Z_MM)
    first = bench.add_lens(SCAN_LENS, FIRST_MIRROR_Z_MM + MIRROR_TO_LENS_MM)
    second = bench.add_lens(SCAN_LENS, first.back_z_mm + BETWEEN_LENSES_MM)
    second = bench.flip_lens(second.index)
    bench.set_image_z(second.back_z_mm + MIRROR_TO_LENS_MM)
    return bench


def main() -> None:
    """Write the design's project."""
    folder = FROM_RAYCRAFTER / NAME
    folder.mkdir(exist_ok=True)
    two_scan_lenses().save_project(folder / f"{NAME}.raycrafter")


if __name__ == "__main__":
    main()
