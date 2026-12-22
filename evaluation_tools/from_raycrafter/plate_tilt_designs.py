"""The designs of a tilted flat plate in a converging beam (raycrafter #425, stage 4), so they can
be rebuilt.

Both are invented benches: a Thorlabs AC254-100-A achromat (f = 100.1 mm) focusing an 11 mm
collimated beam of 550 nm light (f/9.1), a 2 mm N-BK7 window 25.4 mm across about 43 mm behind it,
where the cone is 6 mm wide, and the image plane a little in front of RayCrafter's best focus
(``autofocus``, the minimum of the RMS spot radius, with the plate tilted). At the best focus the
astigmatism makes the spot round, with x and y widths equal; in front of it (0.1 mm at 45
degrees, 0.05 mm at 30) they differ clearly (about 2 to 1), so that the two widths test the plate
and not only the RMS radius. The achromat's own spot is well inside the Airy disc, so the
plate's astigmatism is what the spot shows.

- ``plate_tilt_45deg_about_y``: the plate turned 45 degrees about y. The beam is shifted in x.
- ``plate_tilt_30deg_about_x``: the plate turned 30 degrees about x. The beam is shifted in y.

RayCrafter turns the plate about its centre and leaves the lens and the image plane on the axis;
Zemax carries its axis through the tilted plate's back vertex, which the export undoes with a
decentring break. So Zemax's image must match RayCrafter's with nothing behind the plate moved.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.plate_tilt_designs
"""

from __future__ import annotations

from dataclasses import dataclass

from raycrafter.api import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
LENS = "AC254-100-A"
LENS_FRONT_Z_MM = 100.0
PLATE_FRONT_Z_MM = 150.0
PLATE_THICKNESS_MM = 2.0
PLATE_DIAMETER_MM = 25.4
PLATE_MATERIAL = "N-BK7"
BEAM_DIAMETER_MM = 11.0
WAVELENGTH_NM = 550.0


@dataclass(frozen=True)
class PlateTilt:
    """One design: its folder name, the plate's tilt (degrees), the axis it turns about and how
    far (mm) in front of the best focus the image plane is."""

    name: str
    tilt_deg: float
    axis: str
    in_front_of_best_focus_mm: float


DESIGNS = (
    PlateTilt("plate_tilt_45deg_about_y", 45.0, "y", 0.1),
    PlateTilt("plate_tilt_30deg_about_x", 30.0, "x", 0.05),
)


def build(design: PlateTilt) -> Bench:
    """The achromat, the tilted plate behind it and the image plane at the best focus."""
    bench = Bench(empty=True)
    bench.add_lens(LENS, front_z_mm=LENS_FRONT_Z_MM)
    bench.add_window(
        front_z_mm=PLATE_FRONT_Z_MM,
        diameter_mm=PLATE_DIAMETER_MM,
        thickness_mm=PLATE_THICKNESS_MM,
        material=PLATE_MATERIAL,
    )
    bench.set_field(0, diameter_mm=BEAM_DIAMETER_MM, angle_deg=0.0, wavelength_nm=WAVELENGTH_NM)
    bench.set_plate_tilt(1, design.tilt_deg, axis=design.axis)
    best_focus_z_mm = bench.autofocus()
    bench.set_image_z(round(best_focus_z_mm - design.in_front_of_best_focus_mm, 3))
    return bench


def main() -> None:
    """Write the designs' ``.raycrafter`` files."""
    for design in DESIGNS:
        folder = FROM_RAYCRAFTER / design.name
        folder.mkdir(exist_ok=True)
        bench = build(design)
        bench.save_project(str(folder / f"{design.name}.raycrafter"))
        print(f"{design.name}: written, image at z = {bench.image_z_mm:.4f} mm")


if __name__ == "__main__":
    main()
