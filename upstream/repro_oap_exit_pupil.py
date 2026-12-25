"""The paraxial exit pupil of an off-axis (decentred) parabola is taken about its vertex (issue 54
in ``optiland_issues_found.md``, evaluation #286; found on Thorlabs' OAP files, evaluation #234).
A made-up 90 degree OAP, parent focal length F = 25.4 mm, EPD 22.86 mm. On Thorlabs' MPD129 file
(the same F and EPD) OpticStudio puts the exit pupil 33.8667 mm before the image (4F/3), 15.2383 mm
across (2D/3 = 15.24); here Optiland's own real chief rays cross the axial ray at 4F/3 too. Optiland
warns that its paraxial numbers ignore the decentre, and the script prints that warning. Needs only
Optiland::

    uv run python upstream/repro_oap_exit_pupil.py
"""

import warnings
from importlib.metadata import version

import numpy as np
import optiland.backend as be
from optiland.optic import Optic
from optiland.wavefront import Wavefront

warnings.filterwarnings("ignore")  # every paraxial call gives the warning printed below


F = 25.4  # parent focal length, mm


def oap(field_deg):
    lens = Optic()
    lens.surfaces.add(index=0, thickness=np.inf)
    lens.surfaces.add(index=1, z=0.0)  # dummy, beam axis is the z axis
    lens.surfaces.add(
        index=2, z=3 * F, y=-2 * F, radius=-2 * F, conic=-1.0, material="mirror", is_stop=True
    )  # parent vertex at y = -2F
    lens.surfaces.add(index=3, z=2 * F, y=-2 * F, rx=np.pi / 2)  # image at the parent focus
    lens.set_aperture("EPD", 22.86)
    lens.fields.set_type("angle")
    lens.fields.add(y=0.0)
    lens.fields.add(y=field_deg)
    lens.wavelengths.add(0.55, is_primary=True)
    return lens


def chief_at_image(lens, hy):
    lens.trace_generic(0.0, hy, 0.0, 0.0, 0.55)
    s = lens.surfaces
    point = np.array([float(np.ravel(be.to_numpy(a))[0]) for a in (s.x[-1], s.y[-1], s.z[-1])])
    direction = np.array([float(np.ravel(be.to_numpy(a))[0]) for a in (s.L[-1], s.M[-1], s.N[-1])])
    return point, direction


print("optiland", version("optiland"))
lens = oap(0.006)
p0, d0 = chief_at_image(lens, 0.0)
p1, d1 = chief_at_image(lens, 1.0)
across = (p1 - p0) - np.dot(p1 - p0, d0) * d0
tilt = d1 - np.dot(d1, d0) * d0
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    lens.paraxial.XPL()
print("Optiland warns:", " ".join(str(caught[0].message).split()) if caught else "nothing")
print("axial ray at the image:", np.round(p0, 6), "direction", np.round(d0, 6))
print(
    f"paraxial exit pupil: diameter {float(np.ravel(be.to_numpy(lens.paraxial.XPD()))[0]):.4f} mm, "
    f"distance {float(np.ravel(be.to_numpy(lens.paraxial.XPL()))[0]):.4f} mm, point "
    f"{np.round([float(np.ravel(be.to_numpy(c))[0]) for c in lens.paraxial.exit_pupil_point_gcs()], 4)}"
)
print(
    f"real chief ray at 0.006 deg crosses the axial ray {np.linalg.norm(across) / np.linalg.norm(tilt):.4f} mm "
    f"before the image (expected 4F/3 = {4 * F / 3:.4f}; OpticStudio: 33.8667 mm, 15.2383 mm across)"
)

lens = oap(1.0)
p0, d0 = chief_at_image(lens, 0.0)


def opd_waves():
    w = Wavefront(
        lens, fields=[(0, 1.0)], wavelengths=[0.55], num_rays=32, distribution="hexapolar"
    )
    return be.to_numpy(next(iter(w.data.values())).opd)


opd_own = opd_waves()
point = tuple(be.array(v) for v in p0 - 4 * F / 3 * d0)
lens.paraxial.exit_pupil_point_gcs = lambda: point
opd_moved = opd_waves()
print(
    f"1 deg: largest OPD change from moving the exit pupil to 4F/3: "
    f"{np.max(np.abs(opd_own - opd_moved)):.3f} waves; RMS wavefront {np.std(opd_own):.3f} waves "
    f"before, {np.std(opd_moved):.3f} after"
)
