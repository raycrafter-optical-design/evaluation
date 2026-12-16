"""The two designs with the stop on an off-axis parabola (raycrafter #406), so they can be rebuilt.

- ``oap_stop_pivot_MPD129``: Thorlabs' MPD129-G01 file (``designs/from_zemax/thorlabs_oap_MPD129-G01``)
  imported into RayCrafter, with a 1 degree beam added that pivots where the imported one does,
  in Zemax's pupil of the stop on the mirror (the parent's vertex plane, 25.4 mm beyond it).
- ``oap_stop_filled_collimating``: a collimating off-axis parabola that is the stop the fields
  fill, with a point on the parent's focus and one 0.5 mm beside it.

Run from the repository root to write each design's ``.raycrafter`` (then ``export_zmx`` writes
the ``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.oap_stop_designs
"""

from __future__ import annotations

import dataclasses

from raycrafter.core import fold_mirrors
from raycrafter.core.fields import pivoted
from raycrafter.core.model import OpticalModel
from raycrafter.core.project_file import save_project
from raycrafter.core.state import ObjectPoint

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
THORLABS_FILE = (
    REPO_ROOT / "designs" / "from_zemax" / "thorlabs_oap_MPD129-G01" / "MPD129-G01-Zemax-ZMX.zmx"
)


def pivot_design() -> OpticalModel:
    """Thorlabs' MPD129-G01 as imported, with a beam at 1 degree beside the one on the axis."""
    model = OpticalModel(empty=True)
    model.load_zmx(str(THORLABS_FILE))
    state = model.state
    (on_axis,) = state.fields
    # The same beam swung to 1 degree, pivoting where the imported one does.
    state.fields.append(pivoted(state, dataclasses.replace(on_axis, angle_deg=1.0)))
    return model


def filled_collimating_design() -> OpticalModel:
    """A collimating 90 degree OAP (RFL 50.8 mm, 25.4 mm across, the part of MPD129-G01 turned
    round), the stop, filled by a point on its focus and one 0.5 mm off it."""
    model = OpticalModel(empty=True)
    settings = fold_mirrors.off_axis_settings(50.8, 90.0, True)
    model.insert_elements([fold_mirrors.make_mirror(150.0, **settings, diameter_mm=25.4)])
    state = model.state
    state.source_gap_locked = False
    state.source_z = 150.0 - 50.8  # the focus
    state.image_z = 150.0 + 100.0
    state.fields = [
        ObjectPoint(height_y_mm=height_mm, numerical_aperture=0.1, wavelength_nm=550.0)
        for height_mm in (0.0, 0.5)
    ]
    model.set_stop(0)
    state.fields_fill_stop = True
    return model


def main() -> None:
    """Write both designs' projects."""
    for name, model in (
        ("oap_stop_pivot_MPD129", pivot_design()),
        ("oap_stop_filled_collimating", filled_collimating_design()),
    ):
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        save_project(model.state, folder / f"{name}.raycrafter")
        print(f"{name}: written")


if __name__ == "__main__":
    main()
