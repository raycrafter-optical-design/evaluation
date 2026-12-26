"""The designs with a beam splitter cube that turns the light (raycrafter #592), so they can be
rebuilt.

In both the cube stands in converging light and cuts a little of it, so that glass, a break or an
outline read otherwise than RayCrafter meant changes the numbers. 632.8 nm, the image at the
fields' best focus:

- ``cube_turns_focusing_light``: an AC254-100-A and, 50 mm behind it, a 10 mm N-SF1 cube that turns
  the light to +y; the image is in air beyond its side. An 8 mm beam at 0, 1.5 and 3 degrees; the
  last is cut by the cube.
- ``cube_return_pass_tilted_mirror``: straight through a 12.7 mm N-BK7 cube, through an AC254-100-A
  to a flat mirror tilted by 1.3 degrees towards 30 degrees, back through the lens and out of the
  cube's side (+x), then an AC254-150-A. A 6 mm beam at 0 and 1 degree, back off the axis in x
  and y and partly past the cube's edge.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.beam_splitter_cube_designs
"""

from __future__ import annotations

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
WAVELENGTH_NM = 632.8


def bench_with_beam(diameter_mm: float) -> Bench:
    """An empty bench with one collimated beam on the axis."""
    bench = Bench(empty=True)
    bench.set_field(0, diameter_mm=diameter_mm, angle_deg=0.0, wavelength_nm=WAVELENGTH_NM)
    return bench


def set_source_gap(bench: Bench, gap_mm: float) -> None:
    """Put the source ``gap_mm`` in front of the first element, and keep it there."""
    bench.lock_source_gap(False)
    bench.set_source_gap(gap_mm)
    bench.lock_source_gap(True)


def cube_turns_focusing_light() -> Bench:
    """The cube in the focusing beam of one lens, met once."""
    bench = bench_with_beam(diameter_mm=8.0)
    bench.add_lens("AC254-100-A")
    set_source_gap(bench, 20.0)
    bench.add_beam_splitter_cube(
        size_mm=10.0, material="N-SF1", side_deg=90.0, turns=True, turns_back=False
    )
    bench.set_gap(0, 50.0)
    for angle_deg in (1.5, 3.0):
        bench.add_field(angle_deg=angle_deg)
    bench.set_image_z(round(bench.autofocus(), 3))
    return bench


def cube_return_pass_tilted_mirror() -> Bench:
    """The cube met twice: straight through, and turned on the way back."""
    bench = bench_with_beam(diameter_mm=6.0)
    bench.add_beam_splitter_cube(
        front_z_mm=30.0, size_mm=12.7, material="N-BK7", side_deg=0.0, turns=False, turns_back=True
    )
    set_source_gap(bench, 40.0)
    bench.add_lens("AC254-100-A")
    bench.set_gap(0, 30.0)
    mirror = bench.add_mirror(incidence_deg=0.0, diameter_mm=25.4, tilt_deg=1.3, turn_deg=30.0)
    bench.set_gap(1, 90.0)
    bench.send_light_back(mirror.id)
    bench.add_lens("AC254-150-A")
    bench.set_gap(4, 25.0)
    bench.add_field(angle_deg=1.0)
    bench.set_image_z(round(bench.autofocus(), 3))
    return bench


def main() -> None:
    """Write both projects into their design folders."""
    for build in (cube_turns_focusing_light, cube_return_pass_tilted_mirror):
        name = build.__name__
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(parents=True, exist_ok=True)
        build().save_project(str(folder / f"{name}.raycrafter"))
        print(folder / f"{name}.raycrafter")


if __name__ == "__main__":
    main()
