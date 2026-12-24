"""Rays from an object at infinity launched backwards (issue 29 in
``optiland_issues_found.md``). Needs only Optiland::

    uv run python upstream/repro_backward_launch.py

The same lens and beam, with the stop at the lens and then beyond its focus, where the
entrance pupil is in front of the launch plane. The rays are the same, so N, the optical path
and the wavefront against a plane should be too.
"""

import numpy as np
from optiland.materials import IdealMaterial
from optiland.optic import Optic
from optiland.wavefront import OPD


def singlet(stop):
    """A biconvex singlet, f = 101 mm, 160 mm in front of surface 3."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(
        index=1, radius=100, thickness=4, material=IdealMaterial(1.5), is_stop=stop == 1
    )
    optic.surfaces.add(index=2, radius=-100, thickness=160)
    optic.surfaces.add(index=3, thickness=40, is_stop=stop == 3)
    optic.surfaces.add(index=4)
    optic.set_aperture("EPD", 10)
    optic.fields.set_type("angle")
    optic.fields.add(y=0)
    optic.wavelengths.add(0.55, is_primary=True)
    return optic


for stop in (1, 3):
    optic = singlet(stop)
    launch = optic.ray_tracer.ray_generator.generate_rays(0, 0, 0, 1, 0.55)
    image = optic.trace_generic(0, 0, 0, 1, 0.55)
    opd = OPD(optic, (0, 0), 0.55, afocal=True).get_data((0, 0), 0.55).opd
    print(
        f"stop at surface {stop}: entrance pupil z = {float(optic.paraxial.EPL()):.1f}, launch z = {launch.z[0]:.1f}"
    )
    print(
        f"  N at launch = {launch.N[0]:+.0f}, y at image = {image.y[0]:.6f}, optical path = {image.opd[0]:+.3f} mm"
    )
    print(f"  wavefront at the pupil edge = {opd[np.argmax(np.abs(opd))]:+.3f} waves")
