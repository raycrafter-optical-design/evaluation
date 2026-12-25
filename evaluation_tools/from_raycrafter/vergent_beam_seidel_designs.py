"""The two benches of raycrafter #539, so that they can be rebuilt: a beam with vergence launched
in front of a lens, whose Seidel coefficients RayCrafter used to take as launched rather than as
the beam reaches the lens.

Both are the issue's bench: a Thorlabs LA1509-A (f = 100 mm plano-convex, its convex face to the
light), an 8 mm beam launched from a source plane in front of it, the d line (587.6 nm) with F and
C (486.1 and 656.3 nm) on the axis for the colour terms, and a second field at 1 degree, the image
at the paraxial focus of the d line:

- ``seidel_converging_beam_LA1509-A``: converging at 2 dioptres, launched 100 mm in front of the
  lens; it reaches the lens 6.4 mm wide, converging at 2.5 dioptres.
- ``seidel_beam_through_focus_LA1509-A``: converging at 5 dioptres, launched 400 mm in front of
  the lens; it comes to a focus 200 mm on and reaches the lens 8 mm wide, diverging at 5 dioptres.

The field is 1 degree, not the 10 degrees of the issue's review: at 10 degrees the beams miss the
25.4 mm lens (the chief ray is 17.6 and 70.5 mm off the axis there), and Zemax's other analyses
would trace no ray. S2 grows with the field, S3 and S4 with its square and S5 with its cube.

The export writes the stop at the source plane, the object 1000 / V from it (a negative object
thickness: the beam converges on a point behind the stop), as Zemax needs for such a beam.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.vergent_beam_seidel_designs [name ...]
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from raycrafter.api import Bench

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.seidel_ideal_designs import put_image_at_paraxial_focus

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
SINGLET = "LA1509-A"
BEAM_DIAMETER_MM = 8.0
SOURCE_Z_MM = 10.0
D_LINE_NM = 587.6
COLOUR_LINES_NM = (486.1, 656.3)
FIELD_ANGLE_DEG = 1.0


def vergent_beam(vergence_dioptres: float, lens_distance_mm: float) -> Bench:
    """The LA1509-A ``lens_distance_mm`` behind the source plane, under an 8 mm beam of
    ``vergence_dioptres`` (positive: converging), on the axis at d, F and C and at 1 degree at d,
    the image at the d line's paraxial focus."""
    bench = Bench(empty=True)
    bench.add_lens(SINGLET, front_z_mm=SOURCE_Z_MM + lens_distance_mm)
    bench.lock_source_gap(False)
    bench.set_source_z(SOURCE_Z_MM)
    bench.set_field(
        0,
        diameter_mm=BEAM_DIAMETER_MM,
        angle_deg=0.0,
        wavelength_nm=D_LINE_NM,
        vergence_dioptres=vergence_dioptres,
    )
    # Field 0 stays the d line (Seidel's wavelength); F and C are the other two wavelengths.
    for wavelength_nm in COLOUR_LINES_NM:
        bench.add_field(wavelength_nm=wavelength_nm)
    bench.add_field(angle_deg=FIELD_ANGLE_DEG, wavelength_nm=D_LINE_NM)
    bench.select_field(0)
    put_image_at_paraxial_focus(bench)
    return bench


def converging_beam() -> Bench:
    """2 dioptres, launched 100 mm in front of the lens (the issue's bench)."""
    return vergent_beam(2.0, 100.0)


def beam_through_focus() -> Bench:
    """5 dioptres, launched 400 mm in front of the lens: a focus on the way to it."""
    return vergent_beam(5.0, 400.0)


DESIGNS: dict[str, Callable[[], Bench]] = {
    "seidel_converging_beam_LA1509-A": converging_beam,
    "seidel_beam_through_focus_LA1509-A": beam_through_focus,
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
