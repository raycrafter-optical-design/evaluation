"""The design whose collimated beams start in water (raycrafter #489), so it can be rebuilt.

- ``immersion_collimated_from_water``: Thorlabs' ACT508-200-A with the source plane 40 mm in
  front of it and water in that gap, under 10 mm collimated beams at 0, 2 and 4 degrees (angles
  in the water) at 550 nm; the image at the best focus, in air.

Run from the repository root to write the ``.raycrafter`` (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.source_medium_designs
"""

from __future__ import annotations

from raycrafter.core.gaps import SOURCE_GAP_INDEX
from raycrafter.core.model import OpticalModel
from raycrafter.core.project_file import save_project
from raycrafter.core.state import BeamField

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
NAME = "immersion_collimated_from_water"
ANGLES_DEG = (0.0, 2.0, 4.0)


def collimated_from_water_design() -> OpticalModel:
    """The ACT508-200-A under collimated beams that start 40 mm in front of it, in water."""
    model = OpticalModel()  # the default bench: one ACT508-200-A
    model.set_source_gap(40.0)
    model.set_gap_medium(SOURCE_GAP_INDEX, "WATER")
    model.state.fields = [
        BeamField(diameter_mm=10.0, angle_deg=angle, wavelength_nm=550.0) for angle in ANGLES_DEG
    ]
    model.autofocus(move_source=False)
    return model


def main() -> None:
    """Write the design's project."""
    folder = FROM_RAYCRAFTER / NAME
    folder.mkdir(exist_ok=True)
    save_project(collimated_from_water_design().state, folder / f"{NAME}.raycrafter")
    print(f"{NAME}: written")


if __name__ == "__main__":
    main()
