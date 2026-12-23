"""The designs of the diffraction MTF far from focus (raycrafter #558), so they can be rebuilt.

An ideal lens (f = 100 mm) under a collimated beam on the axis at 587.6 nm, the lens the stop, and
the image plane 7 mm beyond the focus:

- ``mtf_far_from_focus_f10``: a 10 mm beam (f/10), the case of the issue: about 15 waves of
  defocus, a blur about 0.7 mm across;
- ``mtf_far_from_focus_f50``: a 2 mm beam (f/50), the same plane: about 0.6 waves of defocus, an
  MTF with structure out to its cutoff, sampled finely by RayCrafter's 101 frequencies.

RayCrafter scales the diffraction MTF's frequency axis by the rays' direction cosines, which span
h/f (beam half-width over focal length); for a pupil whose reference sphere is centred on the
image plane it should be h/R, R the distance from the exit pupil (the lens) to the image plane:
107 mm here, so RayCrafter's axis is stretched by R/f = 1.07 if the issue is right. The stop is
put on the lens so that Zemax's exit pupil is there too (with the stop at the source plane, 100 mm
in front of the lens, the exit pupil would be at infinity).

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.defocus_mtf_designs
"""

from __future__ import annotations

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
FOCAL_LENGTH_MM = 100.0
LENS_Z_MM = 100.0
BEYOND_FOCUS_MM = 7.0
WAVELENGTH_NM = 587.6
BEAM_DIAMETERS_MM = {"mtf_far_from_focus_f10": 10.0, "mtf_far_from_focus_f50": 2.0}


def far_from_focus_design(beam_diameter_mm: float) -> Bench:
    """The ideal lens under a collimated beam of this diameter, the lens the stop, the image
    ``BEYOND_FOCUS_MM`` beyond the focus."""
    bench = Bench(empty=True)
    bench.add_paraxial_lens(FOCAL_LENGTH_MM, front_z_mm=LENS_Z_MM)
    bench.set_field(0, diameter_mm=beam_diameter_mm, wavelength_nm=WAVELENGTH_NM)
    bench.set_image_z(LENS_Z_MM + FOCAL_LENGTH_MM + BEYOND_FOCUS_MM)
    bench.set_stop(0)
    return bench


def main() -> None:
    """Write each design's project."""
    for name, beam_diameter_mm in BEAM_DIAMETERS_MM.items():
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        far_from_focus_design(beam_diameter_mm).save_project(str(folder / f"{name}.raycrafter"))
        print(f"{name}: written")


if __name__ == "__main__":
    main()
