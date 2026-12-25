"""The designs that send the light back through the same lenses (raycrafter #588), so they can be
rebuilt.

A Thorlabs AC254-100-A, an AC254-050-A turned round (a 2:1 telescope), a half-inch fold mirror at
45 degrees and a flat mirror that sends the light back through all of them
(``Bench.send_light_back``); an AC254-150-A focuses what comes back. A 4 mm beam at 587.6 nm, 0
and 0.5 degrees, the image at the fields' best focus:

- ``send_light_back_telescope``: the return mirror square to the axis;
- ``send_light_back_tilted``: the same with the return mirror tilted by 2 degrees towards 30
  degrees (``tilt_deg``, ``turn_deg``). The light turns by 4 degrees while the axis stays, so it
  comes back off the axis through every lens, lands off it in x and in y, and the fold mirror
  cuts part of the axial beam the second time it is met.

On a real bench the third lens would stand in the way of the light that comes in; neither
RayCrafter nor Zemax minds.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.return_pass_designs
"""

from __future__ import annotations

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
WAVELENGTH_NM = 587.6
BEAM_DIAMETER_MM = 4.0
FIELD_ANGLES_DEG = (0.0, 0.5)
TELESCOPE_GAP_MM = 140.5
FOLD_BEHIND_TELESCOPE_MM = 30.0
MIRROR_BEHIND_FOLD_MM = 75.0
LAST_LENS_GAP_MM = 40.0
FOLD_DIAMETER_MM = 12.7
RETURN_MIRROR_DIAMETER_MM = 25.4
TURN_DEG = 30.0
MIRROR_TILTS_DEG = {"send_light_back_telescope": 0.0, "send_light_back_tilted": 2.0}


def return_pass_design(mirror_tilt_deg: float) -> Bench:
    """The double pass with its return mirror tilted by ``mirror_tilt_deg`` towards ``TURN_DEG``,
    the image at the best focus."""
    bench = Bench(empty=True)
    bench.set_field(
        0,
        diameter_mm=BEAM_DIAMETER_MM,
        angle_deg=FIELD_ANGLES_DEG[0],
        wavelength_nm=WAVELENGTH_NM,
    )
    bench.add_lens("AC254-100-A", front_z_mm=100.0)
    bench.add_lens("AC254-050-A")
    bench.flip_lens(1)
    bench.set_gap(0, TELESCOPE_GAP_MM)
    bench.add_mirror(incidence_deg=45.0, turn_deg=90.0, shape="round", diameter_mm=FOLD_DIAMETER_MM)
    bench.set_gap(1, FOLD_BEHIND_TELESCOPE_MM)
    tilt = {"tilt_deg": mirror_tilt_deg, "turn_deg": TURN_DEG} if mirror_tilt_deg else {}
    mirror = bench.add_mirror(incidence_deg=0.0, diameter_mm=RETURN_MIRROR_DIAMETER_MM, **tilt)
    bench.set_gap(2, MIRROR_BEHIND_FOLD_MM)
    bench.send_light_back(mirror.id, first_element=0)
    bench.add_lens("AC254-150-A")
    bench.set_gap(len(bench.elements) - 2, LAST_LENS_GAP_MM)
    for angle_deg in FIELD_ANGLES_DEG[1:]:
        bench.add_field(angle_deg=angle_deg)
    bench.set_image_z(round(bench.autofocus(), 3))
    return bench


def main() -> None:
    """Write each design's project."""
    for name, mirror_tilt_deg in MIRROR_TILTS_DEG.items():
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        bench = return_pass_design(mirror_tilt_deg)
        bench.save_project(str(folder / f"{name}.raycrafter"))
        print(f"{name}: written, image at z = {bench.image_z_mm:.3f} mm")


if __name__ == "__main__":
    main()
