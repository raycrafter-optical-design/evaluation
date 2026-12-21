"""The design whose Gaussian beam overfills its scanner (raycrafter's scanner "Fill"), so it can be rebuilt.

- ``scanner_overfilled_gaussian``: a 4 mm 1/e^2 Gaussian beam at 550 nm on a round scanner
  (45 degree fold, light turned to +y) of diameter 4 mm, the width its face shows the beam: the
  fill is 100 %, so the face cuts the beam at 13.5 % of its peak intensity. The scanner is
  the first element, 40 mm from the source plane, and scans -5, 0 and +5 degrees (optical). A 4f
  relay of two ideal f = 50 mm lenses (60 mm across) follows; the image is at the end.

Run from the repository root to write the ``.raycrafter`` (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.scanner_fill_designs
"""

from __future__ import annotations

from raycrafter.core import placement, scanners
from raycrafter.core.model import OpticalModel
from raycrafter.core.project_file import save_project

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
NAME = "scanner_overfilled_gaussian"
BEAM_MM = 4.0
FOLD_DEG = 45.0
SCAN_DEG = 5.0
MIRROR_Z_MM = 40.0
RELAY_FOCAL_MM = 50.0


def overfilled_scanner_design() -> OpticalModel:
    """A Gaussian beam that just fills a round scanner, then a 4f relay."""
    model = OpticalModel(empty=True)
    mirror = model.add_mirror(turn_deg=2 * FOLD_DEG)
    mirror.z = MIRROR_Z_MM
    mirror.diameter_mm = BEAM_MM  # the width the face shows the beam: its fill is 100 %
    model.set_beam_profile("gaussian")
    model.state.fields[0].diameter_mm = BEAM_MM
    model.state.fields[0].wavelength_nm = 550.0
    model.set_mirror_scan(0, max_angle_deg=SCAN_DEG, angle_count=3, pivot_depth_mm=0.0)
    model.state.elements.extend(
        [
            placement.make_paraxial_lens(
                RELAY_FOCAL_MM, z=MIRROR_Z_MM + RELAY_FOCAL_MM, diameter_mm=60.0
            ),
            placement.make_paraxial_lens(
                RELAY_FOCAL_MM, z=MIRROR_Z_MM + 3 * RELAY_FOCAL_MM, diameter_mm=60.0
            ),
        ]
    )
    model.state.image_z = MIRROR_Z_MM + 5 * RELAY_FOCAL_MM
    return model


def main() -> None:
    """Write the design's project."""
    folder = FROM_RAYCRAFTER / NAME
    folder.mkdir(exist_ok=True)
    model = overfilled_scanner_design()
    fill = scanners.beam_fill(model.state)
    print(f"{NAME}: fill {fill}")
    save_project(model.state, folder / f"{NAME}.raycrafter")


if __name__ == "__main__":
    main()
