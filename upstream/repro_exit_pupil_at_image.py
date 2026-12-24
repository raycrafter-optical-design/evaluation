"""The default wavefront with the exit pupil at, or very near, the image (issue 30 in
``optiland_issues_found.md``). Needs only Optiland::

    uv run python upstream/repro_exit_pupil_at_image.py

The output is nearly collimated. The reference sphere passes through the exit pupil, so its
radius is smaller than the beam here, and most rays miss it.
"""

import numpy as np
from optiland.materials import IdealMaterial
from optiland.optic import Optic
from optiland.wavefront import OPD


def weak_lens(stop_to_image):
    """A weak negative lens, f = -2000 mm, with its stop near the image."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(index=1, radius=-1000, thickness=2, material=IdealMaterial(1.5))
    optic.surfaces.add(index=2, thickness=100 - stop_to_image)
    optic.surfaces.add(index=3, thickness=stop_to_image, is_stop=True)
    optic.surfaces.add(index=4)
    optic.set_aperture("EPD", 15)
    optic.fields.set_type("angle")
    optic.fields.add(y=0)
    optic.wavelengths.add(0.55, is_primary=True)
    return optic


def edge_opd(optic, **options):
    """OPD (waves) at the edge of the pupil."""
    data = OPD(optic, (0, 0), 0.55, **options).get_data((0, 0), 0.55)
    return data.opd[np.argmax(np.hypot(data.pupil_x, data.pupil_y))]


for stop_to_image in (0, 0.001, 1, 10):
    optic = weak_lens(stop_to_image)
    print(
        f"exit pupil {stop_to_image:>5} mm from the image: "
        f"default {edge_opd(optic):9.2f} waves, "
        f"afocal=True {edge_opd(optic, afocal=True):6.2f} waves"
    )
launch = optic.ray_tracer.ray_generator.generate_rays(0, 0, 0, 1, 0.55)
print("N at launch:", launch.N[0])
