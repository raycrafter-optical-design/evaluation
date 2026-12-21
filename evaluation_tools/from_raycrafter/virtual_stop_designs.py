"""The design whose beams pivot inside the lens, written with a virtual stop (raycrafter #433).

- ``virtual_stop_US08964096-2``: the patent lens ``designs/from_zemax/US08964096-2`` imported into
  RayCrafter. Its stop is in air in the middle and its ray aiming off, so the beams pivot in its
  paraxial entrance pupil, 29.59 mm behind the first surface. Save ZMX writes the stop as a flat
  surface 1 at that pivot, with a thickness of -29.59 mm back to the first surface.

Run from the repository root to write the ``.raycrafter`` (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.virtual_stop_designs
"""

from __future__ import annotations

from raycrafter.core.model import OpticalModel
from raycrafter.core.project_file import save_project

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
PATENT_FILE = REPO_ROOT / "designs" / "from_zemax" / "US08964096-2" / "US08964096-2.zmx"
NAME = "virtual_stop_US08964096-2"


def virtual_stop_design() -> OpticalModel:
    """US 8,964,096 example 2 as imported, its beams pivoting in the file's paraxial pupil."""
    model = OpticalModel(empty=True)
    model.load_zmx(str(PATENT_FILE))
    return model


def main() -> None:
    """Write the design's ``.raycrafter``."""
    model = virtual_stop_design()
    path = FROM_RAYCRAFTER / NAME / f"{NAME}.raycrafter"
    save_project(model.state, str(path))
    print(f"Wrote {path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
