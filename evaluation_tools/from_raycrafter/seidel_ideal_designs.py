"""The designs that check RayCrafter's Seidel coefficients, with an ideal lens, against Zemax's
Seidel Coefficients window (raycrafter #232), so that they can be rebuilt.

Invented benches, each with the Thorlabs LA1509-A (f = 100 mm plano-convex, its convex face to
the beam as ``add_lens`` places it) and/or an ideal (paraxial) lens:

- ``seidel_singlet_then_ideal``: LA1509-A is the stop, under a 12 mm collimated beam at 587.6 nm
  with a second field at 3 degrees. An ideal lens of f = 150 mm sits 60 mm behind its back face,
  and the image plane is at the paraxial focus. Checks the signs and sizes of the real surfaces
  and shows what Zemax prints for a Paraxial surface (RayCrafter: 0 in every term).
- ``seidel_ideal_stop_then_singlet``: an ideal lens of f = -200 mm is the stop (8 mm beam, second
  field at 3 degrees), then the LA1509-A 40 mm behind it. The singlet's coefficients are
  mixed by the stop shift through the ideal lens (S2, S3 and S5 appear from 0).
- ``seidel_ideal_into_water``: an ideal lens of f = 100 mm with water behind it, the F, d and C
  lines (486.13, 587.56 and 656.27 nm) of a 10 mm beam, and a second field at 3 degrees. The
  focus moves with the water's index, so CL = -1.12e-3 mm; CT = 0.

The image plane does not enter the coefficients. The ``.raycrafter`` files are saved by whichever
RayCrafter runs this (the pin saves what the branch with the ideal-lens Seidel terms does); the
numbers expected of RayCrafter come from ``Bench.seidel``, which refuses an ideal lens before
that branch (raycrafter #232).

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.seidel_ideal_designs
"""

from __future__ import annotations

from raycrafter.api import Bench
from raycrafter.core.optic_builder import build_optic_for_beam

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
SINGLET = "LA1509-A"
D_LINE_NM = 587.6
FIELD_ANGLE_DEG = 3.0
PARAXIAL_DIAMETER_MM = 50.8
WATER_LINES_NM = (486.13, 587.56, 656.27)


def put_image_at_paraxial_focus(bench: Bench) -> None:
    """Put the image plane at the paraxial focus of the first field.

    Uses the paraxial marginal ray of the system RayCrafter builds for the field (as the Seidel
    code does), so it is where the marginal ray crosses the axis, not a best focus.
    """
    state = bench.state()
    optic = build_optic_for_beam(state, state.fields[0])
    heights = [float(h) for h in optic.paraxial.marginal_ray()[0].ravel()]
    slopes = [float(u) for u in optic.paraxial.marginal_ray()[1].ravel()]
    bench.set_image_z(round(state.last_back_z() - heights[-2] / slopes[-2], 3))


def singlet_then_ideal() -> Bench:
    """LA1509-A (the stop), an f = 150 mm ideal lens 60 mm behind it, image at the focus."""
    bench = Bench(empty=True)
    singlet = bench.add_lens(SINGLET, front_z_mm=10.0)
    bench.set_field(0, diameter_mm=12.0, angle_deg=0.0, wavelength_nm=D_LINE_NM)
    bench.add_field(angle_deg=FIELD_ANGLE_DEG)
    bench.select_field(0)
    bench.add_paraxial_lens(
        150.0, front_z_mm=singlet.back_z_mm + 60.0, diameter_mm=PARAXIAL_DIAMETER_MM
    )
    put_image_at_paraxial_focus(bench)
    return bench


def ideal_stop_then_singlet() -> Bench:
    """An f = -200 mm ideal lens (the stop), then LA1509-A 40 mm behind it."""
    bench = Bench(empty=True)
    ideal = bench.add_paraxial_lens(-200.0, front_z_mm=10.0, diameter_mm=25.4)
    bench.set_field(0, diameter_mm=8.0, angle_deg=0.0, wavelength_nm=D_LINE_NM)
    bench.add_field(angle_deg=FIELD_ANGLE_DEG)
    bench.select_field(0)
    bench.add_lens(SINGLET, front_z_mm=ideal.back_z_mm + 40.0)
    put_image_at_paraxial_focus(bench)
    return bench


def ideal_into_water() -> Bench:
    """An f = 100 mm ideal lens with water behind it, F, d and C light, a second field at 3
    degrees."""
    bench = Bench(empty=True)
    bench.add_paraxial_lens(100.0, front_z_mm=10.0, diameter_mm=25.4)
    # The source is at the lens, so RayCrafter's optic has the object space in water too (a
    # source 20 mm in front would keep it in air, but then the stop is 20 mm in front of the lens,
    # where RayCrafter's Seidel code does not put it: raycrafter #232 part 2).
    bench.set_field(0, diameter_mm=10.0, angle_deg=0.0, wavelength_nm=WATER_LINES_NM[1])
    # Field 0 stays the d line (Seidel's wavelength); F and C are the other two wavelengths.
    for wavelength_nm in (WATER_LINES_NM[0], WATER_LINES_NM[2]):
        bench.add_field(wavelength_nm=wavelength_nm)
    bench.add_field(angle_deg=FIELD_ANGLE_DEG, wavelength_nm=WATER_LINES_NM[1])
    bench.select_field(0)
    bench.set_gap_medium(0, "water")
    put_image_at_paraxial_focus(bench)
    return bench


DESIGNS = {
    "seidel_singlet_then_ideal": singlet_then_ideal,
    "seidel_ideal_stop_then_singlet": ideal_stop_then_singlet,
    "seidel_ideal_into_water": ideal_into_water,
}


def main() -> None:
    """Write the designs' ``.raycrafter`` files."""
    for name, build in DESIGNS.items():
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        bench = build()
        bench.save_project(str(folder / f"{name}.raycrafter"))
        print(f"{name}: written, image at z = {bench.image_z_mm:.4f} mm")


if __name__ == "__main__":
    main()
