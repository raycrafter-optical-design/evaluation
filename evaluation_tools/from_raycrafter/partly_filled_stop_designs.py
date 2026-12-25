"""The four benches of raycrafter #564, so that they can be rebuilt: stops the fields fill only
in part (``stop_fill_fraction`` 0.6), saved by RayCrafter's Save ZMX.

Save ZMX writes such a stop as a floating stop ("Float By Stop Size", real ray aiming) whose fixed
semi-diameter (``DIAM``) is the part the fields fill, under a clear aperture (``CLAP``) that stays
the stop's rim (``zmx_export.write_filled_part_of_stop``). Zemax fills the semi-diameter of a
floating stop on a lens's front (``designs/from_zemax/floating_stop_diam5_clap12p7``); these check
the other places a stop can be. Each has beams or object points at 550 nm:

- ``partly_filled_stop_lens_back_face``: a Thorlabs AC254-100-A whose back face is the stop
  (its rim 12.7 mm, filled to 7.62 mm), collimated beams at 0 and 2 degrees from a source plane
  20 mm in front of the lens. RayCrafter's bench has no control for a stop on a lens's back
  face (an imported file or a complete design has one), so the lens's last surface is marked as
  its own stop here, as the import does (``LensSurface.is_own_stop``).
- ``partly_filled_stop_aperture_in_front``: a 10 mm aperture in air 20 mm in front of the
  AC254-100-A, filled to 3 mm, beams at 0 and 2 degrees from a source plane 10 mm in front of
  the aperture.
- ``partly_filled_stop_aperture_behind``: the same aperture 13.5 mm behind the lens, filled to
  3 mm, beams from 20 mm in front of the lens.
- ``partly_filled_stop_oap_disc``: ``oap_stop_filled_collimating`` (a collimating 90 degree
  off-axis parabola, RFL 50.8 mm, the stop) with its stop disc, 14.8167 mm in radius, filled to
  8.89 mm by points on the parent's focus and 0.5 mm off it (``zmx_fold_export``).

The image of the first three is at the best focus RayCrafter's autofocus finds; the parabola's
light leaves collimated, 100 mm to the image plane, as in ``oap_stop_filled_collimating``.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.partly_filled_stop_designs [name ...]
"""

from __future__ import annotations

import dataclasses
import sys
from collections.abc import Callable
from pathlib import Path

from raycrafter.api import Bench
from raycrafter.core.model import OpticalModel
from raycrafter.core.project_file import save_project
from raycrafter.core.state import OpticalState

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.oap_stop_designs import filled_collimating_design

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
FILL_FRACTION = 0.6
LENS = "AC254-100-A"
LENS_FRONT_Z_MM = 40.0
APERTURE_DIAMETER_MM = 10.0
WAVELENGTH_NM = 550.0
BEAM_ANGLES_DEG = (0.0, 2.0)


def beams(bench: Bench) -> None:
    """Collimated beams at ``BEAM_ANGLES_DEG``; the stop sets their width and offset."""
    bench.set_field(0, diameter_mm=5.0, angle_deg=BEAM_ANGLES_DEG[0], wavelength_nm=WAVELENGTH_NM)
    for angle_deg in BEAM_ANGLES_DEG[1:]:
        bench.add_field(angle_deg=angle_deg)


def partly_filled(state: OpticalState, stop_index: int) -> OpticalState:
    """The design with element ``stop_index`` as the stop, filled to ``FILL_FRACTION``."""
    model = OpticalModel(empty=True)
    model.state = state
    model.set_stop(stop_index)
    model.set_fields_fill_stop(True)
    model.set_stop_fill_fraction(FILL_FRACTION)
    return model.state


def lens_back_face() -> OpticalState:
    """The AC254-100-A with its back face as the stop, filled to 0.6 of its 12.7 mm rim."""
    bench = Bench(empty=True)
    beams(bench)
    bench.add_lens(LENS, front_z_mm=LENS_FRONT_Z_MM)
    bench.set_source_z(LENS_FRONT_Z_MM - 20.0)
    state = bench.state()
    lens = state.elements[0]
    # The stop on the lens's back face, as RayCrafter's import marks one (#106, #563).
    lens.surfaces[-1] = dataclasses.replace(lens.surfaces[-1], is_own_stop=True)
    return partly_filled(state, 0)


def aperture_in_front() -> OpticalState:
    """A 10 mm aperture 20 mm in front of the lens, the stop, filled to 0.6 of it."""
    bench = Bench(empty=True)
    beams(bench)
    bench.add_aperture(front_z_mm=LENS_FRONT_Z_MM - 20.0, diameter_mm=APERTURE_DIAMETER_MM)
    bench.add_lens(LENS, front_z_mm=LENS_FRONT_Z_MM)
    bench.set_source_z(LENS_FRONT_Z_MM - 30.0)
    return partly_filled(bench.state(), 0)


def aperture_behind() -> OpticalState:
    """A 10 mm aperture 13.5 mm behind the lens, the stop, filled to 0.6 of it."""
    bench = Bench(empty=True)
    beams(bench)
    bench.add_lens(LENS, front_z_mm=LENS_FRONT_Z_MM)
    bench.add_aperture(front_z_mm=LENS_FRONT_Z_MM + 20.0, diameter_mm=APERTURE_DIAMETER_MM)
    bench.set_source_z(LENS_FRONT_Z_MM - 20.0)
    return partly_filled(bench.state(), 1)


def oap_disc() -> OpticalState:
    """``oap_stop_filled_collimating`` with its stop disc filled to 0.6 of its radius."""
    model = filled_collimating_design()
    model.set_stop_fill_fraction(FILL_FRACTION)
    return model.state


DESIGNS: dict[str, Callable[[], OpticalState]] = {
    "partly_filled_stop_lens_back_face": lens_back_face,
    "partly_filled_stop_aperture_in_front": aperture_in_front,
    "partly_filled_stop_aperture_behind": aperture_behind,
    "partly_filled_stop_oap_disc": oap_disc,
}
# The designs whose image goes to the best focus (the parabola's light leaves collimated).
FOCUSED = (
    "partly_filled_stop_lens_back_face",
    "partly_filled_stop_aperture_in_front",
    "partly_filled_stop_aperture_behind",
)


def write(name: str, folder: Path) -> Bench:
    """Write one design's ``.raycrafter`` in ``folder``, its image at the best focus if it has
    one, and return the bench it holds."""
    path = folder / f"{name}.raycrafter"
    save_project(DESIGNS[name](), path)
    bench = Bench.from_project(path)
    if name in FOCUSED:
        bench.set_image_z(round(bench.autofocus(), 3))
        bench.save_project(str(path))
    return bench


def main(names: list[str] | None = None) -> None:
    """Write the designs' ``.raycrafter`` files (only those named, if any are)."""
    for name in DESIGNS:
        if names and name not in names:
            continue
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        bench = write(name, folder)
        print(f"{name}: written, image at z = {bench.image_z_mm:.4f} mm")


if __name__ == "__main__":
    main(sys.argv[1:])
