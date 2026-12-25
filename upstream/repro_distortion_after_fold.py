"""f-tan distortion of an ideal lens whose image lies behind a 45 degree fold (issue 55 in
``optiland_issues_found.md``, evaluation #231). Needs only Optiland::

    uv run python upstream/repro_distortion_after_fold.py

An ideal (paraxial) lens has no distortion. Optiland fixes the plate scale with a near-axis
chief ray at normalised field 1e-10, which moves the image point by about 1e-10 mm here.
Behind the fold that move is along the global z axis, where the coordinates are 5000 mm, so
rounding in the trace changes the scale, and the distortion, by a visible amount.
``GridDistortion`` shares the fit and moves with it. Unfolded, the move is along global y
(near 0) and the result does not depend on the probe.
"""

import warnings
from importlib.metadata import version

import numpy as np
import optiland.backend as be
from optiland.analysis import Distortion, GridDistortion
from optiland.analysis.distortion_strategies.model import RotationalDistortionModel
from optiland.optic import Optic

warnings.filterwarnings("ignore")

FOCAL_MM = 12.5  # the ideal lens
FOLD_Z_MM = 5000.0  # where the fold mirror is, along the axis
LENS_TO_FOLD_MM = 6.0


def lens(folded: bool) -> Optic:
    """A 2 mm beam, 5 degree field, an ideal lens with the stop on it, then an optional fold."""
    system = Optic()
    system.surfaces.add(index=0, thickness=np.inf)
    system.surfaces.add(index=1, z=0.0)
    lens_z = FOLD_Z_MM - LENS_TO_FOLD_MM
    system.surfaces.add(index=2, z=lens_z, surface_type="paraxial", f=FOCAL_MM, is_stop=True)
    if folded:
        # A 45 degree mirror at FOLD_Z_MM sends the beam along +y; the image is the rest of the way.
        system.surfaces.add(index=3, z=FOLD_Z_MM, rx=np.pi / 4, material="mirror")
        system.surfaces.add(index=4, z=FOLD_Z_MM, y=FOCAL_MM - LENS_TO_FOLD_MM, rx=np.pi / 2)
    else:
        system.surfaces.add(index=3, z=lens_z + FOCAL_MM)
    system.set_aperture("EPD", 2.0)
    system.fields.set_type("angle")
    system.fields.add(y=0.0)
    system.fields.add(y=5.0)
    system.wavelengths.add(0.55, is_primary=True)
    return system


def model(near_axis: float | None) -> RotationalDistortionModel:
    """Optiland's default f-tan model, with its near-axis probe at near_axis if given."""
    if near_axis is None:
        return RotationalDistortionModel(distortion_type="f-tan")
    try:  # master since #1455: a parameter
        return RotationalDistortionModel(distortion_type="f-tan", near_axis=near_axis)
    except TypeError:  # 0.7.1: a class constant, read through self
        chosen = RotationalDistortionModel(distortion_type="f-tan")
        chosen._NEAR_AXIS = near_axis
        return chosen


def edge_distortion(system: Optic, near_axis: float | None) -> float:
    """f-tan distortion at the edge of the field (percent)."""
    analysis = Distortion(system, wavelengths=[0.55], num_points=11, method=model(near_axis))
    return float(np.ravel(be.to_numpy(analysis.data[0]))[-1])


def largest_grid_distortion(system: Optic, near_axis: float | None) -> float:
    """GridDistortion's largest value (percent); it shares the plate-scale fit."""
    analysis = GridDistortion(system, num_points=10, method=model(near_axis))
    return float(be.to_numpy(analysis.data["max_distortion"]))


print("optiland", version("optiland"))
for folded in (False, True):
    system = lens(folded)
    system.trace_generic(0.0, 0.0, 0.0, 0.0, 0.55)
    s = system.surfaces
    where = [float(np.ravel(be.to_numpy(a))[0]) for a in (s.x[-1], s.y[-1], s.z[-1])]
    probes = (None, 1e-7, 1e-5)
    names = ["default" if h is None else f"probe {h:g}" for h in probes]
    edge = ", ".join(f"{n}: {edge_distortion(system, h):+.6f} %" for n, h in zip(names, probes))
    grid = ", ".join(
        f"{n}: {largest_grid_distortion(system, h):.6f} %" for n, h in zip(names, probes)
    )
    print(f"{'folded' if folded else 'unfolded'}, image at {np.round(where, 2)} mm (expected 0):")
    print(f"  Distortion f-tan at 5 deg   {edge}")
    print(f"  GridDistortion, largest     {grid}")
