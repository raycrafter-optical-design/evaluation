"""The designs that check polarised light against Zemax (raycrafter #623), so they can be rebuilt.

In each an AC254-100-A focuses a 5 mm beam and the part tested stands behind it. Only the central
ray's polarisation is compared (``polarisation_check``); the lens is there so that the ordinary
analyses of the run mean something. Along that ray the lens treats all polarisations alike.

- ``polarisation_half_wave_plate``: 633 nm plate, fast axis 22.5 degrees from x.
- ``polarisation_quarter_wave_plate``: 633 nm plate, fast axis at 45 degrees.
- ``polarisation_quarter_wave_plate_532nm``: the same plate in light of 532 nm.
- ``polarisation_polariser``: passes light at 30 degrees from x.
- ``polarisation_tilted_plate``: an uncoated N-BK7 plate turned 45 degrees about x. RayCrafter takes
  it to pass s and p alike, so this one measures what that leaves out.
- ``polarisation_two_folds``: a mirror that turns the light to +y, then one that turns it to +x.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.polarisation_designs
"""

from __future__ import annotations

from collections.abc import Callable

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
LENS = "AC254-100-A"
BEAM_DIAMETER_MM = 5.0
WAVELENGTH_NM = 633.0
PART_Z_MM = 60.0  # the lens's front is at 20 mm


def focused_beam(wavelength_nm: float = WAVELENGTH_NM) -> Bench:
    """One beam on the axis, linearly polarised along x, focused by the lens."""
    bench = Bench(empty=True)
    bench.set_field(0, diameter_mm=BEAM_DIAMETER_MM, angle_deg=0.0, wavelength_nm=wavelength_nm)
    bench.set_source_polarisation("linear", 0.0)
    bench.add_lens(LENS, front_z_mm=20.0)
    return bench


def with_plate(kind: str, axis_deg: float, wavelength_nm: float = WAVELENGTH_NM) -> Bench:
    """The beam through one wave plate (made for 633 nm) or polariser."""
    bench = focused_beam(wavelength_nm)
    settings = (
        {"extinction_ratio": 1e7}
        if kind == "linear_polariser"
        else {"design_wavelength_nm": WAVELENGTH_NM}
    )
    bench.add_polarisation_plate(kind, axis_deg=axis_deg, front_z_mm=PART_Z_MM, **settings)
    return bench


def tilted_plate() -> Bench:
    """The beam through an uncoated plate at 45 degrees."""
    bench = focused_beam()
    plate = bench.add_window(
        front_z_mm=PART_Z_MM + 10.0, diameter_mm=25.4, thickness_mm=2.0, material="N-BK7"
    )
    bench.set_plate_tilt(plate.index, 45.0, axis="x")
    return bench


def two_folds() -> Bench:
    """The beam turned out of the plane of the drawing by the second of two mirrors."""
    bench = focused_beam()
    for z_mm, turn_deg in ((PART_Z_MM, 90.0), (PART_Z_MM + 30.0, 0.0)):
        bench.add_mirror(z_mm=z_mm, incidence_deg=45.0, turn_deg=turn_deg, diameter_mm=25.4)
    return bench


DESIGNS: dict[str, Callable[[], Bench]] = {
    "polarisation_half_wave_plate": lambda: with_plate("half_wave_plate", 22.5),
    "polarisation_quarter_wave_plate": lambda: with_plate("quarter_wave_plate", 45.0),
    "polarisation_quarter_wave_plate_532nm": lambda: with_plate("quarter_wave_plate", 45.0, 532.0),
    "polarisation_polariser": lambda: with_plate("linear_polariser", 30.0),
    "polarisation_tilted_plate": tilted_plate,
    "polarisation_two_folds": two_folds,
}


def main() -> None:
    """Write every project into its design folder, the image at the best focus."""
    for name, build in DESIGNS.items():
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(parents=True, exist_ok=True)
        bench = build()
        bench.set_image_z(round(bench.autofocus(), 3))
        bench.save_project(str(folder / f"{name}.raycrafter"))
        result = bench.polarisation()[0]
        print(f"{name}: {result.final.text}, {100 * result.share:.3f} %")


if __name__ == "__main__":
    main()
